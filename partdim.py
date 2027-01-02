"""PartDim: what the drawing of a finished turned part shows.

:func:`read` takes a PartDim text and the numbers of the part and gives a
:class:`Drawing`: every dimension measured and checked, with its printed text,
and the lines, notes, symbols, details and tables beside it. Neither values nor
shape are changed, and *where* a dimension stands is for the program that
draws. The language is described in SPEC.md.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

import partdim_auto
from partdim_expr import (MAX_NUMBER, NAME, PartError, Table, TextError,
                          Values, compute, condition, fill, limited,
                          names_computed, number, outside_strings, parse,
                          point, run, spent, split, statements, tree, work)
from partdim_messages import MESSAGES, Message, say
from partdim_shape import (EQUAL, SMALLEST, Frame, Group, Hole, Shape, centre,
                           distance, missing, numbers, wrong)

# what a host application builds on: SPEC.md, section 6.1
__all__ = ["Drawing", "EQUAL", "Frame", "Group", "Hole", "MESSAGES", "Message",
           "PartError", "RELEASE", "SHEETS", "SMALLEST", "STATEMENTS", "Shape", "Table",
           "TextError", "VERSIONS", "centre", "decimals", "lookup", "on_sheet", "read",
           "say"]

RELEASE = "0.3.4"           # of these modules, as in pyproject.toml
VERSIONS = ("0.1", "0.2")   # of the language, named in the first line
SHEETS = ("workshop", "customer")
UP = {"right": 0.0, "up": 90.0, "left": 180.0, "down": 270.0}
# what a drawing carries: more is a mistake, and each takes time to place
MAX_DIMENSIONS = 120
MAX_AT_SHAPE = 40           # finishes, and notes with a place
MAX_NOTES = 100
MAX_LINES = 100
MAX_DETAILS = 12
MAX_MARKS = 12
MAX_ROWS = 200              # of all tables together
MAX_COLUMNS = 20            # of one table
MAX_HOLES_MARKED = 200


@dataclass
class Drawing:
    """What a text says about its drawing. SPEC.md, section 6 lists the keys
    of the entries."""
    values: dict = field(default_factory=dict)
    shape: Shape = field(default_factory=Shape)
    points: dict = field(default_factory=dict)      # name -> (r, z)
    dimensions: list = field(default_factory=list)
    lines: list = field(default_factory=list)
    notes: list = field(default_factory=list)
    finishes: list = field(default_factory=list)
    at_shape: list = field(default_factory=list)    # finishes and such notes
    details: list = field(default_factory=list)
    marks: list = field(default_factory=list)
    tables: list = field(default_factory=list)
    flow: int | None = None                         # +1 or -1 along z
    extra: dict = field(default_factory=lambda: dict.fromkeys(SHEETS, False))
    added: dict = field(default_factory=dict)       # sheet -> dimensions
    open: dict | None = None                        # sheet -> sizes
    warnings: list = field(default_factory=list)
    work: float = 0.0           # of the 600 000 units one text may take


def on_sheet(entries, sheet: str) -> list:
    """The entries that stand on this sheet."""
    return [e for e in entries if e.get("sheet") in (None, sheet)]


# ----------------------------------------------------------- statements

PATTERNS = {
    "point": rf"({NAME}) = (.+)",
    "cross": r"(hidden|center) at (.+) \(dia: (.+)\)",
    "note": rf'"([^"]*)"(?: at ({NAME}))?',
    "table": rf'({NAME}) "([^"]+)"(?: columns "([^"]+)")?',
    "row": rf'({NAME}) "([^"]*)"',
    "view": rf"({NAME}) = detail\(at: ({NAME}), (.+)\)",
    "mark": r"ring\((.+)\)",
    "finish": rf'({NAME}) ra (.+?)(?: "([^"]*)")?',
    "flow": rf"({NAME}) to ({NAME})",
    "extra": r"(auto|none)",
    "dim": "",                          # its own patterns: MEASURES, SHORT
}
STATEMENTS = tuple(sorted(PATTERNS))
# a measure, then perhaps a side and a text
MEASURES = {
    "diameter": rf"dia ({NAME})",
    "vertex": rf"angle ({NAME}) from ({NAME}) to ({NAME})",
    "between": rf"angle ({NAME}) to ({NAME})",
    "chain": rf"angles around ({NAME}(?:, *{NAME})+)(?: from ({NAME}))?",
    "chamfer": rf"chamfer ({NAME})",
    "distance": rf"({NAME}) to ({NAME})",
}
BEHIND = r'(?: (above|below|left|right))?(?: "([^"]*)")?'
# only names, looked up on the shape, one of them perhaps with a text
SHORT = rf'(?:(dia|hole) )?({NAME}(?:, *{NAME})*)(?: "([^"]*)")?'

# the statements of 0.1, all there were
FIRST = {
    "point": PATTERNS["point"],
    "cross": PATTERNS["cross"],
    "dim": (rf"{NAME}: (?:dia {NAME} (?:left|right)"
            rf"|angle {NAME} from {NAME} to {NAME}"
            rf'|{NAME} to {NAME} (?:above|below))(?: "[^"]*")?'),
    "note": r'"[^"]*"',
}


def _statement(d: Drawing, word: str, rest: str) -> None:
    """One statement of version 0.2, entered in the drawing."""
    if word not in PATTERNS:
        raise TextError(rule="D04", code="statement", word=word, version="",
                        known=", ".join(STATEMENTS))
    rest, applies = condition(names_computed(rest, d.values), d.values)
    sheet = detail = None
    if word not in ("point", "flow") and (
            m := re.fullmatch(r"(.+?) on (\w+)", rest)):
        rest, sheet = m.groups()
        if sheet not in SHEETS:
            raise TextError(code="sheet", name=sheet)
    if word in ("dim", "note", "finish") and (
            m := re.fullmatch(rf"(.+?) in ({NAME})", rest)):
        rest, detail = m.groups()
    if word == "dim":
        _dim(d, rest, applies, sheet, detail)
        return
    m = parse(PATTERNS[word], word, rest)
    if applies:
        HANDLERS[word](d, m, sheet, detail)


def _full(entries: list, most: int, what: str) -> None:
    if len(entries) >= most:
        raise TextError(rule="D22", code="too_many", limit=most, what=what)


def _point(d, m, _sheet, _detail) -> None:
    if m[1] in d.points:
        raise TextError(rule="D06", code="exists", what="point", name=m[1])
    d.points[m[1]] = point(compute(m[2], d.values))


def _cross(d, m, sheet, _detail) -> None:
    _full(d.lines, MAX_LINES, "lines")
    d.lines.append({
        "kind": m[1], "z": number(compute(m[2], d.values), "the position"),
        "dia": number(compute(m[3], d.values), "dia"), "sheet": sheet})


def _note(d, m, sheet, detail) -> None:
    if m[2]:
        _at_shape(d, d.notes, _arrow(d, m[2], "note", detail) | {
            "text": fill(m[1], d.values), "sheet": sheet})
        return
    if detail:
        raise TextError(code="detail_note", detail=detail)
    _full([n for n in d.notes if n["at"] is None], MAX_NOTES, "notes")
    d.notes.append({"name": None, "text": fill(m[1], d.values), "at": None,
                    "sheet": sheet, "detail": None})


def _finish(d, m, sheet, detail) -> None:
    ra = number(compute(m[2], d.values), "ra")
    if ra <= 0:
        raise TextError(rule="D23", code="ra")
    _at_shape(d, d.finishes, _arrow(d, m[1], "ra", detail) | {
        "ra": ra, "text": fill(m[3], d.values) if m[3] else "",
        "sheet": sheet})


def _at_shape(d, entries: list, entry: dict) -> None:
    _full(d.at_shape, MAX_AT_SHAPE, "symbols and notes at the shape")
    d.at_shape.append(entry)
    entries.append(entry)


def _arrow(d, name: str, prefix: str, detail) -> dict:
    """What points at the shape: a surface symbol or a note."""
    p, _hole = _locate(d, name)
    d.shape.check_on(name, p)
    out = {"name": f"{prefix}.{name.lower()}", "at": p, "detail": detail}
    if detail:
        _inside(d, detail, [p], name)
        out["name"] = f"{detail.lower()}.{out['name']}"
    return out


def _table(d, m, sheet, _detail) -> None:
    if any(t["name"] == m[1] and (None in (sheet, t["sheet"])
                                  or sheet == t["sheet"]) for t in d.tables):
        raise TextError(rule="D06", code="exists", what="table", name=m[1])
    _full(d.tables, MAX_ROWS, "tables")
    columns = _cells(d, m[3]) if m[3] else []
    if len(columns) > MAX_COLUMNS:
        raise TextError(rule="D22", code="too_many", limit=MAX_COLUMNS,
                        what="columns")
    d.tables.append({"name": m[1], "head": fill(m[2], d.values).split("|"),
                     "columns": columns, "rows": [], "sheet": sheet})


def _cells(d, text: str) -> list:
    """The text taken apart at ``|``, then filled: a ``|`` that comes with a
    value parts nothing."""
    return [fill(x.strip(), d.values) for x in text.split("|")]


def _row(d, m, sheet, _detail) -> None:
    tables = [t for t in d.tables if t["name"] == m[1]]
    if not tables:
        raise TextError(rule="D02", code="table", name=m[1])
    _full([r for t in d.tables for r in t["rows"]], MAX_ROWS, "rows")
    # a table may stand on each sheet, with columns of its own
    here = [t for t in tables if None in (sheet, t["sheet"])
            or t["sheet"] == sheet]
    if not here:
        d.warnings.append(Message("row_unseen", name=m[1], row=sheet,
                                  table=tables[0]["sheet"]))
    tables = here
    text, cells = fill(m[2], d.values), _cells(d, m[2])
    for t in tables:
        if t["columns"] and len(cells) != len(t["columns"]):
            raise TextError(rule="D25", code="cells", cells=len(cells),
                            name=m[1], count=len(t["columns"]),
                            columns=", ".join(t["columns"]))
        t["rows"].append({"text": text, "sheet": sheet, "cells":
                          cells if t["columns"] else [text]})


def _view(d, m, sheet, _detail) -> None:
    if any(e["name"] == m[1] for e in d.details):
        raise TextError(rule="D06", code="exists", what="detail", name=m[1])
    _full(d.details, MAX_DETAILS, "details")
    p, _hole = _locate(d, m[2])
    d.shape.check_on(m[2], p)
    a = _arguments(m[3], d.values, {"dia"}, {"scale"})
    if a["dia"] <= 0 or a.get("scale", 2) <= 1:
        raise TextError(rule="D23", code="detail_size")
    d.details.append({"name": m[1], "at": p, "dia": a["dia"],
                      "scale": a.get("scale"), "sheet": sheet})


def _mark(d, m, sheet, _detail) -> None:
    _full(d.marks, MAX_MARKS, "marks")
    a = _arguments(m[1], d.values, {"dia", "count"}, {"start"})
    n = round(a["count"])
    if not 1 <= n <= MAX_HOLES_MARKED or a["dia"] <= 0:
        raise TextError(rule="D23", code="mark", limit=MAX_HOLES_MARKED)
    d.marks.append({"dia": a["dia"], "count": n,
                    "start": a.get("start", 0.0), "sheet": sheet})


def _flow(d, m, _sheet, _detail) -> None:
    (p, _), (q, _) = _locate(d, m[1]), _locate(d, m[2])
    if abs(p[1] - q[1]) < SMALLEST:
        raise TextError(rule="D07", code="flow")
    d.flow = 1 if q[1] > p[1] else -1


def _extra(d, m, sheet, _detail) -> None:
    if m[1] == "auto":
        d.shape.need("extra auto")
    for s in (sheet,) if sheet else SHEETS:
        d.extra[s] = m[1] == "auto"


HANDLERS = {"point": _point, "cross": _cross, "note": _note, "table": _table,
            "row": _row, "view": _view, "mark": _mark, "finish": _finish,
            "flow": _flow, "extra": _extra}


def _arguments(text: str, values, needed: set, possible: set) -> dict:
    out = {}
    for part in split(text, ","):
        name, _, expression = part.partition(":")
        name = name.strip()
        if name in out or name not in needed | possible:
            raise TextError(code="argument", text=part.strip())
        out[name] = number(compute(expression, values), name)
    if not needed <= set(out):
        raise TextError(code="arguments", needed=", ".join(
            f"{n}:" for n in sorted(needed)))
    return out


def _inside(d, detail: str, points, name: str,
            dimension: bool = False) -> None:
    """The points stand in the circle of the detail."""
    z = next((e for e in d.details if e["name"] == detail), None)
    if z is None:
        raise TextError(rule="D02", code="detail", name=detail)
    if any(math.dist(p, z["at"]) > z["dia"] / 2 + SMALLEST for p in points):
        raise TextError(rule="D19", code="detail_outside", name=name,
                        detail=detail, dimension=dimension)


def _locate(d, name: str) -> tuple:
    """``((r, z), number of its hole or None)`` of a point or a frame."""
    if name in d.points:
        return d.points[name], None
    return d.shape.locate(name)


def _direction(d, name: str) -> float:
    if name in UP and name not in d.shape.frames:
        return UP[name]
    return d.shape.direction(name)


# ------------------------------------------------------------ dimensions


def _dim(d, rest: str, applies: bool, sheet, detail) -> None:
    rest = outside_strings(lambda t: re.sub(
        rf"\b({NAME})#", lambda m: _all_frames(d, m[1], applies), t), rest)
    ref = rest.endswith(" ref")
    if ref:
        rest = rest[:-4]
    if m := re.fullmatch(SHORT, rest):
        if m[3] is not None and (m[1] == "hole" or "," in m[2]):
            raise TextError(code="syntax_text", text=f"dim {rest}")
        if applies:
            text = fill(m[3], d.values) if m[3] else ""
            for name in (n.strip() for n in m[2].split(",")):
                _enter(d, [{**x, "text": text} for x in _short(
                    d, m[1], name)], sheet, ref, detail)
        return
    for sort, pattern in MEASURES.items():
        if m := re.fullmatch(rf"({NAME}): {pattern}{BEHIND}", rest):
            break
    else:
        raise TextError(code="syntax", text=f"dim {rest}")
    name, *names, side, text = m.groups()
    if side and (sort not in ("diameter", "distance")
                 or sort == "diameter" and side not in ("left", "right")):
        raise TextError(code="syntax_side", name=name, side=side)
    if applies:
        text = fill(text, d.values) if text else ""
        found = MEASURE[sort](d, name, side, *names)
        _enter(d, [{"name": name, "text": text, "side": side, **m}
                   for m in found], sheet, ref, detail)


def _all_frames(d, stem: str, applies: bool) -> str:
    """``tap_#``: every frame ``tap_1``, ``tap_2``, … of the shape."""
    numbers = sorted(int(n[len(stem):]) for n in d.shape.frames
                     if n.startswith(stem) and re.fullmatch(
                         r"[0-9]+", n[len(stem):]))
    if not numbers and applies:
        if not d.shape.has_frames:
            raise missing("frames", f'"{stem}#"')
        raise TextError(rule="D02", code="frame_numbered", name=f"{stem}1")
    return ", ".join(f"{stem}{n}" for n in numbers or [1])


