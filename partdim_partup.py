"""The shape of a Partdown part, from the solid PartUp builds of it.

PartUp is a program of its own and need not be there. ``partup inspect`` lists
the faces of the solid; :func:`turned` joins those around the z axis to the half
section and takes the rest as holes along it, the form of SPEC.md, section 2.
Nothing is guessed: what has another face, or another volume than the solid, is
no shape, and :class:`NoShape` says why.
"""
from __future__ import annotations

import json
import math
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

SECONDS = 60                # for PartUp to build the part
SAME = 1e-5                 # mm: points that are one
# PartUp reads deviations but builds no part that has them. They do not change
# the solid, so they are left out of the text it gets.
DEVIATIONS = re.compile(r"\btolerance\s+\w+\s*=\s*size\s*\("
                        r"[^()\"]*\b(?:plus|minus)\s*:[^()\"]*\)")


class NoShape(Exception):
    """Why there is no shape."""


def program() -> str | None:
    """PartUp: ``$PARTUP``, on the path, or installed beside this Python."""
    return (os.environ.get("PARTUP") or shutil.which("partup")
            or shutil.which("partup", path=os.path.dirname(sys.executable)))


def shape(part, overrides: dict | None = None) -> dict:
    """``{"profile": …, "holes": …}`` of a ``.part`` file."""
    exe = program()
    if not exe:
        raise NoShape("PartUp is not installed (pip install partup)")
    part = pathlib.Path(part).resolve()
    text = part.read_text(encoding="utf-8")
    bare = DEVIATIONS.sub(lambda m: re.sub(r"[^\n]", " ", m[0]), text)
    if bare == text:
        return turned(_inspect(exe, part, overrides or {}))
    with tempfile.TemporaryDirectory() as folder:
        copy = pathlib.Path(folder) / part.name
        copy.write_text(bare, encoding="utf-8")
        return turned(_inspect(exe, copy, overrides or {}))


def _inspect(exe: str, part: pathlib.Path, overrides: dict) -> dict:
    command = [exe, "inspect", str(part), "--json", "--limit", "0"]
    for name, value in overrides.items():
        command += ["--set", f"{name}={value!r}"]
    try:
        r = subprocess.run(command, capture_output=True, text=True,
                           encoding="utf-8", timeout=SECONDS)
        data = json.loads(r.stdout)
    except subprocess.TimeoutExpired:
        raise NoShape(f"PartUp took more than {SECONDS} s") from None
    except (OSError, ValueError) as e:
        raise NoShape(f"PartUp gave no answer ({e})") from None
    if not isinstance(data, dict) or not data.get("ok"):
        errors = data.get("errors") if isinstance(data, dict) else None
        raise NoShape("PartUp does not build the part" + (
            f": {errors[0].get('message')}" if errors else ""))
    return data


# ------------------------------------------------- from faces to the section


def turned(data: dict) -> dict:
    """The half section and the holes along the axis, from the faces
    ``partup inspect --json`` lists."""
    try:
        return _turned(data)
    except (KeyError, IndexError, TypeError, ValueError) as e:
        raise NoShape("this version of PartUp describes faces differently "
                      f"({type(e).__name__}: {e})") from None


def _turned(data: dict) -> dict:
    counts = data["counts"]
    if data["solids"] != 1:
        raise NoShape("the part is not one solid")
    if counts["other"] or counts["spheres"]:
        raise NoShape("the part has a face that is no plane, cylinder, cone "
                      "or torus")
    pieces, bored = set(), {}
    for sort in ("cylinders", "cones", "tori"):
        if len(data[sort]) != counts[sort]:
            raise NoShape("PartUp did not list every face")
        for f in data[sort]:
            x, y, _z = f["origin_mm" if sort == "cones" else "center_mm"]
            if abs(f["axis"][2]) < 1 - 1e-9:
                raise NoShape("the part has a hole or a round face that does "
                              "not run along the z axis")
            piece = _piece(sort, f)
            if math.hypot(x, y) < SAME:
                pieces.add(piece)
            elif f["sense"] == "concave" and sort != "tori":
                bored.setdefault((round(x, 4), round(y, 4)), []).append(
                    ((x, y), piece))
            else:
                raise NoShape("the part has a round face beside the z axis "
                              "that is no hole")
    if any(abs(p["normal"][2]) < 1 - 1e-9 for p in data["planes"]):
        raise NoShape("the part has a flat face that is not square to the z "
                      "axis")
    profile = _outline(pieces, [p["offset_mm"] for p in data["planes"]])
    holes = [h for at in bored.values() for h in _holes(at, profile)]
    volume = abs(_volume(profile)) - sum(
        math.pi * (z1 - z0) * (a * a + a * b + b * b) / 3
        for h in holes for z0, a, z1, b in h["steps"])
    if abs(volume - data["volume_mm3"]) > max(1e-3, 1e-6 * volume):
        raise NoShape("its faces are no turned part with holes along the z "
                      f"axis: that has {volume:.6g} mm³, the solid "
                      f"{data['volume_mm3']:.6g} mm³")
    return {"profile": [list(p) for p in profile], "holes": holes}


def _clean(x: float) -> float:
    return round(x, 6) + 0.0


