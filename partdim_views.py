"""PartDim 0.3: the views of a drawing, and what each of them shows.

:func:`read` takes a text and the numbers of the part and gives a
:class:`Sheet`: the views, their dimensions, axes, lines and notes. Every
dimension is measured in its view. It builds no solid and draws nothing:
whether an end lies on the part is for the program that draws. The language
is described in SPEC-0.3.md; its expressions, blocks and placeholders are
those of 0.2.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

import partdim
import partdim_expr as x
from partdim import SHEETS
from partdim_expr import NAME, PartError, TextError
from partdim_messages import Message

__all__ = ["Bend", "Camera", "FRONT", "Fold", "STATEMENTS", "Sheet", "camera", "default_up",
           "front_of", "read"]

SIDES = ("above", "below", "left", "right")
# the six views, told from the part's front: how right, up and towards the
# viewer add up to the direction one looks from, and what is up there
SIX_VIEWS = {"front": ((0, 0, 1), (0, 1, 0)), "back": ((0, 0, -1), (0, 1, 0)),
             "right": ((1, 0, 0), (0, 1, 0)), "left": ((-1, 0, 0), (0, 1, 0)),
             "top": ((0, 1, 0), (0, 0, -1)), "bottom": ((0, -1, 0), (0, 0, 1))}
# Partdown's front looks at the part from -y, z up
FRONT = (0.0, -1.0, 0.0), (0.0, 0.0, 1.0)
AXES = {"x": (1.0, 0.0, 0.0), "y": (0.0, 1.0, 0.0), "z": (0.0, 0.0, 1.0)}
# Partdown's principal planes: what u, v and the offset run along
PLANES = {"xy": ("x", "y", (0.0, 0.0, 1.0)),
          "xz": ("x", "z", (0.0, -1.0, 0.0)),
          "yz": ("y", "z", (1.0, 0.0, 0.0))}
MAX_VIEWS = 12
MAX_ITEMS = 200                 # balloons, and as many welds

# a place: of the part, or of a part of an assembly, MEMBER.NAME
PLACE = rf"{NAME}(?:\.{NAME})*"
# what a dimension is called
CALLED = rf"{NAME}(?:\.{NAME}|\.[0-9]+)*"
# what a host may add by itself
KINDS = ("dims", "overall", "balloons", "welds")
STR = r'(?: ("[^"]*"))?'
# where "nominal(…)" stood: its brackets are taken out before
NOMINAL = "\0"
TAIL = rf"(?: ({'|'.join(SIDES)}|true))?( {NOMINAL})?{STR}( ref)?"
MEASURES = {
    "hole": rf"hole ({PLACE})",
    "angle": rf"angle ({PLACE}) from ({PLACE}) to ({PLACE})",
    "dia": rf"dia ({PLACE})(?: about ({PLACE}))?",
    "radius": rf"radius ({PLACE}) about ({PLACE})",
    "length": rf"({PLACE}) to ({PLACE})",
    "overall": "overall",
}
# what a view may say in its brackets: name -> how it is read
ARGUMENTS = {
    "look": {"from", "up", "turn", "hidden", "title", "beside", "under"},
    "section": {"from", "up", "turn", "through", "about", "to", "fold", "hidden",
                "behind", "title", "beside", "under", "mark"},
    "detail": {"of", "at", "d", "scale", "title", "beside", "under"},
}
NEEDED = {"look": {"from"}, "section": {"from"}, "detail": {"at", "d"}}


@dataclass
class Sheet:
    values: dict
    frames: dict
    sheet: str
    points: dict = field(default_factory=dict)
    views: list = field(default_factory=list)
    dimensions: list = field(default_factory=list)
    axes: list = field(default_factory=list)
    lines: list = field(default_factory=list)
    notes: list = field(default_factory=list)
    letterings: list = field(default_factory=list)
    finishes: list = field(default_factory=list)
    balloons: list = field(default_factory=list)  # position numbers
    welds: list = field(default_factory=list)  # symbols of its seams
    tables: list = field(default_factory=list)
    flow: tuple | None = None
    tolerances: dict = field(default_factory=dict)  # of the part, by name
    nominals: dict = field(default_factory=dict)  # theirs, to be printed
    form: dict = field(default_factory=dict)  # section and holes, or faces
    left_out: set = field(default_factory=set)  # dimensions not on this sheet
    passed: set = field(default_factory=set)  # (kind, name) not on this sheet
    extra: dict = field(default_factory=dict)  # kind -> names to be added
    offered: dict | None = None  # the same, all the host can add
    without: set = field(default_factory=set)  # names left out of them
    warnings: list = field(default_factory=list)
    front: tuple | None = None  # (from, up) of the part's front view

    def view(self, name: str | None) -> dict:
        if not self.views:
            raise TextError(rule="D02", code="view_first")
        if name is None:
            return self.views[0]
        for v in self.views:
            if v["name"] == name:
                return v
        raise TextError(rule="D02", code="view", name=name)

    def spot(self, name: str) -> tuple:
        if name in self.points:
            return self.points[name]
        if name in self.frames:
            return tuple(self.frames[name]["origin"])
        raise TextError(rule="D02", code="place", name=name, frames=True)

    def axis_of(self, name: str | None) -> tuple:
        """``(point, direction)``: the z axis, or that of a frame."""
        if name is None:
            return (0.0, 0.0, 0.0), (0.0, 0.0, 1.0)
        if name in self.frames:
            f = self.frames[name]
            return tuple(f["origin"]), tuple(f["axis"])
        # the axis through a point runs along z
        return self.spot(name), (0.0, 0.0, 1.0)


def _direction(d: Sheet, text: str) -> tuple:
    """An axis ``x``, ``y``, ``z``, the z axis of a frame, or a vector."""
    text = text.strip()
    if text in AXES:
        return AXES[text]
    if text in d.frames:
        return tuple(d.frames[text]["axis"])
    try:
        v = x.compute(text, d.values)
    except TextError as e:
        if "." in text and re.fullmatch(PLACE, text) and e.rule == "D02":
            raise TextError(rule="D02", code="frame", name=text) from None
        raise
    if not isinstance(v, (list, tuple)) or len(v) != 3:
        raise TextError(rule="D23", code="direction")
    return _unit([x.number(c, "a direction") for c in v])


def _unit(v) -> tuple:
    n = math.hypot(*v)
    if n < 1e-9:
        raise TextError(rule="D23", code="direction")
    return tuple(c / n + 0.0 for c in v)


def _cross(a, b) -> tuple:
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0])


def default_up(start) -> tuple:
    """What is up where the text says nothing, as in Partdown's six views:
    +z; from the top +y, from the bottom -y."""
    if abs(start[2]) > 0.9:
        return (0.0, math.copysign(1.0, start[2]), 0.0)
    return FRONT[1]


def front_of(d: Sheet) -> tuple:
    """``(from, up)`` of the front view: as stated, else Partdown's."""
    return d.front or FRONT


