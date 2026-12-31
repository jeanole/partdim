"""Run the conformance cases.

    python run.py                 the interpreter in this repository
    python run.py --with MODULE   another one

A case is a PartDim file. The comment lines at its top say what must happen:

    expect   ok | error Dxx | finding Dxx
    rule     what the case is about
    part     the part in ``parts/``: Partdown numbers, or data as JSON
    set      other values for its inputs, NAME=NUMBER ...
    shows    name | kind | value | printed text [| sheet], every dimension
    adds     the same for each one added under "extra auto"
    open     the sizes nothing determines: kind value, ... [| sheet]
    row      table | text [| sheet], of a table without columns
    table    table | head of each column [| sheet]
    cells    table | each cell of a row [| sheet]
    note     each note
    warnings how many
    needs    drawing: only a program that draws can tell. Described here,
             not run without one
    status   planned: no interpreter has to meet it yet; the text is accepted

An entry without a sheet holds for both.

MODULE has ``read(text, part, inputs) -> dict``, ``part`` being the path of the
part, with the keys of ``partdim --json`` (SPEC.md, section 6), and ``Refused``,
the exception it raises for a text it refuses, with the attribute ``rule``. A
program that draws adds ``findings(text, part, inputs) -> list`` of rule ids.
"""
import argparse
import collections
import importlib
import json
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
SHEETS = ("workshop", "customer")


class Own:
    """The interpreter of this repository."""

    def __init__(self):
        sys.dont_write_bytecode = True
        sys.path.insert(0, str(HERE.parent))
        import partdim
        import partdim_cli
        self.Refused, self.partdim, self.cli = (
            partdim.PartError, partdim, partdim_cli)

    def read(self, text, part, inputs):
        data, warnings = self.cli.read_part(part, inputs)
        if self.cli.is_views(text):
            return self.views(text, data)
        d = self.partdim.read(text, **data)
        d.warnings += warnings
        return json.loads(json.dumps({
            k: getattr(d, k) for k in self.cli.RESULT}))


    def views(self, text, data):
        """A text of version 0.3 is read for one sheet at a time."""
        out = {"dimensions": [], "tables": [], "notes": [], "added": {},
               "open": None, "warnings": []}
        for s in SHEETS:
            d = self.cli.views_of(text, data, s)
            for key in ("dimensions", "notes"):
                out[key] += [{**m, "sheet": s} for m in getattr(d, key)]
            out["tables"] += [{**t, "sheet": s, "rows": [
                {"text": " | ".join(r), "cells": r} for r in t["rows"]]}
                for t in d.tables]
            out["warnings"] += [w for w in d.warnings
                                if w not in out["warnings"]]
        return json.loads(json.dumps(out))


def tolerance(t) -> str:
    if not t:
        return ""
    if "fit" in t:
        return " " + t["fit"]
    if t["plus"] == t["minus"]:
        return f" ±{t['plus']:g}"
    return f" {t['plus']:+g}/{0 - t['minus']:+g}"


def lines(d: dict) -> dict:
    """What a result says, in the words of a case, for each sheet."""
    def shown(m):
        return (f"{m['name']} | {m['kind']} | {round(m['value'], 3):.10g} | "
                + m["printed"] + tolerance(m["tolerance"]))

    def joined(t, cells):
        return " | ".join([t["name"], *cells]).replace("%%c", "⌀")

    out = {}
    for s in SHEETS:
        def here(x):
            return x.get("sheet") in (None, s)
        out[s] = {
            "shows": [shown(m) for m in d["dimensions"] if here(m)],
            "adds": [shown(m) for m in d["added"].get(s, ())],
            "open": [f"{o['kind']} {round(o['value'], 3):.10g}"
                     for o in (d["open"] or {}).get(s, ())],
            "row": [f"{t['name']} | {r['text']}" for t in d["tables"]
                    if here(t) and not t["columns"]
                    for r in t["rows"] if here(r)],
            "table": [joined(t, t["columns"]) for t in d["tables"]
                      if here(t) and t["columns"]],
            "cells": [joined(t, r["cells"]) for t in d["tables"]
                      if here(t) and t["columns"]
                      for r in t["rows"] if here(r)],
            "note": [n["text"] for n in d["notes"] if here(n)]}
        for of in out[s].values():
            of.sort()
    return out


def expected(head: list) -> dict:
    out = {s: collections.defaultdict(list) for s in SHEETS}
    for key, line in head:
        *_, last = line.split(" | ")
        sheets = (last,) if last in SHEETS else SHEETS
        if last in SHEETS:
            line = line.removesuffix(f" | {last}")
        for s in sheets:
            out[s][key] += line.split(", ") if key == "open" else [line]
    return {s: {k: sorted(o[k]) for k in (
        "shows", "adds", "open", "row", "table", "cells", "note")} for s, o in out.items()}


def check(module, text: str, head: list) -> str:
    """What is wrong with the outcome of a case, or nothing."""
    one = dict(head)
    expect, _, rule = one["expect"].partition(" ")
    part = HERE / "parts" / one["part"]
    inputs = {n: float(v) for n, v in
              (s.split("=") for s in one.get("set", "").split())}
    if expect == "finding":
        found = module.findings(text, part, inputs)
        return "" if rule in found else f"found {found}"
    try:
        d = module.read(text, part, inputs)
    except module.Refused as e:
        if expect == "error" and e.rule == rule and "status" not in one:
            return ""
        return f"refused: {e}"
    except Exception as e:              # a crash is a failed case
        return f"crash {type(e).__name__}: {e}"
    if "status" in one:
        return ""
    if expect == "error":
        return "accepted"
    want, got = expected(head), lines(d)
    for s in SHEETS:
        for key in want[s]:
            if want[s][key] != got[s][key]:
                return f"{key} on {s}: {got[s][key]} not {want[s][key]}"
    if len(d["warnings"]) != int(one.get("warnings", 0)):
        return f"warnings: {d['warnings']}"
    return ""


def results(module):
    """``(case, outcome, what)``: ok, FAIL, planned or described."""
    for path in sorted(HERE.glob("*.dim")):
        text = path.read_text(encoding="utf-8")
        head = re.findall(r"^// (\w+): (.*)$", text, re.M)
        one = dict(head)
        if one.get("needs") == "drawing" and not hasattr(module, "findings"):
            yield path.stem, "described", one["expect"]
            continue
        wrong = check(module, text, head)
        yield path.stem, ("FAIL" if wrong else one.get("status", "ok")), (
            wrong or one["expect"])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--with", dest="module", metavar="MODULE")
    name = ap.parse_args().module
    if name:
        sys.path.insert(0, "")
    count = collections.Counter()
    for case, outcome, what in results(
            importlib.import_module(name) if name else Own()):
        count[outcome] += 1
        print(f"{outcome:<10}{case}  {what}")
    print(f"{count['ok']} met, {count['FAIL']} failed, "
          f"{count['planned']} planned, {count['described']} described")
    return bool(count["FAIL"])


if __name__ == "__main__":
    sys.exit(main())