def _enter(d, found: list, sheet, ref: bool, detail) -> None:
    for m in found:
        work(10 + len(d.dimensions) / 2)
        _full(d.dimensions, MAX_DIMENSIONS, "dimensions")
        # one name may stand on both sheets, once on each
        if any(m["name"].lower() == x["name"].lower()
               and (None in (sheet, x["sheet"]) or sheet == x["sheet"])
               for x in d.dimensions):
            raise TextError(rule="D06", code="exists", what="dimension",
                            name=m["name"])
        if detail:
            if m["kind"] not in ("length", "angle"):
                raise TextError(rule="D19", code="detail_kind",
                                name=m["name"])
            _inside(d, detail, m["points"][:1] if m["kind"] == "angle"
                    else m["points"], m["name"], True)
        d.dimensions.append({"text": "", "side": None, **m, "sheet": sheet,
                             "ref": ref or m.get("ref", False),
                             "detail": detail})


def _diameter(d, name, _side, at) -> list:
    i = d.shape.hole_of(at) if at not in d.points else None
    if i is not None:
        out = _equal_holes(d.shape, d.shape.group(i), i)
    else:
        p, _hole = _locate(d, at)
        _check_point(d, at, p, "r")
        out = {"kind": "diameter", "points": [p], "value": 2 * p[0]}
    return [_checked(d, name, out)]


