"""The values of a Partdown part, version 2 or 3: its ``param`` and ``let``
numbers and the tolerances of its sizes.

This is not a Partdown compiler. It takes the statements ``param``, ``let`` and
``tolerance`` that stand directly in the part and passes over everything else:
the solid is not built and the file is not checked. A ``let`` that is no plain
number (a list, a formula, a member such as ``anchor.z``) is remembered as
unread, and using it is an error. Lengths in mm, angles in degrees, masses in
grams. A word that stands where a unit would and is none is an error.
"""
from __future__ import annotations

import math
import re

from partdim_expr import (FUNCTIONS as COMPUTED, PartError, TextError, Values,
                          compute)

MAX_TEXT = 500_000          # characters of a part

TOKEN = re.compile(r"""\s+|//[^\n]*
    |(?P<string>"(?:\\.|[^"\\\n])*")
    |(?P<open>")
    |(?P<number>\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)
    |(?P<name>[A-Za-z_]\w*)
    |(?P<sign>\.\.|.)""", re.X)
UNITS = {"2": {"mm": 1.0, "cm": 10.0, "m": 1000.0, "deg": 1.0,
               "rad": math.degrees(1), "g": 1.0, "kg": 1000.0}}
UNITS["3"] = UNITS["2"] | {"inch": 25.4}
KINDS = {"mm": "length", "cm": "length", "m": "length", "inch": "length",
         "deg": "angle", "rad": "angle", "g": "mass", "kg": "mass"}
# what begins a statement of a part, beside ``NAME = …``
STATEMENTS = {"param", "let", "sketch", "frame", "use", "check", "datum",
              "tolerance", "material", "planned", "com", "mass", "color",
              "designation", "bought", "made", "or"}


def _round(x):
    if x % 1 == 0.5:                    # PartUp builds no such part
        raise ValueError("Partdown does not say where a half is rounded to")
    return round(x)


FUNCTIONS = {k: COMPUTED[k] for k in
             ("sin", "cos", "tan", "atan", "sqrt", "abs", "min", "max")} | {
    "round": _round,
    "asin": lambda x: math.degrees(math.asin(x)),
    "acos": lambda x: math.degrees(math.acos(x)),
    "atan2": lambda y, x: math.degrees(math.atan2(y, x)),
    "floor": math.floor}


def _wrong(line: int, message: str) -> TextError:
    return TextError(f"part, line {line}: {message}", "D24")


class _Reader:
    def __init__(self, text: str):
        if len(text) > MAX_TEXT:
            raise TextError(f"the part has more than {MAX_TEXT} characters",
                            "D22")
        self.tokens, self.i, line = [], 0, 1
        self.version, self.units = "2", UNITS["2"]
        for m in TOKEN.finditer(text):
            if m.lastgroup == "open":
                raise _wrong(line, "the text in quotes does not end")
            if m.lastgroup:
                self.tokens.append((m.lastgroup, m[0], line))
            else:
                line += m[0].count("\n")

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
            raise _wrong(self.line(), f"expected here: {' or '.join(texts)}, "
                         f'not "{text}"')
        self.i += 1
        return text

    def unit(self) -> bool:
        """Whether the word ahead is a unit of the number just read: on its
        line, and not the name of what comes next (``4 g = tube(…)``)."""
        return (self.peek()[1] in self.units and self.same_line()
                and self.peek(1)[1] not in ("=", ":", "("))

    def same_line(self) -> bool:
        return self.tokens[self.i][2] == self.tokens[self.i - 1][2]

    def no_unit(self, ends=()):
        """An error where the word behind an operand is neither a unit in its
        place nor the beginning of what comes next."""
        kind, word = self.peek()
        if kind != "name" or word in ends or word in STATEMENTS \
                or self.peek(1)[1] in ("=", ":", "("):
            return
        if word in self.units:
            raise _wrong(self.line(), f'the unit "{word}" does not stand '
                         "directly behind a number")
        if self.same_line():
            raise _wrong(self.line(), f'"{word}" is no unit of Partdown '
                         f"{self.version}: " + ", ".join(self.units))

    def expression(self, ends=()) -> tuple:
        """``(expression, None)``, or ``(None, reason)`` where it holds more
        than numbers. Partdown does not end a statement with its line: an
        expression ends where one operand follows another. ``ends`` are words
        that may stand behind it."""
        out, shown, reason, depth, operand = [], [], None, 0, False
        while True:
            kind, text = self.peek()
            starts = kind in ("name", "number", "string")
            if kind == "end" or not depth and (
                    text in ("}", ")", ",", "..") or operand and starts):
                if operand and not reason:
                    self.no_unit(ends)
                break
            self.i += 1
            shown.append(text)
            depth += (text in ("(", "[")) - (text in (")", "]"))
            if kind == "number":
                if self.unit():
                    shown.append(self.next()[1])
                    text = f"({text}*{self.units[shown[-1]]!r})"
                if depth:
                    self.no_unit()
            elif kind == "string" or kind == "sign" and text not in "+-*/(),":
                reason = True
            out.append(text)
            operand = starts or text in (")", "]")
        if reason or not out:
            return None, "".join(shown)[:40]
        return " ".join(out), None

    def literal(self, start: int) -> str | None:
        """The unit of the expression read since ``start`` if that is one
        number, ``""`` if it has none; ``None`` for anything else."""
        words = [t[:2] for t in self.tokens[start:self.i]
                 if t[1] not in ("(", ")", "-")]
        if not words or words[0][0] != "number" or len(words) > 2:
            return None
        return words[1][1] if len(words) == 2 else ""

    def number(self, values, ends=()):
        """The value of the expression ahead; an error where it has none."""
        line = self.line()
        text, reason = self.expression(ends)
        try:
            if text is None:
                raise TextError(f'"{reason}" is no number', "D24")
            return _number(text, values)
        except TextError as e:
            raise _wrong(line, e.message) from None


