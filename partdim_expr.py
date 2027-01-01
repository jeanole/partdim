"""Expressions, placeholders and lines: what it takes to read a statement.

An expression is taken apart with :mod:`ast` and computed node by node, never
with ``eval``: it can calculate, compare and select, and call only what stands
in :data:`FUNCTIONS`.
"""
from __future__ import annotations

import ast
import functools
import keyword
import math
import operator
import re
from contextvars import ContextVar

from partdim_messages import MESSAGES, text as _text

MAX_LINES = 600
MAX_STATEMENT = 20_000      # characters of one statement
MAX_LIST = 20_000           # entries with those of lists inside, characters
MAX_LENGTH = 5000           # of one text, of one list
MAX_NUMBER = 1e15
MAX_STEPS = 100_000         # per expression: nodes and values moved
MAX_SIZE = 100_000.0        # mm
MAX_COUNT = 200             # of ``each i in 1..n``
MAX_DEPTH = 20              # blocks inside one another
MAX_WORK = 600_000          # everything together, see work()
SHORT = 200                 # characters: expressions this long stay parsed

NAME = r"[A-Za-z_][A-Za-z0-9_]*"


class PartError(ValueError):
    """A refusal. ``rule`` is its id in SPEC.md, section 8; ``line`` the line
    of the text, where there is one. ``code`` says what is wrong and stays the
    same whatever the words are, ``params`` are the values in the message; a
    refusal of the command's own has only its ``message``."""

    def __init__(self, message: str | None = None, rule: str = "",
                 line: int | None = None, *, code: str | None = None,
                 **params):
        if message is None:
            message = _text(code, params, MESSAGES)
        super().__init__(message)
        self.message, self.rule, self.line = message, rule, line
        self.code, self.params = code, params

    def __str__(self):
        return ((f"line {self.line}: " if self.line else "") + self.message
                + (f" [{self.rule}]" if self.rule else ""))

    def at(self, line: int) -> "PartError":
        """The same error with its line, unless it already has one."""
        self.line = self.line or line
        return self


class TextError(PartError):
    """The text itself is wrong."""

    def __init__(self, message: str | None = None, rule: str = "D03",
                 line: int | None = None, **more):
        super().__init__(message, rule, line, **more)


class _Cannot(ValueError):
    """A function or operator that refuses its values."""

    def __init__(self, code: str):
        super().__init__(MESSAGES[code])
        self.code = code


# ------------------------------------------------------ how much is computed


class _Counter:
    def __init__(self):
        self.done, self.line, self.error = 0, None, None


_COUNTER: ContextVar[_Counter | None] = ContextVar("work", default=None)


def work(n: float, line: int | None = None) -> None:
    """``n`` units of work, about a microsecond each, but counted and not
    measured: the same text is accepted everywhere or nowhere. Everything that
    can be repeated is counted: each run of an ``each``, each statement, each
    step of an expression."""
    c = _COUNTER.get()
    if c is None:
        return
    c.line = line or c.line
    c.done += n
    if c.done > MAX_WORK:
        c.error = c.error or TextError(rule="D22", line=c.line, code="work")
        raise c.error


def spent() -> float:
    """What the text in hand has computed so far."""
    c = _COUNTER.get()
    return c.done if c else 0.0


def limited(f):
    """``f`` and all it calls share :data:`MAX_WORK`. Once it is used up,
    that is the refusal, whatever was caught on the way."""
    @functools.wraps(f)
    def g(*a, **k):
        if _COUNTER.get() is not None:
            return f(*a, **k)
        c = _Counter()
        token = _COUNTER.set(c)
        try:
            out = f(*a, **k)
        except PartError:
            if c.error is None:
                raise
        finally:
            _COUNTER.reset(token)
        if c.error is not None:
            raise c.error from None
        return out
    return g


# ----------------------------------------------------------------- values


class Values(dict):
    """Names with their values; ``unread`` names those that exist but could
    not be read, with the reason, ``lets`` those given in their place."""

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.unread, self.lets = {}, set()


