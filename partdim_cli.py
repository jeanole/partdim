"""``partdim FILE.dim [--part FILE] [--set NAME=VALUE …] [--json]``: list what a
drawing shows. The part stands beside it, ``FILE.part`` (Partdown; its shape comes
from PartUp, if that is installed) or ``FILE.json`` (numbers and shape). Exit
code 0, or 1 with the reason on stderr.
"""
import argparse
import json
import os
import pathlib
import re
import sys

import partdim
import partdim_partdown
import partdim_partup
import partdim_views
from partdim_expr import MAX_NUMBER, PartError, Values, statements

KEYS = ("values", "points", "frames", "profile", "holes", "threads",
        "tolerances", "unread", "extras", "box")
RESULT = ("dimensions", "lines", "notes", "finishes", "details", "marks",
          "tables", "flow", "extra", "added", "open", "warnings")
VIEWS = ("sheet", "front", "views", "dimensions", "axes", "lines", "notes",
         "letterings", "finishes", "balloons", "welds", "tables", "flow",
         "extra", "warnings")
MAX_GROUPS = 10         # assemblies inside one another
OPEN = {"z": "z = {:.10g}", "hole": "hole diameter {:.10g}",
        "position": "position of a hole {:.10g}", "around": "angle {:.10g}°",
        "hole_depth": "depth of a hole {:.10g}",
        "sink": "sink of a hole {:.10g}"}


def _number(text: str):
    try:
        return float(text)
    except ValueError:
        return text


def _text(path: pathlib.Path) -> str:
    try:
        return path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as e:
        raise PartError(f"{path.name}: this is no UTF-8 text ({e.reason} at "
                        f"byte {e.start})", "D24") from None


def part_of(sheet: pathlib.Path) -> pathlib.Path:
    """The part a drawing belongs to: the file of the same name beside it."""
    beside = [sheet.with_suffix(s) for s in (".part", ".json")]
    for p in beside:
        if p.exists():
            return p
    raise PartError(f"beside {sheet.name} there is neither {beside[0].name} "
                    f"nor {beside[1].name}; name the part with --part", "D24")


def read_part(path: pathlib.Path, overrides: dict | None = None) -> tuple:
    """``(data, warnings)`` of a Partdown or JSON file: ``data`` holds the
    arguments of :func:`partdim.read`."""
    text, overrides = _text(path), overrides or {}
    if path.suffix != ".json":
        values, tolerances, warnings = partdim_partdown.values(text, overrides)
        return {"values": values, "tolerances": tolerances}, warnings

    def wrong(what):
        return PartError(f"{path.name}: {what}", "D24")
    try:
        data = json.loads(text)
    except ValueError as e:
        raise wrong(e) from None
    except RecursionError:
        raise wrong("nested too deep") from None
    if not isinstance(data, dict) or set(data) - set(KEYS):
        raise wrong("expected is an object with " + ", ".join(KEYS))
    for key in ("values", "points", "frames", "tolerances"):
        if not isinstance(data.get(key, {}), dict):
            raise wrong(f'"{key}" is an object of names')
    for key in ("profile", "holes", "threads"):
        if not isinstance(data.get(key, []), list):
            raise wrong(f'"{key}" is a list')
    if data.get("unread") is None:
        data.pop("unread", None)
    values = data.get("values", {})
    if unknown := sorted(set(overrides) - set(values)):
        raise PartError("unknown inputs: " + ", ".join(unknown), "D24")
    for name, x in values.items():
        if fault := _fault(x):
            raise wrong(f'"{name}" {fault}')
    data["values"] = Values({**values, **overrides})
    return data, []


def _fault(x, depth: int = 0) -> str | None:
    """What is wrong with a value: it is a number, a text, true, false or
    none, a list or a row of those, or a table, a list of rows. The values of
    an assembly within an assembly are objects in an object."""
    if isinstance(x, dict) and depth < MAX_GROUPS:
        for y in x.values():
            if isinstance(y, dict) and (fault := _fault(y, depth + 1)):
                return fault
        x = {n: y for n, y in x.items() if not isinstance(y, dict)}
    inner = x if isinstance(x, list) else [x]
    inner = [y for i in inner for y in (
        i.values() if isinstance(i, dict) else [i])]
    if any(isinstance(y, (list, dict)) for y in inner):
        return "is nested too deep"
    if any(isinstance(y, (int, float)) and not abs(y) <= MAX_NUMBER
           for y in inner):
        return "is no finite number up to 1e15"
    return None