class _Names:
    """The values read so far, and ``pi`` unless the part names one so. A view:
    a copy for every binding would make a long part quadratic."""

    def __init__(self, values: Values):
        self.values, self.unread = values, values.unread

    def __contains__(self, name):
        return name in self.values or name == "pi"

    def __getitem__(self, name):
        return self.values[name] if name in self.values else math.pi


def _number(text: str, values: Values):
    x = compute(text, _Names(values), FUNCTIONS)
    if isinstance(x, bool) or not isinstance(x, (int, float)):
        raise TextError(f'"{text}" is no number', "D24")
    return x


def values(text: str, overrides: dict | None = None) -> tuple:
    """``(values, tolerances, warnings)`` of a Partdown part, as
    :func:`partdim.read` takes them. ``overrides`` replaces the default of a
    ``param``, or gives the number of a ``let`` that cannot be read. Beside
    the numbers there are ``material`` and, for a hole with a thread, its
    name with ``thread``."""
    r, out = _Reader(text), Values()
    given, computed = dict(overrides or {}), set()

    def new(name):
        if name in out or name in out.unread:
            raise _wrong(r.line(), f'"{name}" exists already')
    tolerances, warnings, said = {}, [], {}
    if r.peek() != ("name", "partdown") or r.peek(1)[1] not in UNITS:
        raise TextError('the part begins neither with "partdown 2" nor with '
                        '"partdown 3"', "D24")
    r.version = r.peek(1)[1]
    r.units = UNITS[r.version]
    r.i = 2
    r.want("part")
    r.want("string")
    r.want("{")
    braces, brackets = 1, 0
    while braces:
        kind, word = r.next()
        if kind == "end":
            raise TextError("a closing bracket is missing in the part", "D24")
        if kind == "sign":
            braces += (word == "{") - (word == "}")
            brackets += (word in ("(", "[")) - (word in (")", "]"))
        if kind == "name" and braces == 1 and not brackets:
            if word == "material" and r.peek()[0] == "string":
                said["material"] = _words(r.peek()[1])
            elif [r.peek(n)[1] for n in range(3)] == ["=", "hole", "("] \
                    and (thread := _thread(r)):
                said[word] = {"thread": thread}
        if braces != 1 or brackets or r.peek()[0] != "name":
            continue
        after = r.peek(1)[1]
        if word == "param" and after in (":", "="):
            new(r.peek()[1])
            name, value = _param(r, out, given)
            out[name] = value
        elif word == "let" and after == "=":
            name = r.next()[1]
            r.i += 1
            new(name)
            _let(r, name, out, given, computed)
        elif word == "tolerance" and after == "=":
            name = r.next()[1]
            r.i += 1
            if size := _size(r, out):
                tolerances[name] = size
            else:
                warnings.append(f'the tolerance "{name}" is none of a size '
                                "and is not shown")
    if wrong := sorted(set(given) & computed):
        raise PartError("computed in the part, no input: " + ", ".join(wrong),
                        "D24")
    if wrong := sorted(set(given) - set(out)):
        raise PartError("unknown inputs: " + ", ".join(wrong), "D24")
    # words, which no number of the part is computed from; a number of the
    # same name goes before
    out.update({n: x for n, x in said.items()
                if n not in out and n not in out.unread})
    return out, tolerances, warnings