class Table(list):
    """Rows (``dict``) with their columns, which it knows even when empty."""

    def __init__(self, rows, columns=None):
        super().__init__(rows)
        self.columns = list(self[0] if columns is None and self
                            else columns or ())

    def column(self, name: str) -> list:
        if name not in self.columns and (self or self.columns):
            raise TextError(rule="D02", code="table_column", column=name)
        return [row[name] for row in self]

    def where(self, keys: dict) -> "Table":
        """The rows in which every key matches."""
        out = self
        for name, value in keys.items():
            cells = [x for x in self.column(name) if x is not None]
            if isinstance(value, (list, dict)) or value is not None and cells \
                    and not any(isinstance(x, str) == isinstance(value, str)
                                for x in cells):
                raise TextError(rule="D23", code="key", column=name,
                                value=str(value)[:40])
            out = [row for row in out if row[name] == value]
        return Table(out, self.columns)


def _unknown(name: str, values) -> TextError:
    unread = getattr(values, "unread", {})
    if name in unread:
        return TextError(rule="D02", code="unread", name=name,
                         reason=unread[name])
    return TextError(rule="D02", code="name", name=name)


# ------------------------------------------------------------ expressions


def _times(a, b):
    if isinstance(a, str) or isinstance(b, str):
        raise _Cannot("times_text")
    return float(a) * float(b)


def _in(a, b):
    return any(a is x or a == x for x in b)


def _plus(a, b):
    out = a + b
    if isinstance(out, (str, list)) and len(out) > MAX_LENGTH:
        raise _Cannot("too_long")
    return out


def _list(values) -> list:
    """Lists of lists at most: nested deeper, one could double with every
    line."""
    if any(isinstance(y, list) for x in values if isinstance(x, list)
           for y in x):
        raise TextError(rule="D22", code="list_nested")
    if _weight(values) > MAX_LIST:
        raise _Cannot("too_long")
    return values


def _weight(x) -> int:
    """How much hangs on a value: characters, entries with those of a list
    inside."""
    if isinstance(x, str):
        return len(x)
    if isinstance(x, list):
        return len(x) + sum(len(y) for y in x if isinstance(y, (list, str)))
    return 0


def _to_number(x):
    """``"33"`` as a number, ``none`` for a word."""
    try:
        return None if x is None else float(str(x).replace(",", "."))
    except ValueError:
        return None


def _round(x, digits=0):
    if digits != int(digits) or abs(digits) > 12:
        raise _Cannot("digits")
    # without digits a whole number, as it is printed in a text
    return round(x, int(digits)) if digits else round(x)


def _join(separator, values) -> str:
    out = str(separator).join(
        f"{x + 0.0:g}" if isinstance(x, float) else str(x) for x in values)
    if len(out) > MAX_LENGTH:
        raise _Cannot("too_long")
    return out


_BINARY = {ast.Add: _plus, ast.Sub: operator.sub, ast.Mult: _times,
           ast.Div: operator.truediv}
_COMPARE = {ast.Lt: operator.lt, ast.LtE: operator.le,
            ast.Gt: operator.gt, ast.GtE: operator.ge,
            ast.Eq: operator.eq, ast.NotEq: operator.ne,
            ast.In: _in, ast.NotIn: lambda a, b: not _in(a, b)}
_MARK = "word_of_python_"
_FOREIGN = re.compile(r""""[^"]*"|'[^']*'|\b(?:""" + "|".join(sorted(
    set(keyword.kwlist) - {"and", "or", "not", "if", "else", "for", "in"}))
    + r")\b")
_CONSTANTS = {"none": None, "true": True, "false": False}

# what an expression may call; angles in degrees
FUNCTIONS = {
    "sin": lambda w: math.sin(math.radians(w)),
    "cos": lambda w: math.cos(math.radians(w)),
    "tan": lambda w: math.tan(math.radians(w)),
    "atan": lambda x: math.degrees(math.atan(x)),
    "sqrt": math.sqrt, "abs": abs, "min": min, "max": max, "round": _round,
    "first": lambda *a: next((x for x in a if x is not None), None),
    "floor": math.floor, "len": len, "any": any, "all": all, "sum": sum,
    "join": _join, "number": _to_number,
}


