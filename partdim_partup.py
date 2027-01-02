"""The shape of a Partdown part, from the solid PartUp builds of it.

PartUp is a program of its own and need not be there. ``partup inspect`` lists
the faces of the solid; :func:`turned` joins those around the z axis to the half
section and takes the rest as holes along or across it, the form of SPEC.md, section 2.
Nothing is guessed: what has another face, or another volume than the solid, is
no shape, and :class:`NoShape` says why.
"""
from __future__ import annotations

import concurrent.futures
import itertools
import json
import math
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

from partdim_shape import inside, polygon

SECONDS = 60                # for PartUp to build the part
SAME = 1e-5                 # mm: points that are one
MAX_CAPS = 6                # spheres that end on the axis, each on one side
MAX_PLACES = 40             # tolerances looked for, each a run of PartUp
# The tolerance of a size does not change the solid, and PartUp builds no part
# that has deviations: it gets the text without any. Comments and strings come
# first, for what stands in them is none.
OUTSIDE = r'//[^\n]*|"(?:\\.|[^"\\\n])*"'
SIZES = re.compile(OUTSIDE + r"""
    |\btolerance\s+(?P<name>\w+)\s*=\s*size\s*\(\s*(?P<face>\w+\s*\.\s*\w+)
    """, re.X)
HOLES = re.compile(OUTSIDE + r"|\b(?P<name>\w+)\s*=\s*(?:hole|cut)\s*\(")
BRACKETS = re.compile(OUTSIDE + r"|[()]")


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
    return _form(_run(exe, part, overrides))


def form(part, overrides: dict | None = None) -> dict:
    """What version 0.3 reads a hole from: as :func:`shape`, or of a part
    that does not turn about z its round faces, ``{"cylinders": …}``; and
    the ``box`` round it."""
    exe = program()
    if not exe:
        raise NoShape("PartUp is not installed (pip install partup)")
    data = _run(exe, part, overrides)
    box = [data.get(f"bbox_{k}_mm") for k in ("min", "max")]
    box = {"box": box} if all(box) else {}
    try:
        return _form(data) | box
    except NoShape:
        return {"cylinders": data.get("cylinders", [])} | box


def _form(data: dict) -> dict:
    """The whole of the part, or what of it turns about the z axis."""
    try:
        return turned(data)
    except NoShape:
        return turned(data, partial=True)


def places(part, tolerances: dict, overrides: dict | None = None) -> tuple:
    """``(where, unknown)``: the face each tolerance of a ``.part`` file holds
    for, as ``{"size": [r, z]}`` or, for a hole beside the axis, ``{"hole":
    diameter}``; and why it is not known of the others. PartUp puts a fit on
    its face but not its name: it is asked for one tolerance at a time."""
    exe, where = program(), {}
    names = list(tolerances)
    unknown = {n: f"only {MAX_PLACES} are looked for"
               for n in names[MAX_PLACES:]}
    if not names:
        return where, unknown

    def place(name):
        found = _run(exe, part, overrides, name, tolerances[name].get("fit"))
        ids = {i for x in found["pmi"]["dimensions"] for i in x["faces"]}
        return _place([faces[i] for i in ids])
    faces = {f["face_id"]: f
             for f in _run(exe, part, overrides)["cylinders"]}
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        for name, at in [(n, pool.submit(place, n))
                         for n in names[:MAX_PLACES]]:
            try:
                where[name] = at.result()
            except NoShape as e:
                unknown[name] = str(e)
            except (KeyError, IndexError, TypeError, ValueError) as e:
                unknown[name] = ("this version of PartUp describes tolerances "
                                 f"differently ({type(e).__name__}: {e})")
    return where, unknown


def _place(faces: list) -> dict:
    f = faces[0]
    if any(abs(g["radius_mm"] - f["radius_mm"]) > SAME for g in faces):
        raise ValueError("faces of different sizes")
    x, y, z = f["center_mm"]
    if math.hypot(x, y) < SAME:
        return {"size": [_clean(f["radius_mm"]), _clean(z)]}
    return {"hole": _clean(2 * f["radius_mm"])}