def read(sheet, part=None, overrides=None, shape=True) -> partdim.Drawing:
    """The drawing in the file ``sheet`` with the numbers of its part, and with
    the shape PartUp builds of a ``.part`` unless ``shape`` is false."""
    sheet = pathlib.Path(sheet)
    text = _text(sheet)
    part = pathlib.Path(part) if part else part_of(sheet)
    data, warnings = read_part(part, overrides)
    reason, unnamed = "", {}
    if shape and part.suffix != ".json" and next(
            (line for _nr, line in statements(text)), "") != "partdim 0.1":
        try:
            # a number given for a "let" is for this side only: PartUp
            # computes it itself
            inputs = {n: x for n, x in (overrides or {}).items()
                      if n not in data["values"].lets}
            data |= partdim_partup.shape(part, inputs)
            # the holes the text names, and those with a thread
            threads = {n: x["thread"] for n, x in data["values"].items()
                       if isinstance(x, dict)}
            wanted = [n for n in partdim_partup.features(part)
                      if re.search(rf"\b{n}(?:_\d+\b|_?#|\b(?!\.))",
                                   re.sub(r'//.*|"[^"]*"', "", text))]
            named, unnamed = partdim_partup.names(
                part, {k: data[k] for k in ("profile", "holes")}, wanted,
                threads, inputs)
            data |= named
            warnings += [f'the holes of "{n}" are not known: {why}'
                         for n, why in unnamed.items() if n in threads]
            # PartUp says for which face a tolerance holds, the text of the
            # part only which feature it names
            where, unknown = partdim_partup.places(
                part, data["tolerances"], inputs)
            data["tolerances"] = {n: t | where.get(n, {})
                                  for n, t in data["tolerances"].items()}
            warnings += [f'the tolerance "{n}" is not checked against its '
                         f"face: {why}" for n, why in unknown.items()]
        except partdim_partup.NoShape as e:
            reason = f"no shape from {part.name}: {e}"
            warnings.append(reason)
    try:
        for key in ("extras", "box"):   # only 0.3 knows them
            data.pop(key, None)
        out = partdim.read(text, **data)
    except PartError as e:
        if e.rule in ("D03", "D04"):    # or a later release knows it
            e.message += f"; this is PartDim {partdim.RELEASE}"
        elif e.rule == "D21" and reason:
            e.message += f"; {reason}"
        elif e.rule in ("D02", "D21") and unnamed:
            e.message += "".join(f'; the holes of "{n}" are not known: {why}'
                                 for n, why in unnamed.items())
        if e.rule == "D24" and not e.line:
            e.message = f"{part.name}: {e.message}"
        raise
    out.warnings[:0] = warnings
    return out


def tolerance(t: dict | None) -> str:
    """``H7``, ``±0.2`` or ``+0/-0.1``."""
    if not t:
        return ""
    if "fit" in t:
        return t["fit"]
    if t["plus"] == t["minus"]:
        return f"±{t['plus']:g}"
    return f"{t['plus']:+g}/{0 - t['minus']:+g}"


def is_views(text: str) -> bool:
    """Is it a text of version 0.3?"""
    return next((line for _nr, line in statements(text)), "") == "partdim 0.3"


def read_views(sheet, part=None, overrides=None, shape=True,
               on="workshop") -> partdim_views.Sheet:
    """The 0.3 text in the file ``sheet`` with the numbers of its part, for
    the sheet ``on``."""
    sheet = pathlib.Path(sheet)
    text = _text(sheet)
    part = pathlib.Path(part) if part else part_of(sheet)
    data, warnings = read_part(part, overrides)
    # only "hole" and "overall" ask for the shape of the part
    asks = re.search(r":\s*(?:hole|overall)\b", re.sub(r'//.*|"[^"]*"', "", text))
    if shape and part.suffix != ".json" and asks:
        inputs = {n: v for n, v in (overrides or {}).items()
                  if n not in data["values"].lets}
        try:
            data |= partdim_partup.form(part, inputs)
            if "profile" in data:
                wanted = [n for n in partdim_partup.features(part)
                          if re.search(rf"\b{n}(?:_\d+)?\b", text)]
                named, unknown = partdim_partup.names(
                    part, {k: data[k] for k in ("profile", "holes")}, wanted,
                    {n: v["thread"] for n, v in data["values"].items()
                     if isinstance(v, dict)}, inputs)
                data |= named
                warnings += [f'the holes of "{n}" are not known: {why}'
                             for n, why in unknown.items()]
        except partdim_partup.NoShape as e:
            warnings.append(f"no shape from {part.name}: {e}")
    try:
        out = views_of(text, data, on)
    except PartError as e:
        if e.rule in ("D03", "D04"):    # or a later release knows it
            e.message += f"; this is PartDim {partdim.RELEASE}"
        raise
    out.warnings[:0] = warnings
    return out