def compute(expression: str, values, functions=FUNCTIONS):
    """The value of ``expression`` with the names in ``values``."""

    steps, copies = 0, 0

    def refuse():
        raise TextError(code="not_allowed")

    def r(n):
        nonlocal steps
        x = _r(n)
        steps += 1 + _weight(x)
        if steps > MAX_STEPS:
            raise TextError(rule="D22", code="expression_long")
        if isinstance(x, (int, float)) and not abs(x) <= MAX_NUMBER:
            raise TextError(rule="D23", code="finite")
        return x

    def rows(n):
        """``t[a: x, b: y]``: the matching rows of a table."""
        nonlocal steps
        t, s = r(n.value), n.slice
        if not isinstance(t, Table) or type(s) in (
                ast.Constant, ast.UnaryOp) or type(s) is ast.Slice and type(
                s.lower) in (type(None), ast.Constant):
            return t, None              # taps[0], taps[:1]
        keys = {}
        for s in s.elts if type(s) is ast.Tuple else [s]:
            if type(s) is not ast.Slice or type(s.lower) is not ast.Name \
                    or s.upper is None or s.step or s.lower.id in keys:
                raise TextError(code="select")
            keys[s.lower.id] = r(s.upper)
        steps += len(t) * len(keys)
        return t, t.where(keys)

    def series(element, loops) -> list:
        """``cos(t.angle) for t in taps if t.nr > 1``: a value per row."""
        nonlocal values, copies
        if not loops:
            return [r(element)]
        g, outer, out = loops[0], values, []
        if type(g.target) is not ast.Name or g.is_async:
            refuse()
        over = r(g.iter)
        if not isinstance(over, list):
            raise TextError(rule="D23", code="for")
        copies += len(over) * len(outer)
        for x in over:
            values = {**outer, g.target.id: x}
            if all(r(c) for c in g.ifs):
                out += series(element, loops[1:])
        values = outer
        return out

    def _r(n):
        k = type(n)
        if k is ast.Constant and isinstance(n.value, (int, float, str)):
            return n.value
        if k is ast.Name:
            if n.id in _CONSTANTS:
                if n.id in values:
                    raise TextError(rule="D02", code="word", name=n.id)
                return _CONSTANTS[n.id]
            if n.id not in values:
                raise _unknown(n.id, values)
            return values[n.id]
        if k is ast.Attribute:
            x = r(n.value)
            if x is None:
                return None
            if isinstance(x, Table):
                return x.column(n.attr)
            if not isinstance(x, dict) or n.attr not in x:
                raise TextError(rule="D02", code="column", column=n.attr)
            return x[n.attr]
        if k is ast.List:
            return _list([r(x) for x in n.elts])
        if k is ast.BinOp and type(n.op) in _BINARY:
            return _BINARY[type(n.op)](r(n.left), r(n.right))
        if k is ast.UnaryOp and isinstance(n.op, ast.Not):
            return not r(n.operand)
        if k is ast.UnaryOp and isinstance(n.op, ast.USub):
            return -r(n.operand)
        if k is ast.BoolOp:
            either, v = isinstance(n.op, ast.Or), None
            for x in n.values:
                v = r(x)
                if bool(v) == either:
                    break
            return v
        if k is ast.IfExp:
            return r(n.body) if r(n.test) else r(n.orelse)
        if k is ast.Compare:
            left = r(n.left)
            for op, c in zip(n.ops, n.comparators):
                right = r(c)
                if type(op) not in _COMPARE:
                    raise TextError(code="comparison")
                if not _COMPARE[type(op)](left, right):
                    return False
                left = right
            return True
        if k is ast.Subscript:
            x, found = rows(n)
            s = n.slice
            if found is not None:
                return found
            if type(s) is not ast.Slice:
                if not isinstance(x, list):
                    refuse()
                if not -len(x) <= (i := r(s)) < len(x):
                    raise TextError(rule="D23", code="entry", index=i)
                return x[i]
            if s.step:
                refuse()
            out = x[r(s.lower) if s.lower else None:
                    r(s.upper) if s.upper else None]
            return Table(out, x.columns) if isinstance(x, Table) else out
        if k in (ast.GeneratorExp, ast.ListComp):
            out, g = _list(series(n.elt, n.generators)), n.generators[0]
            # only selected: the rows stay rows of a table
            if len(n.generators) == 1 and type(n.elt) is ast.Name \
                    and n.elt.id == g.target.id and isinstance(
                        t := r(g.iter), Table):
                return Table(out, t.columns)
            return out
        if k is ast.Call and isinstance(n.func, ast.Name) \
                and n.func.id in functions and not n.keywords:
            return functions[n.func.id](*map(r, n.args))
        refuse()

    shown = expression.strip()
    work(10 + len(expression) / 4)
    try:
        return r(_parse(shown))
    except PartError:
        raise
    except (SyntaxError, RecursionError, MemoryError):
        raise TextError(code="expression", text=shown) from None
    except (TypeError, ValueError, ArithmeticError, KeyError) as e:
        raise TextError(rule="D23", code="compute", text=shown, reason=str(e),
                        reason_code=getattr(e, "code", None)) from None
    finally:
        # what an error broke off is done as well
        if c := _COUNTER.get():
            c.done += steps + copies / 50