def _front(d, rest, _view):
    """``front [from D] [up D]``; a name here is one of Partdown's views."""
    if d.front or d.views:
        raise TextError(rule="D06", code="front_once")
    m = re.fullmatch(r"(?:from (.+?))?(?: ?\bup (.+))?", rest)
    if not m or not rest:
        raise TextError(code="syntax", text=f"front {rest}")
    v = {"from": FRONT[0]}
    if m[1]:
        v = (_side_view(d, m[1]) if m[1] in SIX_VIEWS
             else {"from": _direction(d, m[1])})
    if m[2]:
        v["up"] = _direction(d, m[2])
    up_dir = v.get("up") or default_up(v["from"])
    if math.hypot(*_cross(v["from"], up_dir)) < 1e-6:
        raise TextError(rule="D23", code="up_along")
    d.front = v["from"], up_dir


def _side_view(d, name: str) -> dict:
    """``from`` and ``up`` of one of the six views."""
    start, up_dir = front_of(d)
    right_dir = _cross(up_dir, start)
    base = right_dir, up_dir, start
    return {k: tuple(sum(w * r[i] for w, r in zip(f, base))
                     for i in range(3))
            for k, f in zip(("from", "up"), SIX_VIEWS[name])}


def _three(p, what="a point") -> tuple:
    if not isinstance(p, (list, tuple)) or len(p) not in (2, 3):
        raise TextError(rule="D23", code="place_2_3", what=what)
    p = [x.number(c, what) for c in p]
    # a place of the half section: Partdown's plane yz
    return (0.0, *p) if len(p) == 2 else tuple(p)


def turn_about_z(p, w: float) -> tuple:
    """``p`` turned by ``w`` degrees about z, +y towards -x."""
    c, s = math.cos(math.radians(w)), math.sin(math.radians(w))
    return (p[0] * c - p[1] * s, p[0] * s + p[1] * c, p[2])


def _free(d, name: str, what: str) -> None:
    if name in d.points or name in d.frames:
        raise TextError(rule="D06", code="exists", what=what, name=name)


def _place(d, text: str) -> dict:
    """``place(origin: P, z: D, x: D)`` as in Partdown: z is made a unit, x
    square to it, y = z cross x."""
    out = {}
    for part in x.split(text, ","):
        name, _, amount = (t.strip() for t in part.partition(":"))
        if name not in ("origin", "z", "x") or name in out or not amount:
            raise TextError(code="argument", text=part.strip())
        out[name] = amount
    if missing := {"origin", "z"} - set(out):
        raise TextError(code="arguments", needed=", ".join(
            f"{n}:" for n in sorted(missing)))
    o = (d.spot(out["origin"]) if re.fullmatch(PLACE, out["origin"])
         else _three(x.compute(out["origin"], d.values)))
    axis = _direction(d, out["z"])
    # left out, x is the global x, near that axis the global y
    v = (_direction(d, out["x"]) if "x" in out
         else AXES["y"] if abs(axis[0]) > 0.9 else AXES["x"])
    t = sum(p * q for p, q in zip(v, axis))
    return {"origin": o, "axis": axis,
            "x": _unit([p - t * q for p, q in zip(v, axis)])}


def _frame(d, rest, _view):
    m = x.parse(rf"({NAME}) = place\((.+)\)", "frame", rest)
    _free(d, m[1], "frame")
    d.frames[m[1]] = _place(d, m[2])


def _on(d, uv, where: str) -> tuple:
    """The place ``[u, v]`` of a plane: a principal one, moved along its
    normal by what stands in brackets, or that of a frame."""
    if m := re.fullmatch(r"(xy|xz|yz)(?:\((.+)\))?", where):
        i, j, n = PLANES[m[1]]
        o = x.number(x.compute(m[2], d.values), m[1]) if m[2] else 0.0
        return tuple(uv[0] * p + uv[1] * q + o * r
                     for p, q, r in zip(AXES[i], AXES[j], n))
    if m := re.fullmatch(r"place\((.+)\)", where):
        f = _place(d, m[1])
    elif where in d.frames:
        f = d.frames[where]
    else:
        raise TextError(rule="D02", code="frame", name=where)
    if "x" not in f:                  # a port knows no x of its own
        f = {**f, **_place(d, f"origin: {where}, z: {where}")}
    return tuple(o + uv[0] * p + uv[1] * q for o, p, q in zip(
        f["origin"], f["x"], _cross(f["axis"], f["x"])))


def _point(d, rest, _view):
    m = x.parse(rf"({NAME}) = (\[.+\])(?: on (.+))?", "point", rest)
    _free(d, m[1], "point")
    spot = x.compute(m[2], d.values)
    if m[3]:
        if len(spot) != 2:
            raise TextError(rule="D23", code="plane_point")
        spot = _on(d, [x.number(c, "a point") for c in spot], m[3])
    d.points[m[1]] = _three(spot)


def _arguments(d, text: str, kind: str) -> dict:
    out, seen, named = {}, set(), {}
    for part in x.split(text, ","):
        name, _, amount = part.partition(":")
        name, amount = name.strip(), amount.strip()
        if name not in ARGUMENTS[kind] or name in seen or not amount:
            raise TextError(code="argument", text=part.strip())
        seen.add(name)
        if name == "from" and amount in SIX_VIEWS:
            named = _side_view(d, amount)      # what is up unless stated
            out["from"] = named["from"]
        elif name in ("from", "up"):
            out[name] = _direction(d, amount)
        elif name in ("through", "at", "to"):
            out[name] = d.spot(amount)
        elif name == "about":
            out[name] = (((0.0, 0.0, 0.0), AXES[amount]) if amount in AXES
                         else d.axis_of(amount))
        elif name == "fold":
            out[name] = _folded_names(d, amount)
        elif name == "mark":
            out[name] = amount                # may still follow
        elif name in ("of", "beside", "under"):
            out[name] = d.view(amount)["name"]
        elif name == "title":
            out[name] = x.fill(amount.strip('"'), d.values)
        elif name in ("hidden", "behind"):
            out[name] = bool(x.compute(amount, d.values))
        else:
            out[name] = x.number(x.compute(amount, d.values), name)
    if named:
        out.setdefault("up", named["up"])
    if missing := NEEDED[kind] - set(out):
        raise TextError(code="arguments", needed=", ".join(
            f"{n}:" for n in sorted(missing)))
    if (w := out.pop("turn", 0.0)):
        # what is up turns with it, also where the text leaves it out
        start = out["from"]
        up_dir = out.get("up") or default_up(start)
        out |= {"from": turn_about_z(start, w), "up": turn_about_z(up_dir, w)}
    return out


