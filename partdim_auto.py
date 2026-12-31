"""What a text does not name but the shape still leaves open: the dimensions
a drawing adds under ``extra auto``, and the sizes nothing determines.

What the text says comes first. Each dimension is an equation for the corners
of the outline; one is added only where it determines something still open, so
never the same twice and never a closed chain. The rules are the usual ones:
each diameter once, the overall length, steps from the nearer end face, a small
chamfer as "0.5x45°", equal holes as "n x ⌀" with pitch circle and pitch,
otherwise the position and angle of each.
"""
from __future__ import annotations

import math

from partdim_shape import EQUAL, SMALLEST, centre

# ------------------------------------------------- measures of the shape


def near_face(s, cylinders) -> tuple:
    """The end of a turned surface that is nearest to an end face."""
    z0, z1 = s.ends
    return min(((r, z) for r, *zs, _in in cylinders for z in zs),
               key=lambda p: min(p[1] - z0, z1 - p[1]))


def length(s, z0, z1) -> dict:
    """The length between two heights, taken at the surface that joins them,
    else outside."""
    r = next((r for r, a, b, _in in s.cylinders
              if abs(a - z0) < EQUAL and abs(b - z1) < EQUAL), None)
    return {"kind": "length", "value": z1 - z0, "holes": [None, None],
            "points": [(r if r is not None else max(
                c[0] for c in s.corners if abs(c[1] - z) < EQUAL), z)
                for z in (z0, z1)]}


def chamfer(s, c) -> dict:
    return {"kind": "chamfer", "points": [c[0], c[1]], "value": c[2],
            "angle": c[3], "count": sum(
                abs(x[2] - c[2]) < SMALLEST and abs(x[3] - c[3]) < 0.01
                for x in s.chamfers())}


def hole_measures(s, g, name: str, i: int) -> list:
    """All that determines equal holes: diameter and count, pitch circle or
    position on the axis, pitch."""
    n = len(g.holes)
    out = [{"name": f"{name}.d", "kind": "hole", "hole": i, "count": n,
            "value": g.diameter, **s.bore(i)}]
    lean = _lean(s, g, name, i)
    if g.axial:
        out.append({"name": f"{name}.circle", "kind": "pitch_circle",
                    "hole": i, "value": 2 * g.place})
    else:
        p = s.mouth(i)
        end = min(s.ends, key=lambda z: abs(z - p[1]))
        r = max(c[0] for c in s.corners if abs(c[1] - end) < EQUAL)
        ends = sorted([((r, end), None), (p, i)], key=lambda x: x[0][1])
        if abs(end - p[1]) > SMALLEST:  # else it leaves in the end face
            out.append({"name": f"{name}.position", "kind": "length",
                        "points": [x[0] for x in ends],
                        "holes": [x[1] for x in ends],
                        "value": abs(end - p[1])})
    out += lean
    if g.even and n > 2:
        pitch = 360 / n                 # the one nearest to 12 o'clock
        start = min(g.angles, key=lambda w: abs(
            (w + pitch / 2 - 90 + 180) % 360 - 180))
        out.append({"name": f"{name}.pitch", "kind": "around", "from": start,
                    "value": pitch})
    return out


def _lean(s, g, name: str, i: int) -> list:
    """How far a slanted hole leans against the plane square to the axis: the
    angle at its mouth from there to its inner end."""
    if g.axial or abs(g.slope) < 0.01:
        return []
    h, p = s.holes[i], s.mouth(i)
    inner = min((t for x in h.steps for t in (x[0], x[2])), key=abs)
    q = (abs(inner) * math.hypot(*h.axis[:2]),
         h.origin[2] + inner * h.axis[2])
    if math.dist(p, q) < SMALLEST:
        return []
    return [{"name": f"{name}.lean", "kind": "angle", "hole": i,
             "points": [p, q, (q[0], p[1])], "value": abs(g.slope)}]


# ------------------------------------------------------ what is determined


class _Rank:
    """Rows that do not depend on one another."""

    def __init__(self):
        self.rows = []                  # (pivot, {unknown: factor})

    def _rest(self, row: dict) -> dict:
        row = dict(row)
        for p, other in self.rows:
            f = row.get(p, 0.0)
            if f:
                _add(row, other, -f)
                row.pop(p, None)
        return {k: x for k, x in row.items() if abs(x) > 1e-7}

    def take(self, *rows) -> bool:
        """Do they say something new? Then they hold."""
        new = False
        for row in rows:
            if rest := self._rest(row):
                p = max(rest, key=lambda k: abs(rest[k]))
                self.rows.append((p, {k: x / rest[p]
                                      for k, x in rest.items()}))
                new = True
        return new

    def open(self, row: dict) -> bool:
        return bool(self._rest(row))