def _parse(expression: str):
    # a parsed expression takes about a hundred times the room of its text:
    # only short ones are kept, as those of a real drawing are
    return (_kept if len(expression) <= SHORT else _kept.__wrapped__)(
        expression)


@functools.lru_cache(1024)
def _kept(expression: str):
    # a name that is a word of Python (class, is, True) is none of PartDim
    tree = ast.parse(_FOREIGN.sub(
        lambda m: m[0] if m[0][0] in "\"'" else _MARK + m[0], expression),
        mode="eval").body
    for n in ast.walk(tree):
        for key in ("id", "attr"):
            if (name := getattr(n, key, "")).startswith(_MARK):
                setattr(n, key, name[len(_MARK):])
    return tree


def fill(text: str, values) -> str:
    """``{name}``, ``{row.column}``, ``{group.member.name}`` and
    ``{name:.1f}`` replaced by the values."""

    def value(m):
        x = values
        for n in m[1].split("."):
            if not isinstance(x, dict) or n not in x:
                raise _unknown(m[1], values)
            x = x[n]
        if isinstance(x, (list, dict)):
            raise TextError(rule="D14", code="placeholder_value",
                            name=m[1])
        try:
            return format(0.0 if isinstance(x, float) and x == 0 else x,
                          m[2] or "")
        except (TypeError, ValueError):
            raise TextError(rule="D14", code="placeholder_format",
                            text=m[0]) from None

    work(5 + len(text) / 20)
    place = r"\{(\w+(?:\.\w+)*)(?::(\.?\d?[gf]))?\}"
    if m := re.search(r"\{[^}]*\}?|\}", re.sub(place, "", text)):
        raise TextError(rule="D14", code="placeholder", text=m[0])
    out = re.sub(place, value, text)
    if len(out) > MAX_LENGTH:
        raise TextError(rule="D22", code="message_long")
    return out


# ------------------------------------------------------------- statements


def split(line: str, separator: str) -> list:
    """``line`` taken apart at ``separator`` where it stands neither in
    brackets nor in quotes."""
    out, depth, quoted, start, i = [], 0, False, 0, 0
    while i < len(line):
        c = line[i]
        if c == '"':
            quoted = not quoted
        elif not quoted and c in "([{":
            depth += 1
        elif not quoted and c in ")]}":
            depth -= 1
        if not quoted and not depth and line.startswith(separator, i):
            out.append(line[start:i])
            i += len(separator)
            start = i
            continue
        i += 1
    return out + [line[start:]]


def condition(rest: str, values) -> tuple:
    """``(statement, whether it applies)`` of ``… when <condition>``."""
    parts = split(rest, " when ")
    if len(parts) > 2:
        raise TextError(code="two_when")
    return parts[0].strip(), (len(parts) == 1
                              or bool(compute(parts[1], values)))


def parse(pattern: str, word: str, rest: str):
    """``rest`` taken apart by the pattern of its statement."""
    m = re.fullmatch(pattern, rest)
    if not m:
        raise TextError(code="syntax", text=f"{word} {rest}")
    return m


def number(x, what: str, rule: str = "D23") -> float:
    if not isinstance(x, (int, float)) or not abs(x) <= MAX_SIZE:
        raise TextError(rule=rule, code="number", what=what,
                        value=str(x)[:40], limit=MAX_SIZE)
    return float(x)


def point(p) -> tuple:
    if not (isinstance(p, (list, tuple)) and len(p) == 2):
        raise TextError(rule="D23", code="point")
    return number(p[0], "r"), number(p[1], "z")


def statements(text: str):
    """``(line number, statement)``; an open bracket, or a ``=`` or ``,`` at
    the end, takes in the next line."""
    lines = text.splitlines()
    if len(lines) > MAX_LINES:
        raise TextError(rule="D22", code="text_long", limit=MAX_LINES)
    pending, start = "", 0
    for nr, raw in enumerate(lines, 1):
        # a comment begins anywhere but inside quotes
        line = re.match(r'(?:"[^"]*"|(?!//).)*', raw)[0].strip()
        if not line:
            continue
        start = start if pending else nr
        pending = f"{pending} {line}".strip()
        if len(pending) > MAX_STATEMENT:
            raise TextError(rule="D22", line=start, code="statement_long",
                            limit=MAX_STATEMENT)
        bare = re.sub(r'"[^"]*"', "", pending)
        if not bare.endswith(("=", ",")) and \
                sum(map(bare.count, "([")) <= sum(map(bare.count, ")]")):
            yield start, pending
            pending = ""
    if pending:
        raise TextError(line=start, code="statement_open")