def _folded_names(d, text: str) -> list:
    """``[tap_a, tap_b right]`` as ``(frame, side or None)``."""
    inner = x.parse(r"\[(.+)\]", "fold", text)[1]
    out = []
    for part in x.split(inner, ","):
        m = re.fullmatch(rf"({PLACE})(?: ({'|'.join(SIDES)}))?", part.strip())
        if not m or m[1] in [n for n, _ in out]:
            raise TextError(code="argument", text=part.strip())
        if m[1] not in d.frames:
            raise TextError(rule="D02", code="frame", name=m[1])
        out.append(m.groups())
    return out


def _view_stmt(d, rest, _view):
    m = x.parse(rf"({NAME}) = (look|section|detail)\((.+)\)", "view", rest)
    if any(v["name"] == m[1] for v in d.views):
        raise TextError(rule="D06", code="exists", what="view", name=m[1])
    partdim._full(d.views, MAX_VIEWS, "views")
    a = _arguments(d, m[3], m[2])
    if m[2] == "detail":
        a.setdefault("of", d.view(None)["name"])
        if d.view(a["of"])["kind"] == "detail":
            raise TextError(rule="D19", code="detail_detail")
        if a["d"] <= 0 or a.get("scale", 2) <= 1:
            raise TextError(rule="D23", code="detail_size")
        a["dia"] = a.pop("d")
    elif math.hypot(*_cross(a["from"], a.get("up")
                            or default_up(a["from"]))) < 1e-6:
        raise TextError(rule="D23", code="up_along")
    v = {"name": m[1], "kind": m[2], **a}
    if "fold" in a:
        if "to" in a:
            raise TextError(rule="D32", code="fold_bent", name=m[1])
        if missing := {"about", "through"} - set(a):
            raise TextError(code="arguments", needed=", ".join(
                f"{n}:" for n in sorted(missing)))
        # "about" in a view means that it bends
        v["fold"] = _fold(d, v, v.pop("about"), v["fold"])
    elif "about" in a or "to" in a:
        if missing := {"about", "through", "to"} - set(a):
            raise TextError(code="arguments", needed=", ".join(
                f"{n}:" for n in sorted(missing)))
        v["bend"] = _bend(v).angle
    d.views.append(v)
    if m[2] == "detail":                # it lies on the cut it enlarges
        camera(d, v).flat(v["at"])


def _nominal(d, rest: str) -> tuple:
    """``(rest, nominal, within)``: ``nominal(w, within: 1)`` taken out of a
    dimension, which prints that value and may measure so much beside it."""
    parts = x.split(rest, " ")
    at = [i for i, t in enumerate(parts)
          if t.startswith("nominal(") and t.endswith(")")]
    if len(at) != 1:
        return rest, None, None
    amount, *more = x.split(parts[at[0]][len("nominal("):-1], ",")
    within = [m[1] for t in more if (m := re.fullmatch(
        r" *within *: *(.+)", t))]
    if not amount.strip() or len(more) != 1 or not within:
        raise TextError(code="arguments", needed="a value, within:")
    parts[at[0]] = NOMINAL
    size, play = (x.number(x.compute(t.strip(), d.values), what)
                  for t, what in ((amount, "nominal"), (within[0], "within")))
    if size <= 0 or play <= 0:
        raise TextError(rule="D23", code="nominal_size")
    return " ".join(parts), size, play


def _dimension(d, rest, view):
    said = rest
    rest, nominal, within = _nominal(d, rest)
    for kind, pattern in MEASURES.items():
        if m := re.fullmatch(rf"({CALLED}): {pattern}"
                             rf"{TAIL}", rest):
            break
    else:
        raise TextError(code="syntax", text=f"dim {said}")
    name, *places, side, _nominal_here, text, ref = m.groups()
    if nominal is not None and kind in ("hole", "angle"):
        raise TextError(code="nominal_kind", name=name)
    if any(e["name"].lower() == name.lower() for e in d.dimensions):
        raise TextError(rule="D06", code="exists", what="dimension", name=name)
    partdim._full(d.dimensions, partdim.MAX_DIMENSIONS, "dimensions")
    about, after = None, ""
    if kind == "hole":
        spot, about, count, said, after = _hole(d, places[0])
        d.dimensions.append({
            "name": name, "kind": "hole", "points": [spot], "about": about,
            "count": count, "side": side, "ref": bool(ref), "view": view, "after": after,
            "text": x.fill(text[1:-1], d.values) if text else said})
        return
    if kind == "dia":
        kind, about = "diameter", d.axis_of(places[1])
        places = places[:1]
    ends = (_overall(d, name, side, view) if kind == "overall"
            else [d.spot(o) for o in places])
    # what stands in brackets may name a standard's limit
    if text and re.search(r"(±|%%p|[+\-−]) *[0-9{]",
                          re.sub(r"\([^()]*\)", "", text)):
        raise TextError(rule="D29", code="tolerance_text", name=name)
    d.dimensions.append({
        "name": name, "kind": "length" if kind == "overall" else kind,
        "points": ends,
        "about": about, "side": side, "ref": bool(ref), "view": view,
        "text": x.fill(text[1:-1], d.values) if text else ""})
    if nominal is not None:
        d.dimensions[-1] |= {"nominal": nominal, "within": within}
    if kind == "overall":
        d.dimensions[-1]["overall"] = True


def _overall(d, name: str, side: str | None, view: str) -> list:
    """The two ends of the whole body along the direction a side implies,
    left or lower one first. They lie on the faces of its box, which the host
    hands over: along another direction than the box it says nothing true."""
    if side not in SIDES:
        raise TextError(code="overall_side", name=name)
    if "box" not in d.form:
        raise TextError(rule="D21", code="missing", what="overall", data="box")
    v = d.view(view)
    if v["kind"] == "detail":
        raise TextError(rule="D07", code="overall_detail", name=name, view=view)
    cam = camera(d, v)
    along = cam.right if side in ("above", "below") else cam.up
    i = max(range(3), key=lambda k: abs(along[k]))
    if abs(along[i]) < 1 - 1e-9:
        raise TextError(rule="D28", code="overall_aslant", name=name, view=view)
    low, high = d.form["box"]
    if cam.turned:                      # true only along the axis of the turn
        if abs(_dot(along, cam.turned.axis)) < 1 - 1e-9:
            raise cam.turned.apart(name)
        base = cam.turned.origin
    else:                               # on the side the dimension stands
        base = [(a + b) / 2 for a, b in zip(low, high)]
        out = {"above": cam.up, "below": [-c for c in cam.up],
               "right": cam.right, "left": [-c for c in cam.right]}[side]
        far = sum(abs(c) * (b - a) / 2 for c, a, b in zip(out, low, high))
        base = [a + far * c for a, c in zip(base, out)]
    ends = [tuple(box[k] if k == i else base[k] + 0.0 for k in range(3))
            for box in (low, high)]
    return ends if along[i] > 0 else ends[::-1]