class _Unknowns:
    """Each height ``z`` and each radius ``r`` of the corners once, and the
    centres and radii of the arcs."""

    def __init__(self, s):
        self.s, self.rank, self.arcs = s, _Rank(), []
        self.zs = _once(z for _r, z, _b in s.corners)
        self.rs = _once(r for r, _z, _b in s.corners if r > SMALLEST)
        e = s.edges
        for i, (p, q, b) in enumerate(e):
            if not b:
                continue
            m, r = centre(p, q, b)
            n = len(self.arcs)
            mr, mz, rr = ("mr", n), ("mz", n), ("rr", n)
            self.arcs.append((p, q, b, r))
            for c, near in ((p, e[i - 1]), (q, e[(i + 1) % len(e)])):
                on = {mr: -(c[0] - m[0]) / r, mz: -(c[1] - m[1]) / r,
                      rr: -1.0}
                _add(on, self.r(c[0]), (c[0] - m[0]) / r)
                _add(on, self.z(c[1]), (c[1] - m[1]) / r)
                self.rank.take(on)
                self._tangent(c, m, near, mr, mz)
            if m[0] < SMALLEST:         # a sphere stands on the axis
                self.rank.take({mr: 1.0})
        for thread in s.threads:        # its designation says them
            for dia in thread:
                self.rank.take(self.r(dia / 2))

    def _tangent(self, c, m, near, mr, mz):
        """Where an arc runs smoothly into its neighbour, its centre is
        determined."""
        p, q, b = near
        if b:
            return
        long = math.dist(p, q)
        t = ((q[0] - p[0]) / long, (q[1] - p[1]) / long)
        if abs(t[0] * (c[0] - m[0]) + t[1] * (c[1] - m[1])) > 0.01:
            return
        if abs(t[0]) < 1e-9:
            self.rank.take(_add({mz: -1.0}, self.z(c[1]), 1.0))
        elif abs(t[1]) < 1e-9:
            self.rank.take(_add({mr: -1.0}, self.r(c[0]), 1.0))

    def z(self, z) -> dict:
        """The height as a row; one without a corner stands for itself (a
        point in the middle of a face)."""
        i = next((i for i, x in enumerate(self.zs) if abs(x - z) < EQUAL),
                 None)
        if i == 0:
            return {}                   # one height holds everything
        return {("z", i if i is not None else round(z, 3)): 1.0}

    def r(self, r) -> dict:
        if r < SMALLEST:
            return {}
        i = next((i for i, x in enumerate(self.rs) if abs(x - r) < EQUAL),
                 None)
        return {("r", i if i is not None else round(r, 3)): 1.0}

    def equations(self, m) -> list:
        """What a dimension determines."""
        if m["kind"] == "hole":
            g = self.s.group(m["hole"])
            # does it count the bore on the axis?
            return self.centre_bore(g, "depth" in m or "sinks" in m) \
                if m["count"] == self.s.alike(g) + 1 else []
        if "hole" in m:                 # its lean: nothing of the section
            return []
        if m["kind"] == "diameter":
            return [self.r(m["points"][0][0])]
        if m["kind"] in ("length", "across"):
            p, q = m["points"]
            axis, i = (self.z, 1) if m["kind"] == "length" else (self.r, 0)
            return [_add(dict(axis(q[i])), axis(p[i]), -1.0)]
        if m["kind"] == "chamfer":
            return [_add(dict(axis(q[i])), axis(p[i]), -1.0)
                    for p, q, dz, w in self.s.chamfers()
                    if abs(dz - m["value"]) < SMALLEST
                    and abs(w - m["angle"]) < 0.01
                    for axis, i in ((self.z, 1), (self.r, 0))]
        if m["kind"] == "radius":
            return [{("rr", n): 1.0} for n, (p, q, _b, _r) in enumerate(
                self.arcs) if [p, q] == m["points"]]
        if m["kind"] == "angle":
            o, u, v = m["points"]
            row = {}
            for e, sign in ((u, 1.0), (v, -1.0)):
                dr, dz = e[0] - o[0], e[1] - o[1]
                n = dr * dr + dz * dz
                for axis, i, f in ((self.r, 0, dz / n), (self.z, 1, -dr / n)):
                    _add(row, axis(e[i]), sign * f)
                    _add(row, axis(o[i]), -sign * f)
            return [row]
        return []


    def centre_bore(self, g, whole: bool) -> list:
        """What the size of the holes ``g`` says of a bore like them on the
        axis: its diameter, or the ``whole`` of it."""
        rows = []
        for t0, r0, t1, r1 in self.s.centre_bore(g):
            drill = max(abs(2 * r - g.diameter) for r in (r0, r1)) < EQUAL
            if drill or whole:
                rows += [self.r(r0), self.r(r1)]
            if whole and (g.blind or not drill):
                rows.append(_add(dict(self.z(t1)), self.z(t0), -1.0))
        return rows


