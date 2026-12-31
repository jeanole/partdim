"""The shape a drawing measures: a turned part as numbers.

A closed half section, the holes bored into it, named frames and threads, as
SPEC.md, section 2 defines them. :class:`Shape` checks the data and answers
what a dimension asks: where a frame stands, which holes are alike, whether a
point lies on the shape. A program that draws asks the same, so everything
without a leading underscore is kept. Nothing here builds a solid.
"""
from __future__ import annotations

import copy
import functools
import math
from collections.abc import Callable
from dataclasses import dataclass, field

from partdim_expr import MAX_SIZE, PartError, TextError, work

SMALLEST = 1e-3             # mm, degrees
EQUAL = 2e-3                # mm: values rounded to 0.001 still meet
MAX_CORNERS = 500
MAX_HOLES = 200
MAX_FRAMES = 500
MAX_STEPS = 50              # of one hole


@dataclass
class Frame:
    origin: tuple
    axis: tuple


@dataclass
class Hole:
    """``steps`` ``(t0, r0, t1, r1)`` along ``axis`` from ``origin``."""
    origin: tuple
    axis: tuple
    steps: list
    blind: bool
    thread: str | None = None

    @property
    def axial(self) -> bool:
        return math.hypot(*self.axis[:2]) < 1e-6

    @property
    def diameter(self) -> float:
        """That of the drill: the smallest cylinder of the hole."""
        straight = [2 * r0 for _t0, r0, _t1, r1 in self.steps
                    if abs(r0 - r1) < SMALLEST]
        return min(straight) if straight else 2 * max(
            max(r0, r1) for _t0, r0, _t1, r1 in self.steps)


@dataclass
class Group:
    """Equal holes: along the axis on a circle of ``radius``, or across it
    through the point ``z`` of the axis, leaning by ``slope``."""
    axial: bool
    place: float                # radius or z
    slope: float
    diameter: float
    steps: list
    blind: bool
    holes: list                 # numbers, by angle
    angles: list
    thread: str | None = None
    even: bool = False
    bore: Callable = field(default=dict, repr=False, compare=False)

    def like(self, other) -> bool:
        """Bored alike, only elsewhere: as wide, as deep, with the same sinks
        and thread? The two of a mirrored pair are."""
        return self is other or (
            self.axial == other.axial and self.thread == other.thread
            and abs(self.diameter - other.diameter) < EQUAL
            and abs(abs(self.slope) - abs(other.slope)) < 0.01
            and _bored_alike(self.bore(), other.bore()))


def _bored_alike(a: dict, b: dict) -> bool:
    """The same depth and sinks, as :meth:`Shape.bore` tells them?"""
    def sizes(x):
        yield x.get("depth")
        for sink in x.get("sinks", ()):
            yield from (sink.get(k) for k in ("diameter", "depth", "angle"))
    a, b = list(sizes(a)), list(sizes(b))
    return len(a) == len(b) and all(
        p is q if p is None or q is None else abs(p - q) < EQUAL
        for p, q in zip(a, b))


# --------------------------------------------------------- reading the data


def wrong(message: str) -> PartError:
    return PartError(rule="D24", code="data", reason=message)


def _number(x, what: str) -> float:
    if isinstance(x, bool) or not isinstance(x, (int, float)) \
            or not abs(x) <= MAX_SIZE:
        raise wrong(f"{what}: {str(x)[:40]!r} is no number up to "
                    f"{MAX_SIZE:g}")
    return float(x)


def numbers(x, what: str, *lengths: int) -> tuple:
    if not isinstance(x, (list, tuple)) or len(x) not in lengths:
        raise wrong(f"{what}: expected are "
                    + " or ".join(map(str, lengths)) + " numbers")
    return tuple(_number(y, what) for y in x)


def _record(x, what: str, needed: set, possible: set = frozenset()) -> dict:
    if not isinstance(x, dict) or not needed <= set(x) <= needed | possible:
        raise wrong(f"{what} has " + ", ".join(sorted(needed))
                    + "".join(f", perhaps {n}" for n in sorted(possible)))
    return x


