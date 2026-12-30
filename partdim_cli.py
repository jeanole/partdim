"""``partdim FILE [--set NAME=VALUE …] [--json]``: read a part text and list
what its drawing shows. Exit code 0, or 1 with the reason on stderr.
"""
import argparse
import dataclasses
import json
import sys

import partdim
import partparam

KIND = {"laenge": "length", "dia": "diameter", "angle": "angle"}


def inputs(text: str, given: list) -> dict:
    """``NAME=VALUE`` as inputs: a number where the field takes one."""
    kinds = {f["name"]: f["art"] for f in partparam.felder(text)}
    out = {}
    for s in given:
        name, value = s.split("=", 1)
        if kinds.get(name) in ("length", "angle", "count"):
            try:
                value = float(value)
            except ValueError:
                pass                    # refused with the field's own words
        out[name] = value
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="partdim", description=__doc__)
    ap.add_argument("file")
    ap.add_argument("--set", action="append", default=[], metavar="NAME=VALUE",
                    help="an input of the part; may be repeated")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    if bad := [s for s in a.set if "=" not in s]:
        ap.error(f"--set needs NAME=VALUE, not {bad[0]!r}")
    try:
        with open(a.file, encoding="utf-8") as f:
            text = f.read()
        sheet = partdim.lesen(text, inputs(text, a.set))
    except (OSError, UnicodeDecodeError, partparam.TeilFehler) as e:
        print(e, file=sys.stderr)
        return 1
    if a.json:
        d = dataclasses.asdict(sheet)
        print(json.dumps({"dimensions": [
            {"name": m["name"], "kind": KIND[m["art"]], "value": m["wert"],
             "side": m["seite"], "points": m["punkte"], "text": m["text"]}
            for m in d["masse"]], "lines": d["linien"], "note": d["hinweis"],
            "warnings": d["warnungen"]}, ensure_ascii=False))
        return 0
    for m in sheet.masse:
        print(f"{m['name']:<12}{KIND[m['art']]:<10}{m['wert']:>10g}  "
              f"{m['seite']:<6} {m['text']}".rstrip())
    for line in sheet.hinweis:
        print("note:", line.replace("%%c", "Ø"))
    for line in sheet.warnungen:
        print("warning:", line, file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