def _words(string: str) -> str:
    return re.sub(r"\\(.)", r"\1", string[1:-1])


def _thread(r: _Reader) -> str | None:
    """``M8`` of ``hole(…, thread: "M8")``, read ahead."""
    n, depth = 3, 1
    while depth:
        kind, text = r.peek(n)
        if kind == "end":
            return None
        if kind == "sign":
            depth += (text in ("(", "[")) - (text in (")", "]"))
        if depth == 1 and text == "thread" and r.peek(n + 1)[1] == ":" \
                and r.peek(n + 2)[0] == "string":
            return _words(r.peek(n + 2)[1])
        n += 1
    return None


def _param(r: _Reader, out: dict, given: dict) -> tuple:
    name = r.next()[1]
    kind = None
    if r.version == "2" or r.peek()[1] == ":":      # 3 reads it off the unit
        r.want(":")
        kind = r.want("length", "angle", "mass", "count", "ratio")
    r.want("=")
    line, start = r.line(), r.i
    value, low, high = r.number(out, ("in",)), None, None
    _of_kind(r, name, kind, start, line)
    if not kind and not r.literal(start):
        raise _wrong(line, f'"{name}" needs a kind (: length) or one number '
                     "with a unit")
    if r.peek()[1] == "in":
        r.next()
        start = r.i
        low = r.number(out)
        _of_kind(r, name, kind, start, line)
        bare = r.literal(start) == ""
        r.want("..")
        start = r.i
        high = r.number(out)
        _of_kind(r, name, kind, start, line)
        if bare:                                    # 1..2 cm is 1 cm..2 cm
            low *= r.units.get(r.literal(start), 1)
    if name in given:
        value = given[name]
        if isinstance(value, bool) or not isinstance(value, (int, float)) \
                or not math.isfinite(value):
            raise PartError(f"{name}: {str(value)[:40]!r} is no number",
                            "D24")
    if kind == "count" and value != int(value):
        raise PartError(f"{name}: {value:.10g} is no whole number", "D24")
    if low is not None and not low <= value <= high:
        raise PartError(f"{name}: {value:.10g} is not allowed, only "
                        f"{low:.10g} to {high:.10g}", "D24")
    # a count is printed as one: 8 holes, not 8.0
    return name, int(value) if kind == "count" else value


def _of_kind(r: _Reader, name: str, kind, start: int, line: int) -> None:
    unit = r.literal(start)
    if kind and unit and KINDS[unit] != kind:
        raise _wrong(line, f'"{name}" is of the kind {kind}, "{unit}" is a '
                     f"unit of {KINDS[unit]}")


def _let(r: _Reader, name: str, out: Values, given: dict, computed: set):
    text, reason = r.expression()
    if text is not None:
        try:
            out[name] = _number(text, out)
            computed.add(name)
            return
        except TextError as e:
            reason = e.message
    if name in given:
        out[name] = given[name]
        out.lets.add(name)
    else:
        out.unread[name] = reason


def _size(r: _Reader, values: Values) -> dict | None:
    """``size(feature.role, fit: "H7")`` or ``size(feature.role, plus: 0.2,
    minus: 0.1)``, as :func:`partdim.read` takes it."""
    words = [r.peek(n) for n in range(10)]
    if [w for _, w in words[:2] + words[3:4] + words[5:6] + words[7:8]] != \
            ["size", "(", ".", ",", ":"]:
        return None
    if words[6][1] == "fit":
        return {"fit": words[8][1][1:-1]} if words[8][0] == "string" \
            and words[9][1] == ")" else None
    if words[6][1] not in ("plus", "minus"):
        return None
    out = {}
    r.i += 6
    for end in (",", ")"):
        side = r.want(*({"plus", "minus"} - set(out)))
        r.want(":")
        out[side] = r.number(values)
        r.want(end)
    return out