def _limited(x, kind, what: str, most: int):
    if not isinstance(x, kind):
        raise wrong(f"{what} is no {'object' if kind is dict else 'list'}")
    if len(x) > most:
        raise PartError(rule="D22", code="data_many", limit=most, what=what)
    return x


def _direction(x, what: str) -> tuple:
    v = numbers(x, what, 3)
    length = math.hypot(*v)
    if length < 1e-9:
        raise wrong(f"{what} has no direction")
    return tuple(c / length + 0.0 for c in v)


def _frame(name: str, x) -> Frame:
    what = f'the frame "{name}"'
    _record(x, what, {"origin", "axis"})
    return Frame(numbers(x["origin"], f"origin of {what}", 3),
                 _direction(x["axis"], f"axis of {what}"))


def _outline(profile) -> list:
    """The corners counterclockwise, each once."""
    if isinstance(profile, tuple):
        profile = list(profile)
    corners = [numbers(p, "a corner of the profile", 2, 3) for p in
               _limited(profile, list, "corners of the profile", MAX_CORNERS)]
    if any(r < 0 for r, *_ in corners):
        raise wrong("the profile is a half section: no r is below 0")
    # a bulge of next to nothing is a straight piece
    p = [(c[0], c[1], c[2] if len(c) > 2 and abs(c[2]) > 1e-9 else 0.0)
         for c in corners]
    p = [q for i, q in enumerate(p) if math.dist(q[:2], p[i - 1][:2]) > 1e-9]
    area = sum(p[i - 1][0] * q[1] - q[0] * p[i - 1][1]
               for i, q in enumerate(p))
    if len(p) < 2 or not any(q[2] for q in p) and (
            len(p) < 3 or abs(area) < 1e-6):
        raise wrong("the profile encloses nothing")
    if area < 0:
        p = [(*p[i][:2], -p[i - 1][2]) for i in range(len(p) - 1, -1, -1)]
    return p


def _hole(i: int, x) -> Hole:
    what = f"hole {i}"
    _record(x, what, {"origin", "axis", "steps"},
            {"blind", "thread"})
    origin = numbers(x["origin"], f"origin of {what}", 3)
    axis = _direction(x["axis"], f"axis of {what}")
    blind = x.get("blind", False)
    if not isinstance(blind, bool):
        raise wrong(f"blind of {what} is true or false")
    thread = x.get("thread")
    if thread is not None and not (isinstance(thread, str)
                                   and 0 < len(thread) <= 40):
        raise wrong(f"thread of {what} is its designation, such as M8")
    steps = []
    for s in _limited(x["steps"], list, f"steps of {what}", MAX_STEPS):
        t0, r0, t1, r1 = numbers(s, f"a step of {what}", 4)
        if min(r0, r1) < 0 or max(r0, r1) <= 0:
            raise wrong(f"a step of {what} has no radius")
        steps.append((t0, r0, t1, r1) if t0 <= t1 else (t1, r1, t0, r0))
    if not steps:
        raise wrong(f"{what} has no steps")
    across = math.hypot(*axis[:2])
    if across < 1e-6:                   # along: from z = 0 towards +z
        up = 1.0 if axis[2] > 0 else -1.0
        shift, flip = up * -origin[2], up < 0
        origin, axis = (*origin[:2], 0.0), (0.0, 0.0, 1.0)
    else:                               # across: from the axis outwards
        shift = -(origin[0] * axis[0] + origin[1] * axis[1]) / across ** 2
        origin = tuple(o + shift * a for o, a in zip(origin, axis))
        if math.hypot(*origin[:2]) > EQUAL:
            raise PartError(rule="D24", code="past_axis", number=i)
        origin = (0.0, 0.0, origin[2])
        flip = (min(s[0] for s in steps) + max(s[2] for s in steps)) / 2 \
            < shift - 1e-9
        if flip:
            axis = tuple(0.0 - a for a in axis)
    steps = [(shift - t1, r1, shift - t0, r0) if flip
             else (t0 - shift, r0, t1 - shift, r1) for t0, r0, t1, r1 in steps]
    return Hole(origin, axis, sorted(steps), blind, thread)


