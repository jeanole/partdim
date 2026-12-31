"""``partdim FILE.dim [--part FILE] [--set NAME=VALUE …] [--json]``: list what a
drawing shows. The values come from the part beside it, ``FILE.part`` (Partdown)
or ``FILE.json``. Exit code 0, or 1 with the reason on stderr.
"""
import argparse
import json
import math
import pathlib
import sys

import partdim
import partdim_partdown
from partdim_expr import TeilFehler, TextFehler, Werte

KIND = {"laenge": "length", "dia": "diameter", "angle": "angle"}


def _number(text: str):
    try:
        return float(text)
    except ValueError:
        return text


def part_of(sheet: pathlib.Path) -> pathlib.Path:
    """The part a drawing belongs to: the file of the same name beside it."""
    beside = [sheet.with_suffix(s) for s in (".part", ".json")]
    for p in beside:
        if p.exists():
            return p
    raise TeilFehler(f"neben {sheet.name} liegt weder {beside[0].name} noch "
                     f"{beside[1].name}; mit --part angeben")


def read_part(path: pathlib.Path, overrides: dict) -> tuple:
    """``(values, points, tolerances, warnings)`` of a Partdown or JSON file."""
    text = path.read_text(encoding="utf-8")
    if path.suffix != ".json":
        values, tolerances, warnings = partdim_partdown.values(text, overrides)
        return values, {}, tolerances, warnings
    try:
        d = json.loads(text)
    except ValueError as e:
        raise TextFehler(f"{path.name}: {e}") from None
    except RecursionError:
        raise TextFehler(f"{path.name}: zu tief verschachtelt") from None
    known = ("values", "points", "tolerances")
    if not isinstance(d, dict) or set(d) - set(known) or not all(
            isinstance(x, dict) for x in d.values()):
        raise TextFehler(f"{path.name}: erwartet werden "
                         f"{', '.join(known)}, jedes mit Namen")
    values, points, tolerances = (d.get(k, {}) for k in known)
    if wrong := sorted(set(overrides) - set(values)):
        raise TeilFehler("Unbekannte Eingaben: " + ", ".join(wrong))
    for name, x in values.items():
        if isinstance(x, (list, dict)):
            raise TextFehler(f"{path.name}: „{name}“ ist kein einzelner Wert")
        if isinstance(x, float) and not math.isfinite(x):
            raise TextFehler(f"{path.name}: „{name}“ ist keine endliche Zahl")
    for name, p in points.items():
        if not isinstance(p, list) or any(
                isinstance(x, (list, dict)) for x in p):
            raise TextFehler(f"{path.name}: der Punkt „{name}“ ist nicht "
                             "[r, z] aus zwei Zahlen")
    return Werte({**values, **overrides}), points, tolerances, []


def read(sheet, part=None, overrides=None) -> partdim.Blatt:
    """The drawing in the file ``sheet`` with the values of its part."""
    sheet = pathlib.Path(sheet)
    text = sheet.read_text(encoding="utf-8")
    part = pathlib.Path(part) if part else part_of(sheet)
    values, points, tolerances, warnings = read_part(part, overrides or {})
    out = partdim.lesen(text, values, points, tolerances)
    out.warnungen[:0] = warnings
    return out


def tolerance(t: dict | None) -> str:
    """``H7``, ``±0.2`` or ``+0/-0.1``."""
    if not t:
        return ""
    if "fit" in t:
        return t["fit"]
    if t["plus"] == t["minus"]:
        return f"±{t['plus']:g}"
    return f"{t['plus']:+g}/{-t['minus']:+g}"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="partdim", description=__doc__)
    ap.add_argument("file", metavar="FILE.dim")
    ap.add_argument("--part", metavar="FILE",
                    help="the part, .part or .json; default: the file of the "
                         "same name beside FILE.dim")
    ap.add_argument("--set", action="append", default=[], metavar="NAME=VALUE",
                    help="another value for an input; may be repeated")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    if bad := [s for s in a.set if "=" not in s]:
        ap.error(f"--set needs NAME=VALUE, not {bad[0]!r}")
    given = {n: _number(v) for n, v in (s.split("=", 1) for s in a.set)}
    try:
        sheet = read(a.file, a.part, given)
    except (OSError, UnicodeDecodeError, TeilFehler) as e:
        print(e, file=sys.stderr)
        return 1
    if a.json:
        print(json.dumps({"dimensions": [
            {"name": m["name"], "kind": KIND[m["art"]], "value": m["wert"],
             "side": m["seite"], "points": m["punkte"], "text": m["text"],
             "tolerance": m.get("toleranz")}
            for m in sheet.masse], "lines": sheet.linien,
            "note": sheet.hinweis, "warnings": sheet.warnungen},
            ensure_ascii=False))
        return 0
    for m in sheet.masse:
        printed = " ".join(filter(None, (tolerance(m.get("toleranz")),
                                         m["text"].replace("%%c", "Ø"))))
        print(f"{m['name']:<12}{KIND[m['art']]:<10}{m['wert']:>10.10g}  "
              f"{m['seite']:<6} {printed}".rstrip())
    for line in sheet.hinweis:
        print("note:", line.replace("%%c", "Ø"))
    for line in sheet.warnungen:
        print("warning:", line, file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