def _equal_holes(s: Shape, g: Group, i: int) -> dict:
    """The diameter of holes and how many are bored alike, one on the axis of
    the part among them."""
    return {"kind": "hole", "hole": i, "value": g.diameter,
            "count": s.alike(g) + bool(s.centre_bore(g))}


def _vertex(d, name, _side, at, first, second) -> list:
    o, u, v = (_locate(d, n)[0] for n in (at, first, second))
    w = abs(math.degrees(math.atan2(u[0] - o[0], u[1] - o[1])
                         - math.atan2(v[0] - o[0], v[1] - o[1])))
    out = {"kind": "angle", "points": [o, u, v], "value": min(w, 360 - w)}
    leg = min(math.dist(o, u), math.dist(o, v))
    if leg <= SMALLEST or not SMALLEST < out["value"] < 180 - SMALLEST:
        raise _nothing(name)
    _check_point(d, at, o)
    # rounded points: on a short leg 0.001 mm turn the angle by more
    return [_checked(d, name, out,
                     max(0.01, math.degrees(0.002 / max(leg, 0.002))))]


def _distance(d, name, side, first, last) -> list:
    (p, hp), (q, hq) = _locate(d, first), _locate(d, last)
    across = side in ("left", "right")
    if not side:
        # a hole along the axis has no height, only a distance
        across = any(i is not None and d.shape.holes[i].axial
                     for i in (hp, hq))
    if across:
        ends, value = sorted([(p, hp), (q, hq)],
                             key=lambda x: x[0]), abs(p[0] - q[0])
    else:
        ends, value = sorted([(p, hp), (q, hq)],
                             key=lambda x: x[0][1]), abs(p[1] - q[1])
    if value <= SMALLEST:
        raise _nothing(name)
    for n, x in ((first, p), (last, q)):
        _check_point(d, n, x, "r" if across else "z")
    return [_checked(d, name, {
        "kind": "across" if across else "length",
        "points": [x[0] for x in ends], "holes": [x[1] for x in ends],
        "value": value})]