def _once(values) -> list:
    out = []
    for w in sorted(values):
        if not out or w - out[-1] > EQUAL:
            out.append(w)
    return out


def _add(row: dict, other: dict, factor: float) -> dict:
    for k, x in other.items():
        row[k] = row.get(k, 0.0) + factor * x
    return row


# ------------------------------------------------------------ the additions


def _shown(d, sheet: str) -> list:
    return [m for m in d.dimensions
            if m["sheet"] in (None, sheet) and not m["ref"]]


def added(d, sheet: str) -> list:
    """What ``extra auto`` adds on a sheet, the most important first; named
    ``auto.…``."""
    if not d.extra[sheet]:
        return []
    s, u, named = d.shape, _Unknowns(d.shape), _shown(d, sheet)
    for m in named:
        u.rank.take(*u.equations(m))
    out, count = [], {}
    # a bore on the axis like holes that are still to be added is one of them
    centred = []
    for g in s.groups:
        if not _named(s, named, g) and not any(map(g.like, centred)) and any(
                map(u.rank.open, u.centre_bore(g, False))):
            centred.append(g)
            u.rank.take(*u.centre_bore(g, True))

    def add(m, sort):
        count[sort] = count.get(sort, 0) + 1
        out.append({"text": "", "side": None, "ref": False, **m,
                    "name": f"auto.{sort}{count[sort]}", "sheet": sheet,
                    "detail": None})

    def new(m, sort):
        if u.rank.take(*u.equations(m)):
            add(m, sort)

    surfaces = {}
    for c in s.cylinders:
        surfaces.setdefault(round(c[0], 3), []).append(c)
    for _r, same in sorted(surfaces.items(), reverse=True):
        p = near_face(s, same)
        new({"kind": "diameter", "points": [p], "value": 2 * p[0]}, "d")
    z0, z1 = s.ends
    new(length(s, z0, z1), "l")
    for c in s.chamfers():
        new(chamfer(s, c), "chamfer")
    for n, (p, q, b, r) in enumerate(u.arcs):
        if u.rank.take({("rr", n): 1.0}):
            add({"kind": "radius", "points": [p, q], "bulge": b, "value": r},
                "r")
    # steps: from the nearer end face, the nearest first
    for z in sorted(u.zs[1:-1], key=lambda z: min(z - z0, z1 - z)):
        new(length(s, *sorted((z, z0 if z - z0 <= z1 - z else z1))), "l")
    # what is open then: the end of a cone
    for r, z, _b in sorted(s.corners, reverse=True):
        if r > SMALLEST:
            new({"kind": "diameter", "points": [(r, z)], "value": 2 * r}, "d")
    _holes(s, named, add, centred)
    return out


def _named(s, named, g) -> bool:
    """Does a dimension say the diameter of the holes ``g``?"""
    return any(m["kind"] == "hole" and s.group(m["hole"]).like(g)
               for m in named)