def names(part, shape: dict, wanted, threads: dict,
          overrides: dict | None = None) -> tuple:
    """``(shape, unknown)``: the shape with ``frames`` ``NAME`` and ``NAME_1``,
    ``NAME_2``, … for the holes of each feature ``wanted`` names, and the
    ``threads`` (name -> designation) at their holes. PartUp does not name
    faces: the holes of a feature are those the part lacks without it."""
    exe, frames, unknown = program(), {}, {}
    holes = [dict(h) for h in shape["holes"]]

    def key(h):
        return json.dumps([[round(x, 3) + 0.0 for x in v] for v in (
            h["origin"], h["axis"], *h["steps"])])

    def lost(name):
        rest = [key(h) for h in _form(_run(
            exe, part, overrides, leave_out=name))["holes"]]
        mine = [h for h in holes if key(h) not in rest]
        if len(mine) + len(rest) != len(holes):
            raise NoShape("other holes change without it")
        if not mine:
            raise NoShape("it makes none beside or across the axis; a bore "
                          "on the axis is a diameter, dim dia")
        return mine
    ask = sorted({*wanted, *threads})
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        for name, at in [(n, pool.submit(lost, n)) for n in ask]:
            try:
                mine = at.result()
            except NoShape as e:
                unknown[name] = str(e)
                continue
            mine.sort(key=_angle)
            for i, h in enumerate(mine, 1):
                end = max(s[2] for s in h["steps"])
                at = [o + end * a for o, a in zip(h["origin"], h["axis"])]
                frame = {"origin": at, "axis": h["axis"]}
                frames[f"{name}_{i}"] = frame
                frames.setdefault(name, frame)
                if name in threads:
                    h["thread"] = threads[name]
    return {**shape, "holes": holes} | (
        {"frames": frames} if frames else {}), unknown


def _angle(h: dict) -> tuple:
    x, y = h["origin"][:2]
    if math.hypot(x, y) < SAME:
        x, y = h["axis"][:2]
    return round(math.degrees(math.atan2(y, x)) % 360, 3) % 360, h["origin"]


def features(part) -> list:
    """The names of what is bored or cut in the text of a part."""
    text = pathlib.Path(part).read_text(encoding="utf-8-sig")
    return [m["name"] for m in HOLES.finditer(text) if m["name"]]


def _run(exe: str, part, overrides: dict | None, name=None, fit=None,
         leave_out=None) -> dict:
    """What PartUp says of the part without the tolerances of its sizes; with
    ``name`` the tolerance of this name stays, as this ``fit`` or, if it has
    deviations, as any fit its face can have. The feature ``leave_out`` is
    left out."""
    part = pathlib.Path(part).resolve()
    text = part.read_text(encoding="utf-8-sig")
    with tempfile.TemporaryDirectory() as folder:
        folder = pathlib.Path(folder)
        _with_imports(part, text, folder, {part})
        copy = folder / part.name
        text = _without_sizes(text, name, fit)
        if leave_out:
            text = _without_feature(text, leave_out)
        copy.write_text(text, encoding="utf-8")
        data = _ask(exe, [*(("survey",) if name else ("inspect", "--limit",
                                                      "0")), str(copy)],
                    overrides or {})
        if not name and data.get("counts", {}).get("spheres"):
            # PartUp only counts them: their edges tell what they are
            data["edges"] = _ask(exe, ["inspect", "--edges", "--limit", "0",
                                       str(copy)], overrides or {})["edges"]
        return data


def _without_sizes(text: str, name=None, fit=None) -> str:
    out, at = [], 0
    while m := SIZES.search(text, at):
        out.append(text[at:m.start()])
        at = m.end()
        if not m["name"]:
            out.append(m[0])
            continue
        at = _bracket_end(text, at)
        if m["name"] == name:
            some = "H7" if m["face"].endswith("wall") else "h7"
            out.append(f'tolerance {name} = size({m["face"]}, '
                       f'fit: "{fit or some}")')
        else:                           # the lines keep their numbers
            out.append("\n" * text.count("\n", m.start(), at) or " ")
    return "".join(out) + text[at:]


def _bracket_end(text: str, at: int) -> int:
    """Behind the bracket that ends the one opened just before ``at``."""
    depth = 1
    while depth and (b := BRACKETS.search(text, at)):
        at = b.end()
        depth += {"(": 1, ")": -1}.get(b[0], 0)
    return at


def _without_feature(text: str, name: str) -> str:
    for m in HOLES.finditer(text):
        if m["name"] == name:
            return text[:m.start()] + "\n" + text[_bracket_end(
                text, m.end()):]
    raise NoShape(f'the part has no hole "{name}"')