def _chamfer(d, name, _side, at) -> list:
    p, _hole = _locate(d, at)
    d.shape.need(f'the chamfer at "{at}"')
    for c in d.shape.chamfers():
        if distance(p, c[0], c[1], 0.0) < EQUAL:
            return [_checked(d, name, partdim_auto.chamfer(d.shape, c))]
    raise TextError(rule="D15", code="chamfer", name=at)


def _between(d, name, _side, first, last) -> list:
    """The angle between two directions, the smaller one, or the one the
    value of the same name says."""
    a, b = _direction(d, first), _direction(d, last)
    w = (b - a) % 360
    small = min(w, 360 - w)
    if small <= SMALLEST * 10:
        raise TextError(rule="D07", code="nothing_around", name=name,
                        who="both")
    direct = w <= 180
    if (own := _spelled(name, d.values)) is not None:
        want = abs(_wanted(d, name, own, small))
        if abs(want - w) > 0.01 and abs(want - 360 + w) > 0.01:
            raise _differs(name, small, d.values[own])
        direct = abs(want - w) <= 0.01
    return [{"kind": "around", "from": a if direct else b,
             "value": w if direct else 360 - w}]


def _chain(d, name, _side, names, start) -> list:
    """Once around from each direction to the next, counterclockwise from the
    first; equal ones count once. The last angle would close the circle: it
    stands in parentheses, and between only two it is left out. ``start``
    holds the first one where it does not lie there itself."""
    names = [n.strip() for n in names.split(",")]
    first, way = _direction(d, names[0]), [0.0]
    for x in sorted((_direction(d, n) - first) % 360 for n in names):
        if way[-1] + 0.01 < x < 360 - 0.01:
            way.append(x)
    head = {"kind": "around", "chain": name}
    if len(way) == 2:
        a, w = (0.0, way[1]) if way[1] <= 180 else (way[1], 360 - way[1])
        out = [{**head, "from": (first + a) % 360, "value": w}]
    elif len(way) > 2:
        out = [{**head, "name": f"{name}.{i}", "from": (first + a) % 360,
                "value": b - a, "ref": i == len(way)}
               for i, (a, b) in enumerate(zip(way, way[1:] + [360.0]), 1)]
    else:
        out = []
    if start:
        zero = _direction(d, start)
        w = (first - zero) % 360
        # not where one of the directions lies there: then the chain itself
        # leads away from it
        if 0.01 < w < 359.99 and not any(abs(x + w - 360) < 0.01
                                         for x in way):
            out.append({"kind": "around", "name": f"{name}.from",
                        "from": zero if w <= 180 else first,
                        "value": min(w, 360 - w)})
    if not out:
        raise TextError(rule="D07", code="nothing_around", name=name,
                        who="all")
    return out


