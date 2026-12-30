"""The values of a Partdown 2 part: its ``param`` and ``let`` numbers and its
size fits.

This is not a Partdown compiler. It takes the statements ``param``, ``let`` and
``tolerance`` that stand directly in the part and passes over everything else:
the solid is not built and the file is not checked. A ``let`` that is no plain
number (a list, a formula, a member such as ``anchor.z``) is remembered as
unread, and using it is an error. Lengths in mm, angles in degrees.
"""
from __future__ import annotations

import math
import re

from partdim_expr import FUNKTIONEN, TeilFehler, TextFehler, Werte, rechne

TOKEN = re.compile(r"""\s+|//[^\n]*
    |(?P<string>"(?:\\.|[^"\\\n])*")
    |(?P<number>\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)
    |(?P<name>[A-Za-z_]\w*)
    |(?P<sign>\.\.|.)""", re.X)
UNITS = {"mm": 1.0, "cm": 10.0, "m": 1000.0, "deg": 1.0,
         "rad": math.degrees(1)}
FUNCTIONS = {k: FUNKTIONEN[k] for k in
             ("sin", "cos", "tan", "atan", "sqrt", "abs", "min", "max",
              "round")} | {
    "asin": lambda x: math.degrees(math.asin(x)),
    "acos": lambda x: math.degrees(math.acos(x)),
    "atan2": lambda y, x: math.degrees(math.atan2(y, x)),
    "floor": math.floor}


class _Reader:
    def __init__(self, text: str):
        self.tokens = [(m.lastgroup, m[0], text.count("\n", 0, m.start()) + 1)
                       for m in TOKEN.finditer(text) if m.lastgroup]
        self.i = 0

    def peek(self, n=0):
        """``(kind, text)`` of a token ahead."""
        i = self.i + n
        return self.tokens[i][:2] if i < len(self.tokens) else ("end", "")

    def line(self) -> int:
        i = min(self.i, len(self.tokens) - 1)
        return self.tokens[i][2] if i >= 0 else 1

    def next(self):
        t = self.peek()
        self.i += 1
        return t

    def want(self, *texts):
        """The next token, which has to be one of ``texts`` or of a kind."""
        kind, text = self.peek()
        if text not in texts and kind not in texts:
            raise TextFehler(f"Teil, Zeile {self.line()}: hier wird "
                             f"{' oder '.join(texts)} erwartet, nicht „{text}“")
        self.i += 1
        return text

    def expression(self) -> tuple:
        """``(expression, None)``, or ``(None, reason)`` where it holds more
        than numbers. Partdown does not end a statement with its line: an
        expression ends where one operand follows another."""
        out, shown, reason, depth, operand = [], [], None, 0, False
        while True:
            kind, text = self.peek()
            starts = kind in ("name", "number", "string")
            if kind == "end" or not depth and (
                    text in ("}", ")", ",", "..") or operand and starts):
                break
            self.i += 1
            shown.append(text)
            depth += (text in ("(", "[")) - (text in (")", "]"))
            if kind == "number":
                unit = UNITS.get(self.peek()[1])
                if unit and self.peek(1)[1] != "=":
                    shown.append(self.next()[1])
                    text = f"({text}*{unit!r})"
            elif kind == "string" or kind == "sign" and text not in "+-*/(),":
                reason = True
            out.append(text)
            operand = starts or text in (")", "]")
        if reason or not out:
            return None, "".join(shown)[:40]
        return " ".join(out), None

    def number(self, values):
        """The value of the expression ahead; an error where it has none."""
        line = self.line()
        text, reason = self.expression()
        try:
            if text is None:
                raise TextFehler(f"„{reason}“ ist keine Zahl")
            return _number(text, values)
        except TextFehler as e:
            raise TextFehler(f"Teil, Zeile {line}: {e}") from None