def _piece(sort: str, f: dict) -> tuple:
    """``(p, q, centre)``: what a round face is in the section, ``p`` below
    ``q``; ``centre`` is that of an arc, else ``None``."""
    up = 1 if f["axis"][2] > 0 else -1
    middle = None
    if sort == "tori":
        big, small = f["major_radius_mm"], f["minor_radius_mm"]
        z = f["center_mm"][2]
        outward = 1 if f["bbox_max_mm"][0] > big + SAME else -1
        middle = (_clean(big), _clean(z))

    def radius(s):                      # s along the axis of the face
        if sort == "cylinders":
            return f["radius_mm"]
        if sort == "cones":
            return f["radius_mm"] + (s - up * f["origin_mm"][2]) * math.tan(
                math.radians(f["half_angle_deg"]))
        return big + outward * math.sqrt(max(
            0.0, small ** 2 - (up * s - z) ** 2))
    p, q = sorted(((_clean(radius(s)), _clean(up * s))
                   for s in f["axial_span_mm"]), key=lambda c: c[1])
    return p, q, middle


def _outline(pieces: set, planes: list) -> list:
    """The corners ``(r, z, bulge)`` in order. Round faces that end alone end
    at a plane face, or on the axis; there two and two belong together,
    beginning at the axis."""
    if not pieces:
        raise NoShape("the part does not turn about the z axis")
    corners = []                        # points that are one, by one name

    def corner(p):
        for c in reversed(corners):
            if math.dist(c, p) < SAME:
                return c
        corners.append(p)
        return p
    edges = [(corner(p), corner(q), m) for p, q, m in sorted(
        pieces, key=lambda x: (x[0], x[1]))]
    broken = NoShape("the faces around the z axis do not join to one closed "
                     "section")

    def alone():
        ends = [p for e in edges for p in e[:2]]
        return [p for p in dict.fromkeys(ends) if ends.count(p) % 2]
    levels = {}
    for p in alone():
        if p[0] > SAME:
            levels.setdefault(next(
                (z for z in levels if abs(z - p[1]) < SAME), p[1]), []
            ).append(p)
    for z, here in levels.items():
        if not any(abs(z - level) < SAME for level in planes):
            raise broken
        here.sort()
        if len(here) % 2:
            here.insert(0, corner((0.0, z)))
        edges += [(a, b, None) for a, b in zip(here[::2], here[1::2])]
    axis = sorted(alone(), key=lambda p: p[1])
    if len(axis) % 2 or any(p[0] > SAME for p in axis):
        raise broken
    edges += [(a, b, None) for a, b in zip(axis[::2], axis[1::2])]
    out, at = [], edges[0][0]
    first = at
    while edges:
        found = [e for e in edges if at in e[:2]]
        if not found or out and at == first:
            raise broken
        edges.remove(found[0])
        p, q, middle = found[0]
        to = q if p == at else p
        out.append((*at, _bulge(at, to, middle) if middle else 0.0))
        at = to
    if at != first:
        raise broken
    return out


def _bulge(p, q, m) -> float:
    a, b = (math.atan2(c[1] - m[1], c[0] - m[0]) for c in (p, q))
    return math.tan(((b - a + math.pi) % math.tau - math.pi) / 4)


def _volume(profile: list) -> float:
    """π ∮ r² dz around the section."""
    out = 0.0
    for (r0, z0, bulge), (r1, z1, _b) in zip(
            profile, profile[1:] + profile[:1]):
        if not bulge:
            out += (z1 - z0) * (r0 * r0 + r0 * r1 + r1 * r1) / 3
            continue
        s = math.dist((r0, z0), (r1, z1))
        radius = s * (1 + bulge * bulge) / (4 * abs(bulge))
        h = (1 - bulge * bulge) / (4 * bulge)
        m = (r0 + r1) / 2 - h * (z1 - z0)
        start = math.atan2(z0 - ((z0 + z1) / 2 + h * (r1 - r0)), r0 - m)

        def part(w):
            c, n = math.cos(w), math.sin(w)
            return radius * (m * m * n + m * radius * (w + n * c)
                             + radius * radius * (n - n ** 3 / 3))
        out += part(start + 4 * math.atan(bulge)) - part(start)
    return math.pi * out


def _holes(faces: list, profile: list) -> list:
    """The holes on one axis beside that of the part: more than one where
    they do not meet."""
    x, y = faces[0][0]                  # not rounded
    steps = sorted({(p[1], p[0], q[1], q[0]) for _at, (p, q, _m) in faces})
    runs = [[steps[0]]]
    for s in steps[1:]:
        if s[0] - runs[-1][-1][2] < SAME:
            runs[-1].append(s)
        else:
            runs.append([s])
    r = math.hypot(x, y)
    walls = []                          # where the material begins and ends
    for (r0, z0, _b), (r1, z1, _c) in zip(profile, profile[1:] + profile[:1]):
        if min(r0, r1) <= r < max(r0, r1):
            walls.append(z0 + (r - r0) / (r1 - r0) * (z1 - z0))
    walls.sort()

    def blind(run):
        a, b = run[0][0], run[-1][2]
        return not any(a < low + 1e-3 and b > high - 1e-3
                       for low, high in zip(walls[::2], walls[1::2]))
    return [{"origin": [x, y, 0.0], "axis": [0, 0, 1],
             "steps": [list(s) for s in run], "blind": blind(run)}
            for run in runs]