MEASURE = {"diameter": _diameter, "vertex": _vertex, "between": _between,
           "chain": _chain, "chamfer": _chamfer, "distance": _distance}


def _check_point(d, name: str, p, axis: str = "") -> None:
    if name in d.points:                # a frame has found its place already
        d.shape.check_on(name, p, axis)


def _nothing(name) -> TextError:
    return TextError(rule="D07", code="nothing", name=name)


def _differs(name, measured, want) -> TextError:
    return TextError(rule="D01", code="differs", name=name,
                     measured=measured, value=want)


def _spelled(name: str, names) -> str | None:
    """How ``names`` spells ``name``, ignoring case; where both spellings
    exist, the exact one counts."""
    if name in names:
        return name
    same = [n for n in names if n.lower() == name.lower()]
    if len(same) > 1:
        raise TextError(rule="D01", code="spelling", name=name, names=same)
    return same[0] if same else None


def _wanted(d, name, own, measured) -> float:
    """The value ``own``, which the dimension ``name`` has to measure."""
    x = d.values[own]
    if isinstance(x, bool) or not isinstance(x, (int, float)) \
            or not abs(x) <= MAX_NUMBER:            # nor is nan
        raise TextError(rule="D01", code="differs_number", name=name,
                        measured=measured, value=str(x)[:40])
    return x


def _checked(d, name: str, out: dict, play: float = 0.01) -> dict:
    if not out["value"] > SMALLEST:
        raise _nothing(name)
    if (own := _spelled(name, d.values)) is not None:
        want = _wanted(d, name, own, out["value"])
        if abs(want - out["value"]) > play:
            raise _differs(name, out["value"], want)
    return out


# ------------------------------------------------- looked up on the shape


def _short(d, sort, name: str) -> list:
    """``dim l``, ``dim dia d``, ``dim hole tap_1``."""
    s = d.shape
    if sort == "hole":
        if name not in s.frames:
            if not s.has_frames:
                raise missing("frames", f'"dim hole {name}"')
            raise TextError(rule="D02", code="frame", name=name)
        s.need(f'"dim hole {name}"')
        if (i := s.hole_of(name)) is None:
            raise TextError(rule="D02", code="hole", name=name)
        return partdim_auto.hole_measures(s, s.group(i), name, i)
    if name not in d.values:
        compute(name, d.values)         # says why, if it could not be read
        raise TextError(rule="D02", code="value", name=name)
    value = number(d.values[name], name, "D01")
    s.need(f'"dim {sort + " " if sort else ""}{name}"')
    found = lookup(s, value, bool(sort))
    if not found:
        raise TextError(rule="D15", code="size", name=name, value=value,
                        diameter=bool(sort))
    return [{"name": name if i == 1 else f"{name}.{i}", **m}
            for i, m in enumerate(found, 1)]


def lookup(shape: Shape, value: float, diameter: bool = False) -> list:
    """Where the shape has this size: the dimensions ``dim NAME`` or
    ``dim dia NAME`` enters for a value of the part, without a name."""
    return (_diameters if diameter else _lengths)(shape, value)


def _diameters(s: Shape, dia: float) -> list:
    """Holes, each sort of them for itself, and a turned surface; else their
    pitch circle or the end of a cone."""
    turned = [c for c in s.cylinders if abs(2 * c[0] - dia) < EQUAL]
    out, sorts = [], []
    for g in s.groups:
        if abs(g.diameter - dia) < EQUAL and not any(map(g.like, sorts)):
            sorts.append(g)
            out.append({**_equal_holes(s, g, g.holes[0]), "value": dia})
            counted = s.centre_bore(g)
            turned = [c for c in turned if not (c[3] and any(
                abs(c[1] - z0) < EQUAL and abs(c[2] - z1) < EQUAL
                for z0, _r0, z1, _r1 in counted))]
    if turned:
        out.append({"kind": "diameter", "value": 2 * turned[0][0],
                    "points": [partdim_auto.near_face(s, turned)]})
    if out:
        return out
    for g in s.groups:
        if g.axial and abs(2 * g.place - dia) < EQUAL:
            return [{"kind": "pitch_circle", "hole": g.holes[0],
                     "value": 2 * g.place}]
    for p, _q, _b in s.edges:
        if abs(2 * p[0] - dia) < EQUAL:
            return [{"kind": "diameter", "points": [p], "value": 2 * p[0]}]
    return []