def _number(text: str, values: dict):
    names = Werte({"pi": math.pi, **values})
    names.ungelesen = values.ungelesen
    x = rechne(text, names, FUNCTIONS)
    if isinstance(x, bool) or not isinstance(x, (int, float)):
        raise TextFehler(f"„{text}“ ist keine Zahl")
    return x


def values(text: str, overrides: dict | None = None) -> tuple:
    """``(values, tolerances, warnings)`` of a Partdown part, as
    :func:`partdim.lesen` takes them. ``overrides`` replaces the default of a
    ``param``, or gives the number of a ``let`` that cannot be read."""
    r, out = _Reader(text), Werte()
    given, computed = dict(overrides or {}), set()
    tolerances, warnings = {}, []
    if r.peek() != ("name", "partdown") or r.peek(1)[1] != "2":
        raise TextFehler("das Teil beginnt nicht mit „partdown 2“")
    r.i = 2
    r.want("part")
    r.want("string")
    r.want("{")
    braces, brackets = 1, 0
    while braces:
        kind, word = r.next()
        if kind == "end":
            raise TextFehler("dem Teil fehlt eine schließende Klammer")
        if kind == "sign":
            braces += (word == "{") - (word == "}")
            brackets += (word in ("(", "[")) - (word in (")", "]"))
        if braces != 1 or brackets or r.peek()[0] != "name":
            continue
        after = r.peek(1)[1]
        if word == "param" and after == ":":
            name, value = _param(r, out, given)
            out[name] = value
        elif word == "let" and after == "=":
            name = r.next()[1]
            r.i += 1
            _let(r, name, out, given, computed)
        elif word == "tolerance" and after == "=":
            name = r.next()[1]
            r.i += 1
            if fit := _fit(r):
                tolerances[name] = {"fit": fit}
            else:
                warnings.append(f"die Toleranz „{name}“ ist keine Passung "
                                "und wird nicht gezeigt")
    if wrong := sorted(set(given) & computed):
        raise TeilFehler("Im Teil gerechnet, nicht einzugeben: "
                         + ", ".join(wrong))
    if wrong := sorted(set(given) - set(out)):
        raise TeilFehler("Unbekannte Eingaben: " + ", ".join(wrong))
    return out, tolerances, warnings


def _param(r: _Reader, out: dict, given: dict) -> tuple:
    name = r.next()[1]
    r.want(":")
    kind = r.want("length", "angle", "count", "ratio")
    r.want("=")
    value, low, high = r.number(out), None, None
    if r.peek()[1] == "in":
        r.next()
        low = r.number(out)
        r.want("..")
        high = r.number(out)
    if name in given:
        value = given[name]
        if isinstance(value, bool) or not isinstance(value, (int, float)) \
                or not math.isfinite(value):
            raise TeilFehler(f"{name}: {str(value)[:40]!r} ist keine Zahl")
    if kind == "count" and value != int(value):
        raise TeilFehler(f"{name}: {value:g} ist keine ganze Zahl")
    if low is not None and not low <= value <= high:
        raise TeilFehler(f"{name}: {value:g} geht nicht, erlaubt ist "
                         f"{low:g} bis {high:g}")
    return name, value


def _let(r: _Reader, name: str, out: Werte, given: dict, computed: set):
    text, reason = r.expression()
    if text is not None:
        try:
            out[name] = _number(text, out)
            computed.add(name)
            return
        except TextFehler as e:
            reason = str(e)
    if name in given:
        out[name] = given[name]
    else:
        out.ungelesen[name] = reason


def _fit(r: _Reader) -> str | None:
    """The class in ``size(feature.role, fit: "H7")``."""
    words = [r.peek(n) for n in range(10)]
    if [w for _, w in words[:2]] == ["size", "("] and \
            [w for _, w in words[3:4] + words[5:8]] == [".", ",", "fit", ":"] \
            and words[8][0] == "string" and words[9][1] == ")":
        return words[8][1][1:-1]
    return None