def _box(given) -> list:
    """The box round the whole body, checked: its lowest and highest
    corner."""
    if not isinstance(given, (list, tuple)) or len(given) != 2:
        raise partdim.wrong('"box" is two points, the lowest and the highest')
    low, high = (partdim.numbers(p, '"box"', 3) for p in given)
    if any(a > b for a, b in zip(low, high)):
        raise partdim.wrong('"box" is two points, the lowest and the highest')
    return [low, high]


def _hole(d, frame: str) -> tuple:
    """``(place on its wall, axis, count, text, what follows it)`` of the
    hole at a frame. How many are alike, how deep, which sinks: that is
    ``dim hole`` of 0.2, asked of the part's form. Where the part has none
    (it is not turned), only the equal round holes are counted."""
    if frame not in d.frames:
        raise TextError(rule="D02", code="frame", name=frame)
    if "." in frame:                  # whose holes are alike is not known
        raise TextError(rule="D04", code="hole_member", name=frame)
    o, a = d.axis_of(frame)
    if "profile" in d.form:
        try:
            answer = partdim.read(
                f"partdim 0.2\ndim hole {frame}\ndim all_like_it: dia {frame}",
                frames={frame: d.frames[frame]},
                **{k: v for k, v in d.form.items() if k not in ("cylinders", "box")})
        except PartError as e:
            raise TextError(rule=e.rule, code=e.code,
                            **e.params) from None
        # the first may name those on its circle, the last all that are alike
        m, *_more, every = [m for m in answer.dimensions
                            if m["kind"] == "hole"]
        radius, number = m["value"] / 2, every["count"]
        said = (f"{number}x " if number > 1 else "") + \
            m["printed"].removeprefix(f"{m['count']}x ")
    else:
        radius, number = _round_holes(d, frame, o, a)
        said = (f"{number}x " if number > 1 else "") + "⌀0"
    # the tolerance stands behind the diameter, not behind its sinks
    before, _, rest = said.partition("⌀")
    after = re.sub(r"^[0-9.]+", "", rest).replace("⌀", "%%c").replace(
        "°", "%%d")
    across = (0.0, 0.0, 1.0) if abs(a[2]) < 0.9 else (1.0, 0.0, 0.0)
    t = sum(p * q for p, q in zip(across, a))
    across = [p - t * q for p, q in zip(across, a)]
    long = math.hypot(*across)
    return (tuple(p + radius * q / long for p, q in zip(o, across)), (o, a),
            number, before + "<>" if rest else before, after)


def _round_holes(d, frame: str, o, a) -> tuple:
    """``(radius, how many)`` of the hole at a frame, by the part's round
    faces alone: those along its axis with its radius that also begin and end
    where it does -- a slotted hole of the same width is another."""
    def along(p):
        return sum(v * w for v, w in zip(p, a))

    found: dict = {}                 # (radius, line it runs on) -> its span
    for f in d.form.get("cylinders", ()):
        turned = along(f["axis"])
        if f["sense"] != "concave" or abs(abs(turned) - 1) > 1e-9:
            continue
        c, t = f["center_mm"], along(f["center_mm"])
        line = tuple(round(p - t * w, 3) + 0.0 for p, w in zip(c, a))
        ends = [v * turned for v in f["axial_span_mm"]]
        key = round(f["radius_mm"], 6), line
        ends += found.get(key, ())   # one hole may be cut into faces
        found[key] = min(ends), max(ends)
    t = along(o)
    here = [k for k in found if math.dist(
        k[1], [p - t * w for p, w in zip(o, a)]) < 2e-3]
    if not here:
        raise TextError(rule="D02", code="hole_none", name=frame)
    mine = min(here)
    return mine[0], sum(k[0] == mine[0] and math.dist(
        span, found[mine]) < partdim.EQUAL for k, span in found.items())


def _axis(d, rest, view):
    if m := re.fullmatch(rf"ring\((?:center: ({PLACE}), )?d: (.+)\)", rest):
        o, a = d.axis_of(m[1])
        partdim._full(d.axes, partdim.MAX_LINES, "axes")
        d.axes.append({"ring": x.number(x.compute(m[2], d.values), "d"),
                       "about": (o, a), "view": view})
        return
    if m := re.fullmatch(rf"({PLACE}) to ({PLACE}) about ({PLACE})", rest):
        partdim._full(d.axes, partdim.MAX_LINES, "axes")
        d.axes.append({"arc": [d.spot(n) for n in m.groups()], "view": view})
        return
    m = x.parse(rf"({PLACE}) to ({PLACE})", "axis", rest)
    partdim._full(d.axes, partdim.MAX_LINES, "axes")
    d.axes.append({"points": [d.spot(m[1]), d.spot(m[2])], "view": view})


def _line(d, rest, view):
    m = x.parse(rf"(hidden|thin) ({PLACE}) to ({PLACE})", "line", rest)
    partdim._full(d.lines, partdim.MAX_LINES, "lines")
    d.lines.append({"kind": m[1], "points": [d.spot(m[2]), d.spot(m[3])],
                    "view": view})


def _note(d, rest, view):
    m = x.parse(rf'"([^"]*)"(?: at ({PLACE}))?', "note", rest)
    partdim._full(d.notes, partdim.MAX_NOTES, "notes")
    d.notes.append({"text": x.fill(m[1], d.values), "view": view,
                    "at": d.spot(m[2]) if m[2] else None})


def _lettering(d, rest, view):
    """What stands on the part itself, written as Partdown's ``text(…)``."""
    m = x.parse(rf'text\("([^"]*)", height: (.+), at: ({PLACE})\)',
                "lettering", rest)
    partdim._full(d.letterings, partdim.MAX_NOTES, "letterings")
    d.letterings.append({
        "text": x.fill(m[1], d.values), "at": d.spot(m[3]), "view": view,
        "height": x.number(x.compute(m[2], d.values), "height")})


def _finish(d, rest, view):
    m = x.parse(rf'({PLACE}) ra (.+?)(?: to (.+?))?(?: "([^"]*)")?', "finish",
                rest)
    ra = [f"{x.number(x.compute(z, d.values), 'ra'):g}" for z in m.group(2, 3)
          if z]
    partdim._full(d.finishes, partdim.MAX_AT_SHAPE, "finishes")
    d.finishes.append({"at": d.spot(m[1]), "view": view, "ra": "-".join(ra),
                       "text": x.fill(m[4] or "", d.values)})


def _table(d, rest, _view):
    m = x.parse(rf'({NAME}) "([^"]+)"(?: columns "([^"]+)")?', "table", rest)
    d.tables.append({"name": m[1], "head": [
        c.strip() for c in x.fill(m[2], d.values).split("|")],
                     "rows": [], "columns":
                     [x.fill(c.strip(), d.values) for c in m[3].split("|")]
                     if m[3] else []})