def _with_imports(part, text: str, folder, seen: set) -> None:
    """The files the part imports, and those they import, copied to the
    ``folder``: PartUp looks for them beside the part, follows no link and
    takes none from elsewhere."""
    for name in re.findall(r'\bimport\s*[(:]\s*"([^"\n]+)"', text):
        f = (part.parent / name).resolve()
        if f in seen or not f.is_relative_to(part.parent) or not f.is_file():
            continue
        seen.add(f)
        to = folder / f.relative_to(part.parent)
        to.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(f, to)
        if f.suffix == ".part":
            _with_imports(f, f.read_text(encoding="utf-8-sig"), to.parent, seen)


def _ask(exe: str, what: list, overrides: dict) -> dict:
    command = [exe, *what, "--json"]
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


def turned(data: dict, partial: bool = False) -> dict:
    """The half section and the holes along or across the axis, from the faces
    ``partup inspect --json`` lists, and from ``edges`` where it has spheres. A part with other faces too (a flat, a
    handle, a hole that runs past the axis) is refused, or ``partial`` gives
    what turns, and with it ``unread``, how many faces that leaves out."""
    try:
        if partial or not data["counts"]["spheres"]:
            return _turned(data, partial)
        # a sphere with one edge is the cap on one side of it or on the
        # other: the volume of the solid tells which
        reason = None
        for caps in _spheres(data):
            try:
                return _turned(data, partial, caps)
            except NoShape as e:
                reason = reason or e
        raise reason
    except (KeyError, IndexError, TypeError, ValueError) as e:
        raise NoShape("this version of PartUp describes faces differently "
                      f"({type(e).__name__}: {e})") from None


def _turned(data: dict, partial: bool, spheres=None) -> dict:
    counts = data["counts"]
    if data["solids"] != 1:
        raise NoShape("the part is not one solid")
    unread = 0

    def beyond(reason, faces=1):
        nonlocal unread
        if not partial:
            raise NoShape(reason)
        unread += faces
    if other := counts["other"] + (counts["spheres"] if spheres is None
                                   else 0):
        beyond("the part has a face that is no plane, cylinder, cone, "
               "sphere or torus", other)
    pieces, bored, crossing = set(spheres or ()), {}, {}
    for sort in ("cylinders", "cones", "tori"):
        if len(data[sort]) != counts[sort]:
            raise NoShape("PartUp did not list every face")
        for f in data[sort]:
            x, y, _z = f["origin_mm" if sort == "cones" else "center_mm"]
            if abs(f["axis"][2]) < 1 - 1e-9:
                if f["sense"] != "concave" or sort == "tori":
                    beyond("the part has a round face that does not "
                           "run along the z axis and is no hole")
                    continue
                try:
                    _across(sort, f, crossing)
                except NoShape as e:
                    beyond(str(e))
                continue
            piece = _piece(sort, f)
            if partial and not _round(sort, f, piece):
                unread += 1
            elif math.hypot(x, y) < SAME:
                pieces.add(piece)
            elif f["sense"] == "concave" and sort != "tori":
                bored.setdefault((round(x, 4), round(y, 4)), []).append(
                    ((x, y), piece))
            else:
                beyond("the part has a round face beside the z axis "
                       "that is no hole")
    flat = [p for p in data["planes"] if abs(p["normal"][2]) < 1 - 1e-9]
    across, sides = _across_holes(crossing, flat)
    if sides:
        beyond("the part has a flat face that is not square to the z axis",
               sides)
    # the offset counts along the normal: a face that looks down at z = 30
    # is listed with -30
    profile = _outline(pieces, [
        math.copysign(1, p["normal"][2]) * p["offset_mm"]
        for p in data["planes"] if abs(p["normal"][2]) >= 1 - 1e-9])
    holes = [h for at in bored.values() for h in _holes(at, profile, across)]
    if unread:                          # nothing to hold the volume against
        return {"profile": [list(p) for p in profile],
                "holes": [*holes, *across], "unread": unread}
    volume = abs(_volume(profile)) - sum(
        math.pi * (z1 - z0) * (a * a + a * b + b * b) / 3
        for h in holes for z0, a, z1, b in h["steps"])
    # what a hole across takes is summed up line by line, less exactly
    for turns in (24, 200):
        taken = _taken(profile, holes, across, turns)
        wrong = abs(volume - taken - data["volume_mm3"]) > max(
            1e-3, 1e-6 * volume, 2e-3 * taken)
        if not wrong or not across:
            break
    volume -= taken
    if wrong:
        raise NoShape("its faces are no turned part with holes along or "
                      f"across the z axis: that has {volume:.6g} mm³, the solid "
                      f"{data['volume_mm3']:.6g} mm³")
    return {"profile": [list(p) for p in profile], "holes": [
        *holes, *across]}