def _thread(i: int, x) -> tuple:
    if not isinstance(x, dict) or not {"crest", "root"} <= set(x):
        raise wrong(f"thread {i} has crest and root")
    return tuple(_number(x[k], f"{k} of thread {i}")
                 for k in ("crest", "root"))


# ---------------------------------------------------------------- the shape


class Shape:
    """What the part gives beside its values. ``profile`` may be ``None``:
    then only its named points are known, and what needs more says so."""

    def __init__(self, frames=None, profile=None, holes=None, threads=None,
                 unread=0):
        if isinstance(unread, bool) or not isinstance(unread, int) \
                or unread < 0:
            raise wrong('"unread" is a number of faces')
        self.unread = unread        # faces the section does not show
        self.unsure = []            # names that may lie on one of those
        self.has_frames = frames is not None
        self.frames = {n: _frame(n, x) for n, x in _limited(
            {} if frames is None else frames, dict, "frames",
            MAX_FRAMES).items()}
        self.corners = [] if profile is None else _outline(profile)
        self.known = profile is not None
        if not self.known and holes:
            raise wrong("holes need the profile they are bored into")
        self.holes = [_hole(i, x) for i, x in enumerate(
            _limited(holes or [], list, "holes", MAX_HOLES), 1)]
        self.threads = [_thread(i, x) for i, x in enumerate(
            _limited(threads or [], list, "threads", MAX_FRAMES), 1)]
        # (r, z, bulge) in ``corners``, (from, to, bulge) in ``edges``
        c = self.corners
        self.edges = [(p[:2], q[:2], p[2]) for p, q in zip(c, c[1:] + c[:1])]
        # (r, z0, z1, inside), the surfaces turned about the axis;
        # counterclockwise an outside one runs up
        self.cylinders = [
            (p[0], min(p[1], q[1]), max(p[1], q[1]), q[1] < p[1])
            for p, q, b in self.edges
            if not b and p[0] > SMALLEST and abs(p[0] - q[0]) < SMALLEST]
        # (z, r0, r1)
        self.planes = [
            (p[1], min(p[0], q[0]), max(p[0], q[0])) for p, q, b in self.edges
            if not b and abs(p[1] - q[1]) < SMALLEST]
        # z where an arc meets the axis square to it: the crown of a dome
        self.crowns = sorted({z for p, q, b in self.edges if b
                              for r, z in (p, q) if r < SMALLEST and abs(
                                  centre(p, q, b)[0][0]) < EQUAL})
        self.polygon = polygon(self.corners)
        self._bores = {}
        self.groups = self._groups()
        self._at = {n: self.hole_at(f.origin, f.axis)
                    for n, f in self.frames.items()}

    @property
    def ends(self) -> tuple:
        zs = [z for _r, z, _b in self.corners]
        return min(zs), max(zs)

    # ------------------------------------------------------------- holes

    def _groups(self) -> list:
        out = []
        for i, h in enumerate(self.holes):
            steps = [[round(c, 3) for c in s] for s in h.steps]
            place, slope, (x, y) = (
                (math.hypot(*h.origin[:2]), 0.0, h.origin[:2]) if h.axial else
                (h.origin[2], math.degrees(math.asin(h.axis[2])), h.axis[:2]))
            angle = round(math.degrees(math.atan2(y, x)) % 360, 4) % 360
            g = next((g for g in out if g.axial == h.axial
                      and g.blind == h.blind and g.thread == h.thread
                      and len(g.steps) == len(steps)
                      and abs(g.place - place) < EQUAL
                      and abs(g.slope - slope) < 0.01
                      and all(abs(a - b) < 0.01 for s, t in zip(
                          g.steps, steps) for a, b in zip(s, t))), None)
            if g is None:
                g = Group(h.axial, round(place, 3), round(slope, 3),
                          h.diameter, steps, h.blind, [], [], h.thread)
                out.append(g)
                g.bore = functools.partial(self.bore, i)
            g.holes.append(i)
            g.angles.append(angle)
        for g in out:
            order = sorted(zip(g.angles, g.holes))
            g.angles, g.holes = map(list, zip(*order))
            n = len(order)
            g.even = n > 1 and all(
                abs((b - a) % 360 - 360 / n) < 0.01 for a, b in zip(
                    g.angles, g.angles[1:] + g.angles[:1]))
        return out

    def group(self, i: int) -> Group:
        return next(g for g in self.groups if i in g.holes)

    def alike(self, g: Group) -> int:
        """How many holes are bored like those of ``g``, all circles
        together; one on the axis of the part is :meth:`centre_bore`."""
        return sum(len(x.holes) for x in self.groups if x.like(g))

    def centre_bore(self, g: Group) -> list:
        """The steps ``(z0, r0, z1, r1)`` of a bore on the axis of the part
        that is like the holes of ``g``. It belongs to the section, which
        shows it as turned faces. Empty if there is none."""
        if not g.axial or g.thread or not self.known:
            return []
        work(len(g.steps) * len(self.edges))
        low, high = self.ends
        out = []
        for t0, r0, t1, r1 in self.holes[g.holes[0]].steps:
            if abs(r0 - r1) < SMALLEST:     # a drill may run beyond the part
                t0, t1 = max(t0, low), min(t1, high)
            if t1 - t0 < SMALLEST:
                continue
            # counterclockwise the wall of a bore runs down
            if not any(not b and max(math.dist(q, (r0, t0)),
                                     math.dist(p, (r1, t1))) < EQUAL
                       for p, q, b in self.edges):
                return []
            out.append((t0, r0, t1, r1))
        if out and g.blind and min(out[0][1], out[-1][3]) > SMALLEST and not any(
                r0 < SMALLEST and abs(r1 - r) < EQUAL and abs(z - t) < EQUAL
                for z, r0, r1 in self.planes
                for t, r in (out[0][:2], out[-1][2:])):
            return []
        return out

    def hole_at(self, origin, axis) -> int | None:
        """The hole on whose axis ``origin`` lies, along ``axis``; of two
        opposite each other the nearer one."""
        found = []
        for i, h in enumerate(self.holes):
            d = [p - q for p, q in zip(origin, h.origin)]
            t = sum(p * q for p, q in zip(d, h.axis))
            if math.dist(d, [t * c for c in h.axis]) < EQUAL and abs(
                    abs(sum(p * q for p, q in zip(axis, h.axis))) - 1) < 1e-6:
                found.append((max(0.0, min(s[0] for s in h.steps) - t,
                                  t - max(s[2] for s in h.steps)), i))
        return min(found)[1] if found else None

    def hole_of(self, name: str) -> int | None:
        """The hole on whose axis the frame ``name`` stands."""
        return self._at.get(name)

    def name_of(self, i: int) -> str | None:
        return next((n for n, j in self._at.items() if j == i), None)

    def _walls(self, g: Group) -> list:
        """The walls of holes along the axis, as the section shows them."""
        return [((g.place + s * r0, t0), (g.place + s * r1, t1))
                for t0, r0, t1, r1 in self.holes[g.holes[0]].steps
                for s in (1, -1) if t0 != t1 or r0 != r1]

    def bore(self, i: int) -> dict:
        """What there is to say of a hole beside its diameter: ``thread``,
        ``depth`` of a blind one, down to the end of the drilled cylinder,
        and ``sinks``, the wider steps from the mouth inwards, each with
        ``diameter`` and ``depth`` or ``angle``. Only what it has."""
        if i not in self._bores:
            self._bores[i] = self._bore(i)
        return copy.deepcopy(self._bores[i])

    def _bore(self, i: int) -> dict:
        h, out = self.holes[i], {}
        if h.thread:
            out["thread"] = h.thread
        across, along = math.hypot(*h.axis[:2]), h.axis[2]
        side = math.hypot(*h.origin[:2])
        low, high = h.steps[0][0], max(s[2] for s in h.steps)

        def at(t):                      # (r, z) on the axis of the hole
            return (side if h.axial else t * across, h.origin[2] + t * along)
        # where the axis passes the surface of the part
        a, b = low - high + low - 1, high + high - low + 1
        if not h.axial:
            a = max(a, 0.0)
        p, q = at(a), at(b)
        long = math.dist(p, q)
        passes = [a + (b - a) * math.dist(p, c) / long
                  for e in self.edges for c in crossings(p, q, e)]
        work(4 * len(self.edges))

        def mouth(t):
            r, z = at(t)
            if inside(self.polygon, abs(r), z) or not passes:
                return None
            return min(passes, key=lambda x: abs(x - t))
        start, end = mouth(low + SMALLEST), mouth(high - SMALLEST)
        # a face square to the axis is met exactly
        for t, name in ((low, "start"), (high, "end")):
            near = [x for x in passes if abs(x - t) < EQUAL]
            if near and name == "start":
                start = near[0]
            elif near:
                end = near[0]
        drill = [s for s in h.steps if abs(s[1] - s[3]) < SMALLEST
                 and abs(2 * s[1] - h.diameter) < EQUAL]
        if not drill:
            return out
        first, last = drill[0][0], drill[-1][2]
        if h.blind and (start is None) != (end is None):
            out["depth"] = last - start if end is None else end - first
        sinks = []
        for t0, r0, t1, r1 in h.steps:
            if max(r0, r1) < h.diameter / 2 + SMALLEST:
                continue                # the drill, or its tip
            before = t1 < first + SMALLEST
            m = start if before else end
            if abs(r0 - r1) < SMALLEST:
                if m is not None and (before or t0 > last - SMALLEST):
                    sinks.append((abs((t0 if before else t1) - m), {
                        "diameter": 2 * r0,
                        "depth": t1 - m if before else m - t0}))
            else:
                sinks.append((abs((t0 if before else t1) - (m or 0.0)), {
                    "diameter": 2 * max(r0, r1), "angle": 2 * math.degrees(
                        math.atan2(abs(r1 - r0), t1 - t0))}))
        if sinks:
            out["sinks"] = [s for _t, s in sorted(
                sinks, key=lambda x: x[0])]
        return out

    def mouth(self, i: int) -> tuple:
        """``(r, z)`` where the axis of a hole across the part meets its
        outside."""
        h = self.holes[i]
        across, along = math.hypot(*h.axis[:2]), h.axis[2]
        t, z = max(s[2] for s in h.steps), h.origin[2]
        far = (t * 1.5 * across, z + t * 1.5 * along)
        found = [p for e in self.edges for p in crossings((0.0, z), far, e)]
        return max(found) if found else (t * across, z + t * along)

    # ------------------------------------------------ where a name stands

    def locate(self, name: str) -> tuple:
        """``((r, z), hole or None)`` of a frame."""
        f = self.frames.get(name)
        if f is None:
            raise TextError(rule="D02", code="place", name=name,
                            frames=self.has_frames)
        self.need(f'where the frame "{name}" stands')
        x, y, z = f.origin
        r = math.hypot(x, y)
        if r < SMALLEST:
            here = [p for p in self.planes if abs(p[0] - z) < EQUAL]
            if not here or math.hypot(*f.axis[:2]) > 1e-6:
                raise TextError(rule="D02", code="frame_off", name=name)
            return (max(p[2] for p in here), z), None
        i = self.hole_of(name)
        if i is None:
            raise TextError(rule="D02", code="hole", name=name)
        return (r, z), i

    def direction(self, name: str) -> float:
        """The angle of a frame around the axis, seen from +z,
        counterclockwise."""
        f = self.frames.get(name)
        if f is None:
            if not self.has_frames:
                raise missing("frames", f'the direction "{name}"')
            raise TextError(rule="D02", code="frame", name=name)
        for v in (f.origin, f.axis):
            if math.hypot(*v[:2]) > 1e-6:
                return math.degrees(math.atan2(v[1], v[0])) % 360
        raise TextError(rule="D07", code="frame_axis", name=name)

    def need(self, what: str) -> None:
        if not self.known:
            raise missing("profile", what)

    def check_on(self, name: str, p, axis: str = "") -> None:
        """A measured point lies on the shape, or on its thread, which the
        profile does not show: else drawing and shape would drift apart. A
        length (``axis`` "z") may also end beyond a chamfered corner, a
        diameter ("r") at it: then only that coordinate counts."""
        if not self.known:
            return
        work(len(self.edges))
        if any(distance(p, *e) < EQUAL for e in self.edges):
            return
        if axis:
            i = "rz".index(axis)
            if any(abs(c[i] - p[i]) < EQUAL for c in self.corners):
                return
        if any(abs(2 * p[0] - d) < 0.05 for t in self.threads for d in t):
            return
        if not axis and any(distance(p, *w, 0.0) < 0.001
                            for g in self.groups if g.axial
                            for w in self._walls(g)):
            return
        if self.unread:
            if name not in self.unsure:
                self.unsure.append(name)
            return
        raise TextError(rule="D10", code="off_shape", name=name, r=p[0],
                        z=p[1])

    def face(self, q, cylinder: bool) -> tuple:
        """The cylinder ``(r, z0, z1, inside)`` or plane face ``(z, r0, r1)``
        on which a point lies; at a corner the sort wanted decides. Pieces
        that adjoin are one face."""
        sort, fixed = ("cylinder", 0) if cylinder else ("plane", 1)
        e, n = self.edges, len(self.edges)
        work(n)
        here = [i for i, (a, c, b) in enumerate(e)
                if not b and distance(q, a, c, b) < 1e-6]
        found = [i for i in here if _sort(e[i]) == sort
                 and (not cylinder or q[0] > SMALLEST)]
        if not found:
            raise TextError(rule="D10", code="no_face", r=q[0], z=q[1],
                            cylinder=cylinder)

        def same(k):
            a, _c, _b = e[k % n]
            return _sort(e[k % n]) == sort and abs(
                a[fixed] - e[found[0]][0][fixed]) < 1e-6

        first = last = found[0]
        while same(first - 1) and last - first < n:
            first -= 1
        while same(last + 1) and last - first < n:
            last += 1
        other = [c[1 - fixed] for k in range(first, last + 1)
                 for c in e[k % n][:2]]
        out = (q[fixed], min(other), max(other))
        if not cylinder:
            return out
        a, c, _b = e[found[0]]          # counterclockwise: outside runs up
        return (*out, c[1] < a[1])

    # ---------------------------------------------------------- chamfers

    def chamfers(self) -> list:
        """The bevelled edges, a cone between a cylinder and a plane face,
        small against the part: ``[(p, q, length, angle), …]``."""
        e = self.edges
        z0, z1 = self.ends
        size = max(max(c[0] for c in self.corners), z1 - z0)
        out = []
        for i, (p, q, b) in enumerate(e):
            dr, dz = abs(p[0] - q[0]), abs(p[1] - q[1])
            if b or min(dr, dz) < SMALLEST or max(dr, dz) > max(
                    3.0, 0.03 * size):
                continue
            if {_sort(e[i - 1]), _sort(e[(i + 1) % len(e)])} == {
                    "cylinder", "plane"}:
                out.append((p, q, dz, math.degrees(math.atan2(dr, dz))))
        return out