def _row_stmt(d, rest, _view):
    m = x.parse(rf'({NAME}) "([^"]*)"', "row", rest)
    for t in d.tables:
        if t["name"] == m[1]:
            cells = [x.fill(c.strip(), d.values) for c in m[2].split("|")]
            if t["columns"] and len(cells) != len(t["columns"]):
                raise TextError(rule="D25", code="cells",
                                cells=len(cells), name=m[1],
                             count=len(t["columns"]),
                             columns=", ".join(t["columns"]))
            partdim._full([r for u in d.tables for r in u["rows"]],
                          partdim.MAX_ROWS, "rows of tables")
            t["rows"].append(cells)
            return
    raise TextError(rule="D02", code="table", name=m[1])


def _flow(d, rest, view):
    m = x.parse(rf"({PLACE}) to ({PLACE})", "flow", rest)
    d.flow = (d.spot(m[1]), d.spot(m[2]), view)


def _let(d, rest, _view):
    m = x.parse(rf"({NAME}) = (.+)", "let", rest)
    if m[1] in d.values:
        raise TextError(rule="D06", code="exists", what="value", name=m[1])
    d.values[m[1]] = x.compute(m[2], d.values)


def _offered(d, word: str) -> dict:
    """What the host can add. One that does not say so would pass over the
    line without a word."""
    if d.offered is None:
        raise TextError(rule="D04", code="extra_host", word=word)
    return d.offered


def _extra(d, rest, _view):
    """``extra auto|none [KIND]``: a later line counts."""
    m = x.parse(rf"(auto|none)(?: ({'|'.join(KINDS)}))?", "extra", rest)
    offered = _offered(d, "extra")
    if m[2] and m[2] not in offered:
        raise TextError(rule="D04", code="extra_kind", kind=m[2])
    for kind in [m[2]] if m[2] else offered:
        d.extra[kind] = list(offered[kind]) if m[1] == "auto" else []


def _without(d, rest, _view):
    name = x.parse(rf"({CALLED})", "without", rest)[1]
    if not any(name in names for names in _offered(d, "without").values()):
        raise TextError(rule="D02", code="extra_name", name=name)
    d.without.add(name)


def _of_host(d, word: str, name: str, view: str) -> None:
    """Has the host this member or seam, and does the view not show it yet?"""
    kind = f"{word}s"
    if kind not in (d.offered or {}):
        raise TextError(rule="D04", code="item_kind", word=word, kind=kind)
    if name not in d.offered[kind]:
        raise TextError(rule="D02", code="item_name", word=word, name=name)
    shown = getattr(d, kind)
    if any(e["name"] == name and e["view"] == view for e in shown):
        raise TextError(rule="D06", code="item_twice", word=word, name=name,
                        view=view)
    partdim._full(shown, MAX_ITEMS, kind)


def _balloon(d, rest, view):
    """``balloon MEMBER [at PLACE]``: its position number, which the host
    knows."""
    m = x.parse(rf"({CALLED})(?: at ({PLACE}))?", "balloon", rest)
    _of_host(d, "balloon", m[1], view)
    d.balloons.append({"name": m[1], "view": view,
                       "at": d.spot(m[2]) if m[2] else None})


def _weld(d, rest, view):
    """``weld NAME``: the symbol of a seam; what it says the host knows."""
    name = x.parse(rf"({CALLED})", "weld", rest)[1]
    _of_host(d, "weld", name, view)
    d.welds.append({"name": name, "view": view})


def _extras(given) -> dict | None:
    """What a host can add, checked: kind -> names."""
    if given is None:
        return None
    if not isinstance(given, dict) or set(given) - set(KINDS):
        raise partdim.wrong('"extras" is an object with ' + ", ".join(KINDS))
    for kind, names in given.items():
        if not isinstance(names, (list, tuple)) or not all(
                isinstance(n, str) and re.fullmatch(CALLED, n)
                for n in names):
            raise partdim.wrong(f'"{kind}" in "extras" is a list of names')
    return given


def _left_to_add(d: Sheet) -> None:
    """Takes out of ``extra`` what the text leaves out, and what it writes
    itself."""
    dims = {m["name"].lower() for m in d.dimensions}
    written = {"dims": dims, "overall": dims,
               **{kind: {e["name"].lower() for e in getattr(d, kind)}
                  for kind in ("balloons", "welds")}}
    for kind, names in d.extra.items():
        d.extra[kind] = [
            n for n in names if n not in d.without
            and n.lower() not in written[kind]]


def _forgotten(d: Sheet) -> list:
    """Warnings: where a sheet writes balloons itself, the parts that have
    none on it, and likewise its welds. What the text leaves out by name, or
    limits to another sheet, is no oversight."""
    def missing(kind):
        if not (written := {e["name"] for e in getattr(d, kind)}):
            return []
        told = written | d.without | set(d.extra[kind]) | {
            n for k, n in d.passed if k == kind}
        return [n for n in dict.fromkeys(d.offered[kind]) if n not in told]

    return [Message("no_balloon", name=n) for n in missing("balloons")] + [
        Message("no_weld", name=n) for n in missing("welds")]


STATEMENTS = {"front": _front, "let": _let, "frame": _frame,
              "point": _point, "view": _view_stmt,
              "dim": _dimension, "axis": _axis,
              "line": _line, "note": _note, "finish": _finish,
              "lettering": _lettering,
              "balloon": _balloon, "weld": _weld,
              "table": _table, "row": _row_stmt, "flow": _flow,
              "extra": _extra, "without": _without}
NO_VIEW = ("front", "let", "frame", "point", "view", "table", "row",
           "extra", "without")


# ----------------------------------------------------- what a view measures


ON_CUT = 0.01


class _Turned:
    """A cut of which some parts are turned about an axis into the picture.
    Each part is a half plane from that axis and has a number from 1 on."""

    def half(self, p) -> int | None:
        """The number of the part a place lies in, 0 on the axis, ``None``
        off the cut."""
        away = _across([a - b for a, b in zip(p, self.origin)], self.axis)
        if math.hypot(*away) < ON_CUT:
            return 0
        for i, u, _angle in self.parts():
            t = _dot(away, u)
            if t > 0 and math.dist(away, [t * c for c in u]) < ON_CUT:
                return i
        return None

    def angle_of(self, i: int) -> float:
        """By how many degrees a part is turned, right-handed."""
        return next((w for n, _, w in self.parts() if n == i), 0.0)

    def on(self, p) -> int:
        """:meth:`half`; a place off the cut is refused."""
        if (i := self.half(p)) is None:
            raise self.astray([round(c, 3) + 0.0 for c in p])
        return i

    def half_of_line(self, o, along) -> int:
        """The part an axis lies in, also where it starts on the bend."""
        if i := self.on(o):
            return i
        return next(filter(None, (self.half([a + s * b for a, b in zip(
            o, along)]) for s in (10, -10))), 0)

    def turn(self, v, angle: float) -> tuple:
        """A direction turned about the axis."""
        c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
        t, w = _dot(v, self.axis) * (1 - c), _cross(self.axis, v)
        return tuple(p * c + q * s + a * t
                     for p, q, a in zip(v, w, self.axis))

    def turned(self, p) -> tuple:
        """Where a place of the part stands in the picture."""
        if not (angle := self.angle_of(self.on(p))):
            return tuple(p)
        away = self.turn([a - b for a, b in zip(p, self.origin)], angle)
        return tuple(a + b for a, b in zip(self.origin, away))