# ----------------------------------------------------- holes across the axis


def _round(sort: str, f: dict, piece: tuple) -> bool:
    """Does the face run around its axis, or at least most of the way? The
    rounded corner of a pocket does not."""
    (r0, z0), (r1, z1), _m = piece
    whole = math.pi * (r0 + r1) * math.dist((r0, z0), (r1, z1))
    return sort == "tori" or f["area_mm2"] > 0.6 * whole


def _dot(a, b) -> float:
    return sum(x * y for x, y in zip(a, b))


def _across(sort: str, f: dict, found: dict) -> None:
    """Enters a round face as ``(t0, r0, t1, r1)`` along its axis, counted
    from where that meets the z axis."""
    a = f["axis"]
    o = f["origin_mm" if sort == "cones" else "center_mm"]
    sign = 1 if (round(a[0], 6), round(a[1], 6)) > (0, 0) else -1
    way = [sign * x for x in a]
    t = -(o[0] * way[0] + o[1] * way[1]) / (way[0] ** 2 + way[1] ** 2)
    p = [x + t * y for x, y in zip(o, way)]
    if math.hypot(*p[:2]) > 1e-4:
        raise NoShape("the part has a hole that runs past the z axis")

    def radius(s):
        return f["radius_mm"] + ((s - _dot(o, a)) * math.tan(math.radians(
            f["half_angle_deg"])) if sort == "cones" else 0.0)
    (t0, r0), (t1, r1) = sorted(
        (sign * s - _dot(p, way), radius(s)) for s in f["axial_span_mm"])
    key = (*(round(x, 6) + 0.0 for x in way), round(p[2], 4) + 0.0)
    found.setdefault(key, (way, p[2], []))[2].append((t0, r0, t1, r1))


def _across_holes(found: dict, flat: list) -> tuple:
    """The holes on each axis, one on either side of the z axis unless they
    are joined; and how many flat faces are not the end of a step."""
    out, ends = [], set()
    for way, z, steps in found.values():
        runs = []
        for s in sorted(steps):
            last = runs[-1][-1] if runs else None
            if last and s[0] - last[2] < SAME:
                if s[0] < last[2] - SAME:       # pieces of one cylinder
                    if max(abs(r - s[1]) for r in (
                            s[3], last[1], last[3])) > SAME:
                        raise NoShape("the steps of a hole overlap")
                    runs[-1][-1] = (*last[:2], max(last[2], s[2]), last[3])
                else:
                    runs[-1].append(s)
            elif last and (runs[-1][0][0] + last[2] > 0) == (
                    s[0] + s[2] > 0) and abs(last[3] - s[1]) < SAME:
                # through a hollow or another hole: one all the same
                runs[-1] += [(last[2], last[3], s[0], s[1]), s]
            else:
                runs.append([s])
        here = {i: t for i, p in enumerate(flat)
                for along in [_dot(p["normal"], way)]
                if abs(abs(along) - 1) < 1e-9
                for t in [math.copysign(1, along) * p["offset_mm"]
                          - z * way[2]]}
        for run in runs:
            stops = {round(t, 4) for s in run for t in (s[0], s[2])}
            mine = {i: t for i, t in here.items() if round(t, 4) in stops}
            ends |= set(mine)
            low, high = run[0][0], run[-1][2]
            out.append({
                "origin": [0.0, 0.0, _clean(z)], "axis": way,
                "steps": [[_clean(x) for x in s] for s in _joined(run)],
                "blind": any(abs(t - e) < 1e-4 for t in mine.values()
                             for e in (low, high))
                or min(run[0][1], run[-1][3]) < SAME})
    return out, len(flat) - len(ends)


GAUSS = [(0.0337652429, 0.0856622462), (0.1693953068, 0.1803807865),
         (0.3806904070, 0.2339569673), (0.6193095930, 0.2339569673),
         (0.8306046932, 0.1803807865), (0.9662347571, 0.0856622462)]