def missing(data: str, what: str) -> TextError:
    return TextError(rule="D21", code="missing", what=what, data=data)


# ----------------------------------------------------------------- geometry


def polygon(corners: list) -> list:
    """The half section with short chords in place of its arcs."""
    out = []
    for p, q in zip(corners, corners[1:] + corners[:1]):
        out.append(p[:2])
        if len(p) > 2 and p[2]:
            m, r = centre(p[:2], q[:2], p[2])
            start = math.atan2(p[1] - m[1], p[0] - m[0])
            sweep = 4 * math.atan(p[2])
            out += [(m[0] + r * math.cos(start + sweep * k / 32),
                     m[1] + r * math.sin(start + sweep * k / 32))
                    for k in range(1, 32)]
    return out


def inside(corners: list, r: float, z: float) -> bool:
    """Whether a point lies in the half section :func:`polygon` gave."""
    odd, a = False, corners[-1] if corners else None
    for b in corners:
        if (a[1] > z) != (b[1] > z) and r < a[0] + (z - a[1]) * (
                b[0] - a[0]) / (b[1] - a[1]):
            odd = not odd
        a = b
    return odd


def _sort(edge) -> str:
    p, q, b = edge
    return ("arc" if b else "cylinder" if abs(p[0] - q[0]) < SMALLEST
            else "plane" if abs(p[1] - q[1]) < SMALLEST else "cone")