# ----------------------------------------------------------------- blocks

BLOCKS = {"each": rf"({NAME}) in (.+) \{{", "when": r"(.+) \{"}


def tree(lines) -> list:
    """``[(line, word, rest, statements inside or None), …]``; ``each … {``
    and ``when … {`` begin a block, ``}`` ends it."""
    top: list = []
    opened, inside = [], [top]
    for nr, text in lines:
        word, _, rest = text.partition(" ")
        if text == "}":
            if not opened:
                raise TextError(line=nr, code="block_end")
            opened.pop()
            inside.pop()
        elif word in BLOCKS:
            if len(opened) >= MAX_DEPTH:
                raise TextError(rule="D22", line=nr, code="blocks_nested",
                                limit=MAX_DEPTH)
            inner: list = []
            inside[-1].append((nr, word, rest, inner))
            inside.append(inner)
            opened.append(nr)
        else:
            inside[-1].append((nr, word, rest, None))
    if opened:
        raise TextError(line=opened[-1], code="block_open")
    return top


def run(nodes: list, values: dict, do) -> None:
    """Every statement to ``do(line, word, rest)``, those in an ``each`` once
    per row. There ``name#`` is the name with the number of the row."""
    for nr, word, rest, inner in nodes:
        work(5 + len(rest) / 20, nr)
        try:
            if inner is None:
                do(nr, word, rest)
                continue
            m = parse(BLOCKS[word], word, rest)
            if word == "when":
                if compute(m[1], values):
                    run(inner, values, do)
                continue
            over = _over(m[2], values)
        except PartError as e:
            raise e.at(nr)
        before, cost = dict(values), 5 + sum(
            2 + len(rest) / 20 for _nr, _word, rest, _in in _all(inner))
        for i, row in enumerate(over, 1):
            work(cost, nr)
            values[m[1]] = row
            run(_numbered(inner, _row_number(row, i)), values, do)
        if m[1] in before:
            values[m[1]] = before[m[1]]
        else:
            values.pop(m[1], None)


def _over(expression: str, values) -> list:
    """What ``each`` runs over: rows, a list or ``1..n``."""
    first, *last = split(expression, "..")
    if last:
        a, b = compute(first, values), compute(last[0], values)
        if len(last) > 1 or not all(
                isinstance(x, (int, float)) and x == int(x) for x in (a, b)) \
                or b - a >= MAX_COUNT:
            raise TextError(rule="D23", code="each_count", limit=MAX_COUNT)
        return list(range(int(a), int(b) + 1))
    out = compute(expression, values)
    if not isinstance(out, list):
        raise TextError(rule="D23", code="each")
    return out


def _all(nodes):
    for n in nodes:
        yield n
        yield from _all(n[3] or ())


def _row_number(row, i: int) -> int:
    """What ``#`` stands for: the ``nr`` of the row, the number itself, else
    the how-manieth it is."""
    if isinstance(row, dict) and "nr" in row:
        return row["nr"]
    return row if type(row) is int and row >= 0 else i


def _numbered(nodes: list, i) -> list:
    """``#`` behind a name as a number; that of an inner ``each`` is its
    own."""
    return [(nr, w, rest if w == "each" else
             re.sub(r"(?<=\w)#", str(i), rest),
             inner if w == "each" else inner and _numbered(inner, i))
            for nr, w, rest, inner in nodes]


def outside_strings(change, text: str) -> str:
    """``change`` applied to what does not stand in quotes."""
    return "".join(t if t.startswith('"') else change(t)
                   for t in re.split(r'("[^"]*")', text))


def names_computed(rest: str, values) -> str:
    """``tap_{t.nr + 1}``: a computed number in a name."""
    if "{" not in rest:
        return rest

    def whole(m):
        x = compute(m[1], values)
        if not isinstance(x, (int, float)) or x != int(x) or x < 0:
            raise TextError(rule="D23", code="name_number", text=m[1])
        return str(int(x))
    return outside_strings(
        lambda t: re.sub(r"(?<=\w)\{([^{}]+)\}", whole, t), rest)