def views_of(text: str, data: dict, on: str) -> partdim_views.Sheet:
    """A 0.3 text with the data of :func:`read_part`."""
    return partdim_views.read(
        text, data.get("values", {}), data.get("frames"), on,
        data.get("tolerances"), {k: data[k] for k in (
            "profile", "holes", "threads", "unread", "cylinders", "box")
            if k in data}, data.get("points"), data.get("extras"))


def _views(d: partdim_views.Sheet):
    """The lines the command prints for a text of version 0.3."""
    def plain(text):
        for a, b in (("%%c", "⌀"), ("%%d", "°"), ("%%p", "±")):
            text = text.replace(a, b)
        return text

    def at(p):
        return "[" + ", ".join(f"{round(c, 4) + 0.0:.10g}" for c in p) + "]"

    for v in d.views:
        if v["kind"] == "detail":
            what = f"of {v['of']} at {at(v['at'])} ⌀{v['dia']:.10g}"
        else:
            what = "from " + at(v["from"])
            if "about" in v:
                what += f", through {at(v['through'])} and {at(v['to'])}"
            if "fold" in v:
                what += ", with " + ", ".join(
                    f"{h['hole']} turned {h['side']} by "
                    f"{round(h['angle'], 2) + 0.0:.10g}°"
                    for h in v["fold"]["holes"])
        yield f"view: {v['name']}  {v['kind']} {what}"
    for m in d.dimensions:
        printed = " ".join(filter(None, (m["printed"],
                                         tolerance(m["tolerance"]))))
        yield (f"{m['name']:<14}{m['kind']:<13}{round(m['value'], 6):>8.10g}"
               f"  {printed}  in {m['view']}")
    for f in d.finishes:
        yield (f"finish: Ra {f['ra']} {plain(f['text'])}".rstrip()
               + f"  at {at(f['at'])}  in {f['view']}")
    for t in d.letterings:
        yield (f"lettering: {plain(t['text'])}, {t['height']:.10g} high  "
               f"at {at(t['at'])}  in {t['view']}")
    for b in d.balloons:
        yield (f"balloon: {b['name']}"
               + (f"  at {at(b['at'])}" if b["at"] else "")
               + f"  in {b['view']}")
    for w in d.welds:
        yield f"weld: {w['name']}  in {w['view']}"
    for t in d.tables:
        yield f"table: {t['name']}  " + " | ".join(map(plain, t["head"]))
        for r in [t["columns"], *t["rows"]]:
            if r:
                yield "       " + " | ".join(map(plain, r))
    for kind, names in d.extra.items():
        if names:
            yield f"extra: {kind}  " + ", ".join(names)
    for n in d.notes:
        yield f"note: {plain(n['text'])}" + (
            f"  at {at(n['at'])}  in {n['view']}" if n["at"] else "")