@dataclass
class Bend(_Turned):
    """A section in two half planes that meet in an axis: the first lies in
    the picture, the second is turned about the axis until it does, too."""
    view: str
    origin: tuple
    axis: tuple
    first: tuple                     # from the axis into each half
    second: tuple
    normal: tuple                    # of the picture
    angle: float                     # the second turns by, right-handed

    def parts(self) -> list:
        return [(1, self.first, 0.0), (2, self.second, self.angle)]

    def astray(self, place) -> PartError:
        return TextError(rule="D31", code="off_halves", view=self.view,
                         place=place)

    def apart(self, name: str) -> PartError:
        return PartError(rule="D28", code="across_bend", name=name,
                         view=self.view)


@dataclass
class Fold(_Turned):
    """A flat section with single holes turned into it. Part 1 is its plane,
    on both sides of the axis; from 2 on the half planes the holes lie in,
    numbered as the text names them."""
    view: str
    origin: tuple
    axis: tuple
    across_axis: tuple               # in the picture, square to the axis
    normal: tuple
    holes: list                      # (from the axis to the hole, angle)

    def parts(self) -> list:
        u = self.across_axis
        return [(1, u, 0.0), (1, tuple(-c for c in u), 0.0),
                *((i, *h) for i, h in enumerate(self.holes, 2))]

    def astray(self, place) -> PartError:
        return TextError(rule="D31", code="off_fold", view=self.view,
                         place=place)

    def apart(self, name: str) -> PartError:
        return PartError(rule="D28", code="across_fold", name=name,
                         view=self.view)


def _across(v, axis) -> tuple:
    """What of ``v`` stands square to the axis."""
    t = _dot(v, axis)
    return tuple(a - t * b for a, b in zip(v, axis))


def _bend(v: dict) -> Bend:
    """How a section with ``about`` and ``to`` bends, or why it cannot."""
    o, axis = v["about"]
    first, second = (_across([a - b for a, b in zip(v[k], o)], axis)
                     for k in ("through", "to"))
    for key, u in (("through", first), ("to", second)):
        if math.hypot(*u) < ON_CUT:
            raise TextError(rule="D31", code="bend_on_axis", name=v["name"],
                            argument=key)
    if abs(_dot(axis, v["from"])) > 1e-3 \
            or abs(_dot(first, v["from"])) > ON_CUT:
        raise TextError(rule="D31", code="bend_plane", name=v["name"])
    first, second = _unit(first), _unit(second)
    if math.dist(first, second) < 1e-3:
        raise TextError(rule="D31", code="bend_same", name=v["name"])
    back = [-c for c in first]
    return Bend(v["name"], o, axis, first, second, v["from"], math.degrees(
        math.atan2(_dot(_cross(second, back), axis), _dot(second, back))))


def _fold(d: Sheet, v: dict, about: tuple, named: list) -> dict:
    """What a section says of the holes turned into it, or why one cannot be.
    Whether the body lets it is for the program that has the solid."""
    name, (o, axis) = v["name"], about
    off = [a - b for a, b in zip(v["through"], o)]
    if abs(_dot(axis, v["from"])) > 1e-3 or abs(_dot(off, v["from"])) > ON_CUT:
        raise TextError(rule="D32", code="fold_plane", name=name)
    cam = camera(d, {k: w for k, w in v.items() if k != "fold"})
    across = _unit(_cross(axis, v["from"]))
    # which way each side word points along ``across``
    sides = {"right": _dot(across, cam.right), "above": _dot(across, cam.up)}
    sides |= {"left": -sides["right"], "below": -sides["above"]}
    sides = {k: w for k, w in sides.items() if abs(w) > 1e-3}
    holes = []
    for hole, side in named:
        u = _to_hole(name, hole, o, axis, d.axis_of(hole))
        near = _dot(u, across)
        if side is None:
            if abs(near) < 1e-3:
                raise TextError(rule="D32", code="fold_between", name=name,
                                hole=hole, sides=" / ".join(
                                    k for k in SIDES if k in sides))
            side = max(sides, key=lambda k: sides[k] * near)
        elif side not in sides:
            raise TextError(rule="D32", code="fold_side", name=name,
                            hole=hole, side=side, sides=" / ".join(
                                k for k in SIDES if k in sides))
        to = [math.copysign(1, sides[side]) * c for c in across]
        if math.dist(u, to) < 1e-4:
            angle = 0.0                  # it lies there already
        elif math.dist(u, [-c for c in to]) < 1e-4:
            raise TextError(rule="D32", code="fold_across", name=name,
                            hole=hole)
        else:
            angle = math.degrees(math.atan2(_dot(_cross(u, to), axis),
                                            _dot(u, to)))
        for other in holes:
            # a place there would stand in the picture twice
            if math.dist(u, other["toward"]) < 1e-4 \
                    and abs(angle - other["angle"]) > 1e-2:
                raise TextError(rule="D32", code="fold_apart", name=name,
                                hole=hole, other=other["hole"])
        spot, along = d.axis_of(hole)
        holes.append({"hole": hole, "origin": spot, "axis": along,
                      "toward": u, "angle": angle, "side": side})
    return {"about": about, "holes": holes}


def _to_hole(view: str, hole: str, o, axis, line) -> tuple:
    """The direction from the axis of a section to a hole whose own axis lies
    in one plane with it."""
    spot, along = line
    away = _across([a - b for a, b in zip(spot, o)], axis)
    if math.hypot(*away) < ON_CUT:
        raise TextError(rule="D32", code="fold_on_axis", name=view, hole=hole)
    u, out = _unit(away), _across(along, axis)
    if math.hypot(*out) > 1e-3:
        out = _unit(out)
        t = _dot(away, out)
        if math.dist(away, [t * c for c in out]) > ON_CUT:
            raise TextError(rule="D32", code="fold_skew", name=view, hole=hole)
        u = tuple(math.copysign(1, t) * c for c in out)
    return u


@dataclass
class Camera:
    """What is right, up and towards the viewer in a view. Of a bent section
    ``bend`` says which half a place lies in, of one with holes turned into
    it ``fold`` says with which hole a place turns."""
    right: tuple
    up: tuple
    toward: tuple
    bend: Bend | None = None
    fold: Fold | None = None

    @property
    def turned(self) -> Bend | Fold | None:
        return self.bend or self.fold

    def flat(self, p) -> tuple:
        """Where a place lies in the view, in a bent section or beside a
        folded hole after the turn; one off such a cut is refused."""
        if self.turned:
            p = self.turned.turned(p)
        return _dot(p, self.right), _dot(p, self.up)