def _lengths(s: Shape, value: float) -> list:
    """The distances of this value between two plane faces, or the crown of
    a dome; several that do not overlap (the depth on either side) all stand
    there."""
    levels = [z for z, *_ in s.planes] + s.crowns
    work(len(levels) ** 2 / 20)
    pairs = {}
    for a in levels:
        for b in levels:
            if abs(b - a - value) < EQUAL:
                pairs.setdefault((round(a, 3), round(b, 3)), (a, b))
    out = []
    for a, b in pairs.values():
        if not any(a < x["points"][1][1] - SMALLEST
                   and x["points"][0][1] < b - SMALLEST for x in out):
            out.append(partdim_auto.length(s, a, b))
    return out


# ------------------------------------------------------------- tolerances


def _tolerances(d: Drawing, given: dict) -> None:
    """Each tolerance to the dimension of its name, or to one that measures
    the same faces; what no dimension shows is a warning."""
    known = []
    for name, t in given.items():
        t = _tolerance(d, name, t)
        for x in known:
            if t["faces"] and t["faces"] == x["faces"] \
                    and t["given"] != x["given"]:
                raise PartError(rule="D18", code="tolerance_two", name=name,
                                other=x["name"])
        known.append(t)
    shown = set()                       # by the named ones: see D16
    for m in [*d.dimensions, *(m for a in d.added.values() for m in a)]:
        t = _of_name(d, known, m["name"])
        if t and t["kind"] == "hole" and m.get("count", 1) > 1:
            raise PartError(rule="D20", code="tolerance_holes",
                            name=m["name"], count=m["count"])
        if t and t["value"] is not None and (
                m["kind"] not in (t["kind"], "across")
                or abs(m["value"] - t["value"]) > 0.01):
            raise PartError(rule="D20", code="tolerance_other",
                            name=m["name"])
        t = t or next((t for t in known if _same_faces(d.shape, m, t)), None)
        if t:
            if not m["name"].startswith("auto."):
                shown.add(t["name"])
            m["tolerance"] = t["given"]
            if t["nominal"] is not None:
                m["nominal"] = t["nominal"]
    for t in known:
        if t["name"] not in shown:
            d.warnings.append(Message("unshown", name=t["name"]))


def _of_name(d: Drawing, known: list, name: str) -> dict | None:
    """The tolerance named like a dimension, ignoring case. Beside a value
    ``d`` there may be a ``D``: its dimension does not carry that of ``d``."""
    same = [t for t in known if t["name"].lower() == name.lower()]
    return next((t for t in same if t["name"] == name), None) or next(
        (t for t in same
         if not (name in d.values and t["name"] in d.values)), None)


def _tolerance(d: Drawing, name: str, t) -> dict:
    """The tolerance with what it holds for: its faces and their size."""
    refused = PartError(rule="D24", code="tolerance_form", name=name)
    if not isinstance(t, dict):
        raise refused
    given = {k: t[k] for k in t if k in ("fit", "plus", "minus")}
    if set(given) == {"fit"}:
        if not isinstance(t["fit"], str) or not re.fullmatch(
                r"([A-Z]{1,2}|[a-z]{1,2})([1-9]|1[0-8])", t["fit"]):
            raise refused
    elif set(given) != {"plus", "minus"} or not all(
            isinstance(x, (int, float)) and not isinstance(x, bool)
            and abs(x) <= MAX_NUMBER for x in given.values()) \
            or t["plus"] <= -t["minus"]:
        raise refused
    out = {"name": name, "given": given, "nominal": None, "kind": None,
           "value": None, "faces": []}
    rest = set(t) - set(given)
    if not rest:
        return out
    if rest == {"hole"}:                # beside the axis: found by its name
        out["kind"] = "hole"
        out["value"] = _own(name, lambda: number(t["hole"], "hole"))
        _as_the_value(d, out)
        return out
    if rest - {"nominal"} not in ({"size"}, {"distance"}) \
            or "nominal" in rest and "fit" in given:
        raise PartError(rule="D24", code="tolerance_place", name=name)
    if "fit" in given and "distance" in rest:
        raise PartError(rule="D24", code="tolerance_fit", name=name)
    if not d.shape.known:
        raise PartError(rule="D21", code="tolerance_shape", name=name)
    _place(d, out, t)
    if "nominal" in t:
        out["nominal"] = n = _own(name, lambda: number(t["nominal"],
                                                       "nominal"))
        if not -t["minus"] - 0.005 <= out["value"] - n <= t["plus"] + 0.005:
            raise PartError(rule="D20", code="tolerance_outside", name=name,
                            measured=out["value"], nominal=n)
    return out