def centre(a, c, bulge) -> tuple:
    """``(centre, radius)`` of an arc."""
    s = math.dist(a, c)
    r = s * (1 + bulge * bulge) / (4 * abs(bulge))
    h = s * (1 - bulge * bulge) / (4 * bulge)
    dx, dy = (c[0] - a[0]) / s, (c[1] - a[1]) / s
    return ((a[0] + c[0]) / 2 - h * dy, (a[1] + c[1]) / 2 + h * dx), r


def distance(p, a, c, bulge) -> float:
    """From a point to the piece ``a`` → ``c`` of the outline."""
    dx, dy = c[0] - a[0], c[1] - a[1]
    if not bulge:
        t = ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy)
        t = min(max(t, 0.0), 1.0)
        return math.dist(p, (a[0] + t * dx, a[1] + t * dy))
    m, r = centre(a, c, bulge)
    w = [math.atan2(q[1] - m[1], q[0] - m[0]) for q in (a, p, c)]
    if bulge < 0:
        w = w[::-1]
    if (w[1] - w[0]) % math.tau <= (w[2] - w[0]) % math.tau + 1e-9:
        return abs(math.dist(p, m) - r)
    return min(math.dist(p, a), math.dist(p, c))


def crossings(a, c, edge) -> list:
    """Where the line from ``a`` to ``c`` meets a piece of the outline."""
    p, q, b = edge
    if b:
        (mr, mz), radius = centre(p, q, b)
        dr, dz = c[0] - a[0], c[1] - a[1]
        fr, fz = a[0] - mr, a[1] - mz
        aa, bb = dr * dr + dz * dz, 2 * (fr * dr + fz * dz)
        d = bb * bb - 4 * aa * (fr * fr + fz * fz - radius * radius)
        if d < 0:
            return []
        out = [(a[0] + t * dr, a[1] + t * dz) for s in (-1, 1)
               for t in [(-bb + s * math.sqrt(d)) / (2 * aa)] if 0 <= t <= 1]
        return [s for s in out if distance(s, p, q, b) < 1e-6]
    ux, uy, vx, vy = c[0] - a[0], c[1] - a[1], q[0] - p[0], q[1] - p[1]
    n = ux * vy - uy * vx
    if abs(n) < 1e-12:
        return []
    t = ((p[0] - a[0]) * vy - (p[1] - a[1]) * vx) / n
    s = ((p[0] - a[0]) * uy - (p[1] - a[1]) * ux) / n
    return ([(a[0] + t * ux, a[1] + t * uy)]
            if -1e-9 <= t <= 1 + 1e-9 and -1e-9 <= s <= 1 + 1e-9 else [])