def _dot(a, b) -> float:
    return sum(p * q for p, q in zip(a, b))


def camera(d: Sheet, view: dict) -> Camera:
    """How a view looks at the part; a detail as the view it enlarges."""
    if view["kind"] == "detail":
        return camera(d, d.view(view["of"]))
    start = view["from"]
    right = _unit(_cross(view.get("up") or default_up(start), start))
    return Camera(right, _cross(start, right), start,
                  _bend(view) if "about" in view else None,
                  _folds(view) if "fold" in view else None)


def _folds(view: dict) -> Fold:
    o, axis = view["fold"]["about"]
    return Fold(view["name"], o, axis, _unit(_cross(axis, view["from"])),
                view["from"], [(h["toward"], h["angle"])
                               for h in view["fold"]["holes"]])


def _in_halves(m: dict, cam: Camera) -> tuple | None:
    """A dimension in a bent or folded section: does it measure there what is true? The
    direction of its axis, as the picture shows it."""
    bend, axis = cam.turned, None
    # the wall of a hole is looked for below
    halves = [] if m["kind"] == "hole" else [bend.on(p) for p in m["points"]]
    if m["about"]:
        o, axis = m["about"]
        i = bend.half_of_line(o, axis)
        if m["kind"] == "hole":         # its wall where the cut meets it
            n = bend.turn(bend.normal, -bend.angle_of(i))
            out = [a - b for a, b in zip(m["points"][0], o)]
            side = _cross(n, axis)
            if math.hypot(*side) > 1e-3:
                side = _unit(side)
                r = math.copysign(math.hypot(*out), _dot(side, out))
                m["points"] = [tuple(a + r * b for a, b in zip(o, side))]
        halves.append(i)
        axis = bend.turn(axis, bend.angle_of(i))
    along = {"above": cam.right, "below": cam.right,
             "left": cam.up, "right": cam.up}.get(m["side"])
    if len(set(halves) - {0}) > 1 and not (
            m["kind"] == "length" and along
            and abs(_dot(along, bend.axis)) > 0.999):
        raise bend.apart(m["name"])
    return axis


def _own_value(name: str, values: dict):
    """The value a dimension is named like, ``l`` or ``nozzle_1.l`` of a part
    of an assembly; ``None`` where there is none."""
    if (own := partdim._spelled(name, values)) is not None:
        return values[own]
    for part in name.split("."):
        own = (partdim._spelled(part, values) if isinstance(values, dict)
               else None)
        if own is None:
            return None
        values = values[own]
    return values


def _measure(d: Sheet, m: dict) -> None:
    """``value`` and ``printed`` of a dimension, as its view shows it."""
    cam = camera(d, d.view(m["view"]))
    shown_axis = (_in_halves(m, cam) if cam.turned
                  else m["about"] and m["about"][1])
    p = [cam.flat(o) for o in m["points"]]
    name, kind = m["name"], m["kind"]
    if kind in ("diameter", "hole"):
        o, axis = m["about"]
        away = [a - b for a, b in zip(m["points"][0], o)]
        t = _dot(away, axis)
        value = 2 * math.dist(away, [t * c for c in axis])
        if 1e-3 <= abs(_dot(shown_axis, cam.toward)) <= 0.999:
            raise PartError(rule="D28", code="axis_aslant", name=name,
                            view=m["view"])
    elif kind == "radius":
        value = math.dist(*p)
        _whole(m, value, math.dist(*m["points"]))
    elif kind == "angle":
        if min(math.dist(p[0], p[1]), math.dist(p[0], p[2])) < 1e-6:
            raise TextError(rule="D07", code="nothing", name=name)
        w = abs(math.degrees(
            math.atan2(p[1][1] - p[0][1], p[1][0] - p[0][0])
            - math.atan2(p[2][1] - p[0][1], p[2][0] - p[0][0]))) % 360
        value = min(w, 360 - w)
    else:
        dx, dy = (abs(a - b) for a, b in zip(*p))
        value = (dx if m["side"] in ("above", "below") else
                 dy if m["side"] in ("left", "right") else math.hypot(dx, dy))
        real = math.dist(*m["points"])
        if m["side"] == "true":
            value = real
        elif m["side"] is None:
            _whole(m, value, real)
    if value < partdim.SMALLEST:
        raise TextError(rule="D07", code="nothing", name=name)
    own = _own_value(name, d.values)
    if isinstance(own, (int, float)) and not isinstance(own, bool) \
            and abs(own - m.get("nominal", value)) > 0.01:
        if "nominal" in m:
            raise TextError(rule="D01", code="nominal_value", name=name,
                            nominal=m["nominal"], value=own)
        raise TextError(rule="D01", code="differs", name=name,
                        measured=value, value=own)
    m["value"] = value
    m["tolerance"] = d.tolerances.get(name.lower())
    _near_nominal(d, m)
    shown = partdim._number(m) + ("°" if kind == "angle" else "")
    if kind in ("diameter", "hole"):
        shown = "⌀" + shown
    elif kind == "radius":
        shown = "R" + shown
    out = (m["text"] or "<>").replace("<>", shown) + m.get("after", "")
    out = out.replace("%%c", "⌀").replace("%%d", "°").replace("%%p", "±")
    m["printed"] = f"({out})" if m["ref"] else out


def _near_nominal(d: Sheet, m: dict) -> None:
    """The size a dimension prints in place of the measured one, stated by
    the text or by the part's tolerance: is the measured one near enough?"""
    name, value, t = m["name"], m["value"], m["tolerance"]
    of_part = d.nominals.get(name.lower())
    if "nominal" in m:
        size, within = m["nominal"], m.pop("within")
        if abs(value - size) > within + 1e-9:
            raise TextError(rule="D30", code="nominal_off", name=name,
                            measured=value, nominal=size, within=within)
        if of_part is not None and abs(of_part - size) > 1e-9:
            raise PartError(rule="D20", code="nominal_two", name=name,
                            nominal=size, tolerance=of_part)
    elif of_part is not None:
        m["nominal"] = of_part
    if "nominal" not in m or not t:
        return
    # a fit is finer than any rounding
    plus, minus = (0, 0) if "fit" in t else (t["plus"], t["minus"])
    if not -minus - 0.005 <= value - m["nominal"] <= plus + 0.005:
        raise PartError(rule="D20", code="tolerance_outside", name=name,
                        measured=value, nominal=m["nominal"])


def _whole(m: dict, shown: float, length: float) -> None:
    if length - shown > 0.01:
        raise PartError(rule="D28", code="foreshortened", name=m["name"],
                        view=m["view"], shown=shown, length=length)