def _own(name: str, f):
    """What ``f`` gives; its refusal names the tolerance."""
    try:
        return f()
    except TextError as e:
        raise PartError(rule=e.rule, code="tolerance", name=name,
                        cause=e) from None


def _place(d: Drawing, out: dict, t: dict) -> None:
    name, size = out["name"], "size" in t
    places = [t["size"]] if size else t["distance"]
    if not size and not (isinstance(places, (list, tuple))
                         and len(places) == 2):
        raise PartError(rule="D24", code="tolerance_ends", name=name)
    found = [_own(name, lambda p=p: _locate(d, p) if isinstance(p, str)
                  else (point(p), None)) for p in places]
    points, holes = [p for p, _i in found], [i for _p, i in found]
    if size and holes[0] is not None:
        raise PartError(rule="D24", code="tolerance_hole", name=name)
    out["kind"] = "diameter" if size else "length"
    out["value"] = (2 * points[0][0] if size
                    else abs(points[0][1] - points[1][1]))
    if out["value"] <= SMALLEST:
        raise PartError(rule="D07", code="tolerance_nothing", name=name)
    _as_the_value(d, out)
    # the axis of a hole is no face: such a tolerance is found by its name
    if not any(i is not None for i in holes):
        out["faces"] = [_own(name, lambda p=p: d.shape.face(p, size))
                        for p in points]
        out["faces"].sort()
    if "fit" in t and size and out["faces"]:
        inside = out["faces"][0][-1]
        if t["fit"][0].isupper() != inside:
            d.warnings.append(Message("wrong_fit", name=name, fit=t["fit"],
                                      bore=inside))


def _as_the_value(d: Drawing, out: dict) -> None:
    name = out["name"]
    own = _own(name, lambda: _spelled(name, d.values))
    want = d.values.get(own)
    if isinstance(want, (int, float)) and abs(want - out["value"]) > 0.01:
        raise PartError(rule="D01", code="tolerance_value", name=name,
                        measured=out["value"], value=want)


def _same_faces(s: Shape, m: dict, t: dict) -> bool:
    if m["text"] or m["kind"] != t["kind"] or not t["faces"] \
            or abs(m["value"] - t["value"]) >= SMALLEST:
        return False
    try:
        return sorted(s.face(p, m["kind"] == "diameter")
                      for p in m["points"]) == t["faces"]
    except TextError:
        return False


# ----------------------------------------------------------- printed text


def decimals(value: float, tolerance: dict | None = None) -> int:
    """One, two only where a size is fixed so exactly (1.25); a computed one
    stays rounded. Below 1 mm two digits that count (0.16, 0.025), and beside
    a ``tolerance`` as many as that needs, for a fit three."""
    def fewest(most):
        return next(n for n in range(1, most + 1) if n == most or abs(
            round(value, n) - round(value, most)) < 1e-9)
    n = 1
    if abs(value - round(value, 2)) < 1e-6:
        n = fewest(2)
    if 0 < abs(value) < 1:
        n = max(n, fewest(min(6, 1 - math.floor(math.log10(abs(value))))))
    if tolerance:
        n = max(n, fewest(3 if "fit" in tolerance else max(
            next((k for k in range(1, 6) if abs(x - round(x, k)) < 1e-9), 6)
            for x in tolerance.values())))
    return n


def _hole_text(m: dict, out: str) -> str:
    """``4x ⌀6.0x10.0 / ⌀11.0x6.0``: diameter and depth, then each sink with
    its depth or angle. With a thread its designation stands first; its own
    length is not known, the depth is that of the drill."""
    def size(x):
        return f"{x:.{decimals(x)}f}"
    if m.get("thread"):
        count = f"{m['count']}x " if m["count"] > 1 else ""
        out = count + m["thread"] + (
            f" / ⌀{_number(m)}" if "depth" in m else "")
    if "depth" in m:
        out += "x" + size(m["depth"])
    for x in m.get("sinks", ()):
        out += f" / ⌀{size(x['diameter'])}x" + (
            size(x["depth"]) if "depth" in x
            else f"{x['angle']:.{int(abs(x['angle'] - round(x['angle'])) > 0.05)}f}°")
    return out


def _number(m: dict) -> str:
    value = m.get("nominal", m["value"])
    return f"{value:.{decimals(value, m.get('tolerance'))}f}"


def _rounded(d: Drawing, m: dict) -> bool:
    """Does the sheet print another number than the part has? More than the
    0.01 that a dimension may miss its value by (D01)."""
    own = d.values.get(_spelled(m["name"], d.values))
    return (m["kind"] not in ("angle", "around") and own is not None
            and (not m["text"] or "<>" in m["text"])
            and abs(float(_number(m)) - m.get("nominal", own)) > 0.01 + 1e-9)