def _table(drawing: partdim.Drawing):
    """The lines the command prints."""
    def where(x):
        return "".join(f"  {word} {x[key]}" for word, key in (
            ("in", "detail"), ("on", "sheet")) if x.get(key))

    def plain(text):
        return text.replace("%%c", "⌀").replace("%%d", "°")

    both = drawing.added.get("workshop") or []
    sheets = {json.dumps({**m, "sheet": None}, sort_keys=True)
              for m in drawing.added.get("customer") or []}
    once = [json.dumps({**m, "sheet": None}, sort_keys=True) for m in both]
    if sheets == set(once):             # the same on both sheets
        added = [{**m, "sheet": None} for m in both]
    else:
        added = [m for a in drawing.added.values() for m in a]
    for m in [*drawing.dimensions, *added]:
        printed = " ".join(filter(None, (m["printed"],
                                         tolerance(m["tolerance"]))))
        yield (f"{m['name']:<14}{m['kind'].replace('_', ' '):<13}"
               f"{m['value']:>8.10g}  {printed}{where(m)}")
    for f in drawing.finishes:
        yield (f"finish: Ra {f['ra']:.10g} {plain(f['text'])}".rstrip()
               + f"  at [{f['at'][0]:.10g}, {f['at'][1]:.10g}]" + where(f))
    for z in drawing.details:
        yield (f"detail: {z['name']} ⌀{z['dia']:.10g} at "
               f"[{z['at'][0]:.10g}, {z['at'][1]:.10g}]" + where(z))
    for k in drawing.marks:
        yield f"mark: {k['count']}x on ⌀{k['dia']:.10g}" + where(k)
    for x in drawing.lines:
        yield (f"line: {x['kind']} at z {x['z']:.10g}, ⌀{x['dia']:.10g}"
               + where(x))
    if drawing.flow:
        yield f"flow: towards {'+' if drawing.flow > 0 else '-'}z"
    for t in drawing.tables:
        yield (f"table: {t['name']}  " + " | ".join(map(plain, t["head"]))
               + where(t))
        if not t["columns"]:
            for r in t["rows"]:
                yield f"       {plain(r['text'])}" + where(r)
            continue
        cells = [[*map(plain, x)] for x in (
            t["columns"], *(r["cells"] for r in t["rows"]))]
        wide = [max(map(len, c)) for c in zip(*cells)]
        for x, r in zip(cells, [{}, *t["rows"]]):
            yield "       " + " | ".join(
                c.ljust(w) for c, w in zip(x, wide)).rstrip() + where(r)
    for n in drawing.notes:
        at = f"  at [{n['at'][0]:.10g}, {n['at'][1]:.10g}]" if n["at"] else ""
        yield f"note: {plain(n['text'])}" + at + where(n)
    sizes = {s: ", ".join(OPEN.get(
        x["kind"], x["kind"].replace("_", " ") + " {:.10g}").format(
            round(x["value"], 3)) for x in o)
        for s, o in (drawing.open or {}).items()}
    if len(set(sizes.values())) == 1:
        sizes = {"": sizes["workshop"]}
    for s, o in sizes.items():
        if o:
            yield f"open{' on ' + s if s else ''}: {o}"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="partdim", description=__doc__)
    ap.add_argument("--version", action="version",
                    version=f"partdim {partdim.RELEASE}")
    ap.add_argument("file", metavar="FILE.dim")
    ap.add_argument("--part", metavar="FILE",
                    help="the part, .part or .json; default: the file of the "
                         "same name beside FILE.dim")
    ap.add_argument("--set", action="append", default=[], metavar="NAME=VALUE",
                    help="another value for an input; may be repeated")
    ap.add_argument("--no-shape", action="store_true",
                    help="only the numbers of a .part, without PartUp")
    ap.add_argument("--json", action="store_true",
                    help="everything as data (SPEC.md, section 6)")
    ap.add_argument("--sheet", choices=partdim.SHEETS, default="workshop",
                    help="which sheet of a 0.3 text; one of 0.2 lists both")
    a = ap.parse_args(argv)
    if bad := [s for s in a.set if "=" not in s]:
        ap.error(f"--set needs NAME=VALUE, not {bad[0]!r}")
    given = {n: _number(v) for n, v in (s.split("=", 1) for s in a.set)}
    try:
        views = is_views(_text(pathlib.Path(a.file)))
        drawing = (read_views(a.file, a.part, given, not a.no_shape, a.sheet)
                   if views else read(a.file, a.part, given, not a.no_shape))
    except (OSError, UnicodeDecodeError, PartError) as e:
        print(e, file=sys.stderr)
        return 1
    if a.json:
        print(json.dumps({k: getattr(drawing, k)
                          for k in (VIEWS if views else RESULT)},
                         ensure_ascii=False))
        return 0
    try:
        for line in (_views if views else _table)(drawing):
            print(line, flush=True)
    except BrokenPipeError:             # the reader, such as head, is done
        os.dup2(os.open(os.devnull, os.O_WRONLY), 1)
        return 0
    for line in drawing.warnings:
        print("warning:", line, file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