def _taken(profile: list, along: list, across: list, turns: int) -> float:
    """The volume the holes ``across`` take out of the section and what the
    holes ``along`` left of it: lines side by side in each hole."""
    corners, total = polygon(profile), 0.0
    for n, h in enumerate(across):
        a, base = h["axis"], h["origin"]
        u = (-a[1], a[0], 0.0)
        long = math.hypot(*u)
        u = [x / long for x in u]
        v = [a[1] * u[2] - a[2] * u[1], a[2] * u[0] - a[0] * u[2],
             a[0] * u[1] - a[1] * u[0]]
        others = [*along, *across[:n]]
        rings = sorted({0.0, *(r for s in h["steps"] for r in (s[1], s[3]))})
        for inner, outer in zip(rings, rings[1:]):
            for x, w in GAUSS:
                rho = inner + x * (outer - inner)
                area = w * (outer - inner) * rho * math.tau / turns
                for k in range(turns):
                    turn = (k + 0.5) * math.tau / turns
                    p = [b + rho * (math.cos(turn) * i + math.sin(turn) * j)
                         for b, i, j in zip(base, u, v)]
                    total += area * sum(
                        _solid(corners, others, p, a, *_within(s, rho))
                        for s in h["steps"])
    return total


def _within(step, rho: float) -> tuple:
    """Where a line at the distance ``rho`` runs inside a step."""
    t0, r0, t1, r1 = step
    if min(r0, r1) >= rho:
        return t0, t1
    if max(r0, r1) <= rho:
        return t0, t0
    t = t0 + (rho - r0) / (r1 - r0) * (t1 - t0)
    return (t, t1) if r1 > r0 else (t0, t)


def _solid(corners, holes, p, a, t0, t1) -> float:
    """How much of the line ``p + t a`` between ``t0`` and ``t1`` is solid."""
    if t1 - t0 < 1e-9:
        return 0.0
    cuts = [t0, t1]
    for q, c in zip(corners, corners[1:] + corners[:1]):
        cuts += _meets(p, a, (0, 0, 0), (0, 0, 1), (q[1], q[0], c[1], c[0]))
    for h in holes:
        for s in h["steps"]:
            cuts += _meets(p, a, h["origin"], h["axis"], s)
    cuts = sorted(t for t in cuts if t0 <= t <= t1)
    out = 0.0
    for b, c in zip(cuts, cuts[1:]):
        if c - b < 1e-9:
            continue
        m = [x + (b + c) / 2 * y for x, y in zip(p, a)]
        if inside(corners, math.hypot(*m[:2]), m[2]) and not any(
                _bored(h, m) for h in holes):
            out += c - b
    return out


def _bored(h: dict, m) -> bool:
    d = [x - y for x, y in zip(m, h["origin"])]
    t = _dot(d, h["axis"])
    rho = math.sqrt(max(0.0, _dot(d, d) - t * t))
    return any(s[0] < t < s[2] and rho < s[1] + (t - s[0]) / (
        s[2] - s[0]) * (s[3] - s[1]) for s in h["steps"] if s[2] > s[0])


def _meets(p, a, origin, axis, step) -> list:
    """Where the line meets a cylinder or cone and the planes of its ends."""
    t0, r0, t1, r1 = step
    d = [x - y for x, y in zip(p, origin)]
    m, n = _dot(d, axis), _dot(a, axis)
    out = [(t - m) / n for t in (t0, t1)] if abs(n) > 1e-12 else []
    if abs(t1 - t0) < 1e-12:
        return out
    k = (r1 - r0) / (t1 - t0)
    r = r0 + k * (m - t0)               # the radius at the foot of the line
    x = 1 - n * n * (1 + k * k)
    y = 2 * (_dot(d, a) - m * n - k * n * r)
    z = _dot(d, d) - m * m - r * r
    if abs(x) < 1e-12:
        return out + ([-z / y] if abs(y) > 1e-12 else [])
    if (q := y * y - 4 * x * z) < 0:
        return out
    return out + [(-y + s * math.sqrt(q)) / (2 * x) for s in (1, -1)]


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