def _marked(d: Sheet, v: dict) -> None:
    """A section line needs a view the section stands square to."""
    on = d.view(v["mark"])
    cam = camera(d, on)
    if "about" in v and abs(_dot(v["about"][1], cam.toward)) < 0.999 \
            or cam.turned and abs(_dot(v["from"], cam.turned.axis)) < 0.999:
        raise PartError(rule="D28", code="mark_bend", name=v["name"],
                        view=on["name"])
    if abs(_dot(v["from"], cam.toward)) > 1e-3:
        raise PartError(rule="D28", code="mark_aslant", name=v["name"],
                        view=on["name"])


PLACED = {"axis": "axes", "line": "lines", "note": "notes",
          "finish": "finishes", "lettering": "letterings",
          "balloon": "balloons", "weld": "welds"}


def _on_cut(d: Sheet, word: str, view: str) -> None:
    """What was just entered stands on the cut of a bent or folded
    section."""
    cam = camera(d, d.view(view))
    if not cam.turned:
        return
    if word == "flow":
        places = d.flow[:2]
    else:
        e = getattr(d, PLACED[word])[-1]
        places = [*e.get("points", ()), *e.get("arc", ()),
                  *([e["at"]] if e.get("at") else ()),
                  *([e["about"][0]] if "ring" in e else ())]
    for p in places:
        cam.turned.on(p)


def _frames(given) -> dict:
    """Frames checked as in 0.2; each may also say where its x points."""
    if not isinstance(given, dict):
        raise partdim.wrong('"frames" is an object of names')
    partdim.Shape({n: {k: v for k, v in f.items() if k != "x"}
                   if isinstance(f, dict) else f for n, f in given.items()})
    out = {}
    for name, f in given.items():
        out[name] = f = dict(f, axis=_unit(f["axis"]))
        if "x" in f:
            v = partdim.numbers(f["x"], f'the x of the frame "{name}"', 3)
            t = _dot(v, f["axis"])
            f["x"] = _unit([p - t * q for p, q in zip(v, f["axis"])])
    return out


@x.limited
def read(text: str, values: dict, frames: dict | None = None,
         sheet: str = "workshop", tolerances: dict | None = None,
         form: dict | None = None, points: dict | None = None,
         extras: dict | None = None) -> Sheet:
    """The text with the numbers of one part, for one sheet.

    ``values``      name -> number, text, true/false, ``None``, row or rows
    ``frames``      name -> ``{"origin": [x, y, z], "axis": [x, y, z]}``,
                    perhaps with ``"x"``, where its x points; that of a part of
                    an assembly is named ``"nozzle_1.end_b"``
    ``points``      name -> ``[x, y, z]``, or ``[r, z]`` of the half section
    ``tolerances``  name -> ``{"fit": "H7"}`` or ``{"plus": 0, "minus": 0.1}``,
                    these perhaps with ``"nominal"``, the size to print
    ``form``        what ``hole`` reads: ``profile``, ``holes``, ``threads``
                    and ``unread`` of 0.2, or only ``cylinders``, the round
                    faces as ``partup inspect`` lists them. What ``overall``
                    measures: ``box``, the lowest and the highest corner of
                    the box round the whole body, along x, y and z
    ``extras``      what the host can add by itself, kind (:data:`KINDS`) ->
                    names. ``extra`` of the result has those it is to add,
                    ``balloons`` and ``welds`` those the text writes itself;
                    without it ``extra``, ``without``, ``balloon`` and
                    ``weld`` are refused
    """
    if sheet not in SHEETS:
        raise TextError(code="sheet", name=sheet)
    text_lines = list(x.statements(text))
    if not text_lines or text_lines[0][1] != "partdim 0.3":
        raise TextError(code="header_views").at(1)
    d = Sheet(partdim._values(values), _frames(frames or {}), sheet)
    d.points = {n: _three(p, f'the point "{n}"')
                for n, p in (points or {}).items()}
    d.form = dict(form or {})
    if d.form.get("box") is not None:
        d.form["box"] = _box(d.form["box"])
    else:
        d.form.pop("box", None)
    d.offered = _extras(extras)
    d.extra = {kind: [] for kind in d.offered or ()}
    for name, t in (tolerances or {}).items():
        given = {k: v for k, v in t.items() if k in (
            "fit", "plus", "minus")} if isinstance(t, dict) else t
        d.tolerances[name.lower()] = partdim._tolerance(
            partdim.Drawing(), name, given)["given"]
        if isinstance(t, dict) and "nominal" in t:
            if "fit" in t:
                raise PartError(rule="D24", code="tolerance_place", name=name)
            d.nominals[name.lower()] = partdim._own(
                name, lambda t=t: x.number(t["nominal"], "nominal"))

    def run_one(nr, word, rest):
        try:
            if word not in STATEMENTS:
                raise TextError(rule="D04", code="statement", word=word,
                                version=" 0.3",
                             known=", ".join(STATEMENTS))
            # blanks that line statements up mean nothing outside quotes
            rest = "".join(t if t.startswith('"') else re.sub(" +", " ", t)
                           for t in re.split(r'("[^"]*")', rest)).strip()
            rest, applies = x.condition(x.names_computed(rest, d.values),
                                        d.values)
            if word not in ("let", "frame", "point", "view", "flow") and (
                    m := re.fullmatch(r"(.+?) on (\w+)", rest)):
                rest = m[1]
                if m[2] not in SHEETS:
                    raise TextError(code="sheet", name=m[2])
                applies = applies and m[2] == sheet
            view = None
            if word not in NO_VIEW and (
                    m := re.fullmatch(rf"(.+) in ({NAME})", rest)):
                rest, view = m.groups()
            if not applies:
                if word == "dim":
                    d.left_out.add(rest.split(":")[0].lower())
                elif word in ("balloon", "weld"):
                    d.passed.add((f"{word}s", rest.split(" ")[0]))
                return
            if word in NO_VIEW or (
                    word == "note" and view is None and rest.endswith('"')):
                STATEMENTS[word](d, rest, None)
            elif word in ("axis",) and view is None:
                STATEMENTS[word](d, rest, None)      # in every view
            else:
                STATEMENTS[word](d, rest, d.view(view)["name"])
                if word == "flow" or word in PLACED:
                    _on_cut(d, word, view)
            if word in ("dim", "view"):
                (d.dimensions if word == "dim" else d.views)[-1]["line"] = nr
        except PartError as e:
            raise e.at(nr)

    x.run(x.tree(text_lines[1:]), d.values, run_one)
    for entries, check in ((d.dimensions, _measure),
                           ([v for v in d.views if "mark" in v], _marked)):
        for m in entries:
            try:
                check(d, m)
            except PartError as e:
                raise e.at(m["line"])
    _left_to_add(d)
    there = {m["name"].lower() for m in d.dimensions} | d.left_out | {
        n.lower() for k in ("dims", "overall") for n in d.extra.get(k, ())}
    d.warnings += [Message("unshown", name=n) for n in tolerances or {}
                   if n.lower() not in there] + _forgotten(d)
    return d