def _printed(m: dict) -> str:
    """What the sheet says, without the tolerance."""
    shown = _number(m) + ("°" if m["kind"] in ("angle", "around") else "")
    if m["text"]:
        out = m["text"].replace("%%c", "⌀").replace("%%d", "°").replace(
            "<>", shown)
    else:
        out = f"{m['count']}x " if m.get("count", 1) > 1 else ""
        if m["kind"] in ("diameter", "hole", "pitch_circle"):
            out += "⌀"
        elif m["kind"] == "radius":
            out += "R"
        out += shown
        if m["kind"] == "hole":
            out = _hole_text(m, out)
        if m["kind"] == "chamfer":
            at = m["angle"]
            out += f"x{at:.{0 if abs(at - 45) < 0.05 else 1}f}°"
    return f"({out})" if m["ref"] else out


# ----------------------------------------------------------------- a file


@limited
def read(text: str, values: dict | None = None, points: dict | None = None,
         tolerances: dict | None = None, *, frames: dict | None = None,
         profile: list | None = None, holes: list | None = None,
         threads: list | None = None, unread: int = 0) -> Drawing:
    """A PartDim text with the numbers of the part.

    ``values``      name -> number, text, true/false, ``None``, row or rows
    ``points``      name -> ``[r, z]`` that the part already names
    ``tolerances``  name -> ``{"fit": "H7"}`` or ``{"plus": 0, "minus": 0.1}``,
                    perhaps with the place it holds for
    ``frames``, ``profile``, ``holes``, ``threads``: the shape, only read by
    version 0.2. ``unread`` is how many faces of the part they do not show.
    SPEC.md, section 2 defines them all.
    """
    lines = list(statements(text))
    first = lines[0][1] if lines else ""
    version = first.removeprefix("partdim ")
    if not first.startswith("partdim ") or version not in VERSIONS:
        raise TextError(line=lines[0][0] if lines else 1, code="header")
    for what, x in (("values", values), ("points", points),
                    ("tolerances", tolerances)):
        if x is not None and not isinstance(x, dict):
            raise wrong(f'"{what}" is an object of names')
    d = Drawing(values=_values(values))
    if version == "0.2":
        d.shape = Shape(frames, profile, holes, threads, unread)
    d.points = {n: numbers(p, f'the point "{n}"', 2)
                for n, p in (points or {}).items()}

    def do(nr, word, rest):
        try:
            if version == "0.1":
                _first(d, word, rest)
            else:
                _statement(d, word, rest)
        except PartError as e:
            raise e.at(nr)
    if version == "0.1":
        for nr, line in lines[1:]:
            do(nr, *line.partition(" ")[::2])
        # it knows tolerances by their names only
        tolerances = {n: {k: x for k, x in t.items() if k not in (
            "size", "distance", "nominal")} if isinstance(t, dict) else t
            for n, t in (tolerances or {}).items()}
    else:
        run(tree(lines[1:]), d.values, do)
        if not d.shape.known and (d.dimensions or d.details
                                  or d.at_shape):
            d.warnings.append(Message("unchecked"))
        if d.shape.known and unread:
            d.warnings.append(Message("partial", count=unread))
        d.warnings += [Message("unsure", name=n) for n in d.shape.unsure]
    if d.shape.known:
        d.added = {s: partdim_auto.added(d, s) for s in SHEETS}
        d.open = {s: partdim_auto.still_open(d, s) for s in SHEETS}
    _tolerances(d, tolerances or {})
    unread = getattr(d.values, "unread", {})
    for m in d.dimensions:
        if _spelled(m["name"], d.values) is None and (
                own := _spelled(m["name"], unread)):
            d.warnings.append(Message("unchecked_value", name=m["name"],
                                      reason=unread[own]))
    for m in [*d.dimensions, *(m for a in d.added.values() for m in a)]:
        m.setdefault("tolerance", None)
        m["printed"] = _printed(m)
    d.warnings += [
        Message("rounded", name=m["name"], printed=_number(m),
                value=m.get("nominal", d.values[_spelled(m["name"],
                                                         d.values)]))
        for m in d.dimensions if _rounded(d, m)]
    d.work = spent()
    return d


def _first(d: Drawing, word: str, rest: str) -> None:
    """One statement of version 0.1."""
    if word not in FIRST:
        raise TextError(rule="D04", code="statement", word=word,
                        version=" 0.1", known=", ".join(FIRST))
    rest, applies = condition(rest, d.values)
    parse(FIRST[word], word, rest)
    if not applies:
        return
    if word == "dim":
        _dim(d, rest, True, None, None)
    else:
        HANDLERS[word](d, parse(PATTERNS[word], word, rest), None, None)


def _values(given) -> Values:
    out = Values()
    out.unread = dict(getattr(given, "unread", {}))
    for n, x in (given or {}).items():
        # a host's own table keeps its columns, also with no row
        columns = getattr(x, "columns", None)
        if isinstance(x, list) and not isinstance(x, Table) and (
                x or columns) and all(isinstance(row, dict) for row in x):
            x = Table(x, columns)
            if any(set(row) != set(x.columns) for row in x):
                raise wrong(f'the rows of "{n}" have different columns')
        out[n] = x
    return out