def _spheres(data: dict):
    """What the spherical faces are in the section, as :func:`_piece` gives
    it: one list for each choice of the sides. PartUp lists no spheres, but
    their edges with the normals there: at the radius r and the height z the
    normal (n_r, n_z) gives R = r / |n_r| and the centre z -+ R n_z."""
    known = {f["face_id"] for sort in ("cylinders", "cones", "tori")
             for f in data[sort]} | {
        i for p in data["planes"] for i in p["face_ids"]}
    found = {}
    if data["counts"]["other"]:
        raise NoShape("the part has a face that is no plane, cylinder, cone, "
                      "sphere or torus")
    for e in data["edges"]:
        for i, normal in zip(e["adjacent_face_ids"], e["adjacent_normals"]):
            if i in known:
                continue
            x, y, z = e["midpoint_mm"]
            r = math.hypot(x, y)
            if e["curve_kind"] != "circle" or r < SAME or any(
                    abs(math.hypot(*p[:2]) - r) > SAME
                    or abs(p[2] - z) > SAME
                    for p in (e["start_mm"], e["end_mm"])):
                raise NoShape("the part has a spherical face that does not "
                              "turn about the z axis")
            out = (normal[0] * x + normal[1] * y) / r
            if abs(out) < 1e-9 or abs(math.hypot(out, normal[2]) - 1) > 1e-6:
                raise NoShape("the part has a spherical face whose centre is "
                              "not on the z axis")
            radius = r / abs(out)
            middle = z - math.copysign(radius, out) * normal[2]
            found.setdefault(i, []).append((r, z, radius, middle))
    if len(found) != data["counts"]["spheres"]:
        raise NoShape("the part has a spherical face without an edge")
    sides = []
    for ends in found.values():
        _r, _z, radius, middle = ends[0]
        if any(abs(e[2] - radius) > 1e-4 or abs(e[3] - middle) > 1e-4
               for e in ends):
            raise NoShape("the part has a spherical face whose centre is not "
                          "on the z axis")
        rings = sorted({(_clean(z), _clean(r)) for r, z, *_ in ends})
        if len(rings) > 2:
            raise NoShape("the part has a spherical face with holes in it")
        poles = [[]] if len(rings) == 2 else sorted(
            ([(_clean(middle + s * radius), 0.0)] for s in (1, -1)),
            key=lambda p: abs(p[0][0] - rings[0][0]))   # the flat cap first
        sides.append([(*((r, z) for z, r in sorted([*rings, *p])),
                       (0.0, _clean(middle))) for p in poles])
    if sum(len(s) > 1 for s in sides) > MAX_CAPS:
        raise NoShape(f"the part has more than {MAX_CAPS} spherical caps")
    return itertools.product(*sides)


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


def _joined(run: list) -> list:
    """Pieces of one cylinder as one step."""
    out = [list(run[0])]
    for s in run[1:]:
        if s[0] - out[-1][2] < SAME and max(abs(r - s[1]) for r in (
                s[3], *out[-1][1::2])) < SAME:
            out[-1][2] = s[2]
        else:
            out.append(list(s))
    return out


def _holes(faces: list, profile: list, across=()) -> list:
    """The holes on one axis beside that of the part: more than one where
    they do not meet."""
    x, y = faces[0][0]                  # not rounded
    steps = sorted({(p[1], p[0], q[1], q[0]) for _at, (p, q, _m) in faces})
    runs = [[steps[0]]]
    for s in steps[1:]:
        last = runs[-1][-1]
        if s[0] - last[2] < SAME:
            runs[-1].append(s)
        elif abs(last[3] - s[1]) < SAME and any(_bored(
                h, (x, y, (last[2] + s[0]) / 2)) for h in across):
            runs[-1] += [(last[2], last[3], s[0], s[1]), s]   # one, drilled
        else:
            runs.append([s])
    r = math.hypot(x, y)
    walls = []                          # where the material begins and ends
    corners = polygon(profile)
    for (r0, z0), (r1, z1) in zip(corners, corners[1:] + corners[:1]):
        if min(r0, r1) <= r < max(r0, r1):
            walls.append(z0 + (r - r0) / (r1 - r0) * (z1 - z0))
    walls.sort()

    def blind(run):
        a, b = run[0][0], run[-1][2]
        return not any(a < low + 1e-3 and b > high - 1e-3
                       for low, high in zip(walls[::2], walls[1::2]))
    return [{"origin": [x, y, 0.0], "axis": [0, 0, 1],
             "steps": _joined(run), "blind": blind(run)}
            for run in runs]