def _holes(s, named, add, centred=()) -> None:
    """The holes: diameter, position and angle, each once, as far as they are
    not named."""
    told, leans = [], [m for m in named if m["kind"] == "angle"]
    circles = {round(m["value"], 3) for m in named
               if m["kind"] == "pitch_circle"}
    held = _Net()                       # directions already joined by angles
    for m in named:
        if m["kind"] == "around":
            held.join(m["from"], m["from"] + m["value"])
    placed = [p for m in named if m["kind"] in ("length", "across")
              for p in m["points"]]
    for g in s.groups:
        i = next((i for i in g.holes if s.name_of(i)), g.holes[0])
        dia, *rest = hole_measures(s, g, "x", i)
        place = next((m for m in rest if m["kind"] in (
            "pitch_circle", "length")), None)
        lean = next((m for m in rest if m["kind"] == "angle"), None)
        pitch = [m for m in rest if m["kind"] == "around"]
        # equal holes are one; the depth and the sinks belong to it
        if not any(map(g.like, told)) and not _named(s, named, g):
            told.append(g)
            add({**dia, "count": s.alike(g) + any(map(g.like, centred))},
                "hole")
        if g.axial:
            if round(place["value"], 3) not in circles and not any(
                    abs(p[0] - g.place) < EQUAL for p in placed):
                circles.add(round(place["value"], 3))
                add(place, "circle")
        elif place:
            p = s.mouth(i)
            if not any(math.dist(p, q) < 0.01 for q in placed):
                placed.append(p)
                add(place, "position")
        if lean and not any(_leans(m, g) for m in leans):
            leans.append(lean)
            add(lean, "lean")
        for w in pitch:
            if held.join(w["from"], w["from"] + w["value"]):
                add(w, "pitch")
            for a in g.angles:
                held.join(a, g.angles[0])
    # single ones: around from 12 o'clock, each from its neighbour
    for a, b in _around(_once(w for g in s.groups for w in g.angles)):
        if held.join(a, b):
            w = (b - a) % 360
            add({"kind": "around", "from": a if w <= 180 else b % 360,
                 "value": min(w, 360 - w)}, "angle")


def _leans(m: dict, g) -> bool:
    """Has the angle a leg along holes that lean like ``g``?"""
    o, *legs = m["points"]
    lean = math.radians(abs(g.slope))
    return any(abs(abs(p[1] - o[1]) * math.cos(lean)
                   - abs(p[0] - o[0]) * math.sin(lean))
               < 1e-3 * math.dist(o, p) for p in legs)


def _around(w: list):
    """Pairs of neighbouring directions, the largest gap left out, then the
    one nearest to 12 o'clock against it, unless one stands upright or
    level."""
    if not w:
        return
    gaps = sorted(((b - a) % 360 or 360, a) for a, b in zip(w, w[1:] + w[:1]))
    yield from ((a, a + gap) for gap, a in gaps[:-1])
    if not any(abs((x - y + 180) % 360 - 180) < 0.01
               for x in w for y in (0.0, 90.0, 180.0, 270.0)):
        yield 90.0, min(w, key=lambda x: abs((x - 90 + 180) % 360 - 180))


class _Net:
    """Which directions are already joined to one another by angles."""

    def __init__(self):
        self.net = {}

    def _of(self, w):
        w = next((x for x in self.net if abs((x - w + 180) % 360 - 180)
                  < 0.01), w % 360)
        return self.net.setdefault(w, w)

    def join(self, a, b) -> bool:
        a, b = self._of(a), self._of(b)
        if a == b:
            return False
        for k, x in self.net.items():
            if x == a:
                self.net[k] = b
        return True


def still_open(d, sheet: str) -> list:
    """The sizes no dimension of the sheet determines, added ones included:
    ``[{"kind", "value"}, …]``."""
    s, u = d.shape, _Unknowns(d.shape)
    have = [*_shown(d, sheet), *d.added[sheet]]
    for m in have:
        u.rank.take(*u.equations(m))
    out = [{"kind": "diameter", "value": 2 * r} for r in u.rs
           if u.rank.open(u.r(r))]
    out += [{"kind": "z", "value": z} for z in u.zs[1:]
            if u.rank.open(u.z(z))]
    _holes(s, have, lambda m, sort: out.append(
        {"kind": sort if sort in ("position", "lean") else m["kind"],
         "value": m["value"]}))
    # a hole of which only the diameter is said: its depth and its sinks
    said = []
    for g in s.groups:
        told = [m for m in have if m["kind"] == "hole"
                and s.group(m["hole"]).like(g)]
        if not told or any(map(g.like, said)) or any(
                "depth" in m or "sinks" in m for m in told):
            continue
        said.append(g)
        b = g.bore()
        if "depth" in b:
            out.append({"kind": "hole_depth", "value": b["depth"]})
        out += [{"kind": "sink", "value": x["diameter"]}
                for x in b.get("sinks", ())]
    return out
