"""Expressions, placeholders and lines: what PartDim needs to read a statement.

An expression is taken apart with :mod:`ast` and computed node by node, never
with ``eval``: it can calculate and compare, and call only what stands in
:data:`FUNKTIONEN`.
"""
from __future__ import annotations

import ast
import math
import operator
import re

MAX_ZEILEN = 400
MAX_ZEICHEN = 20000         # je Anweisung
MAX_LISTE = 20_000          # Einträge samt Unterlisten, Zeichen
MAX_LAENGE = 5000           # eines Textes, einer Liste
MAX_ZAHL = 1e15
MAX_SCHRITTE = 100_000      # je Ausdruck: Knoten und bewegte Werte
MAX_MASS = 100_000.0        # mm

NAME = r"[A-Za-z_][A-Za-z0-9_]*"


class TeilFehler(ValueError):
    """Eine Absage: die Eingaben passen nicht."""


class TextFehler(TeilFehler):
    """Der Text selbst ist falsch; nennt seine Zeile."""


class Werte(dict):
    """Namen mit Werten; ``ungelesen`` nennt die, die es gibt, die sich aber
    nicht lesen ließen."""

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.ungelesen = {}


def _unbekannt(name: str, werte: dict) -> TextFehler:
    if name in getattr(werte, "ungelesen", ()):
        return TextFehler(f"„{name}“ steht im Teil, ließ sich aber nicht "
                          f"lesen ({werte.ungelesen[name]}); "
                          f"mit --set {name}=… angeben")
    return TextFehler(f"„{name}“ ist nicht bekannt")


def _mal(a, b):
    if isinstance(a, str) or isinstance(b, str):
        raise TypeError("Text lässt sich nicht malnehmen")
    return float(a) * float(b)


def _in(a, b):
    return any(a is x or a == x for x in b)


def _plus(a, b):
    out = a + b
    if isinstance(out, (str, list)) and len(out) > MAX_LAENGE:
        raise ValueError("zu lang")
    return out


def _liste(werte) -> list:
    """Höchstens Listen von Listen: tiefer verschachtelt wüchse sie mit
    jeder Zeile aufs Doppelte."""
    if any(isinstance(y, list) for x in werte if isinstance(x, list)
           for y in x):
        raise TextFehler("eine Liste ist zu tief verschachtelt")
    if _groesse(werte) > MAX_LISTE:
        raise ValueError("zu lang")
    return werte


def _groesse(x) -> int:
    """Wie viel an einem Wert hängt: Zeichen, Einträge samt denen einer
    Liste darin."""
    if isinstance(x, str):
        return len(x)
    if isinstance(x, list):
        return len(x) + sum(len(y) for y in x if isinstance(y, (list, str)))
    return 0


def _runden(x, stellen=0):
    if stellen != int(stellen) or abs(stellen) > 12:
        raise ValueError("höchstens 12 Stellen")
    # ohne Stellen eine ganze Zahl, wie sie im Text steht
    return round(x, int(stellen)) if stellen else round(x)


def _endlich(x) -> bool:
    """Eine Zahl, mit der sich rechnen lässt (auch ``nan`` ist keine)."""
    return abs(x) <= MAX_ZAHL


_RECHNEN = {ast.Add: _plus, ast.Sub: operator.sub, ast.Mult: _mal,
            ast.Div: operator.truediv}
_VERGLEICH = {ast.Lt: operator.lt, ast.LtE: operator.le,
              ast.Gt: operator.gt, ast.GtE: operator.ge,
              ast.Eq: operator.eq, ast.NotEq: operator.ne,
              ast.In: _in, ast.NotIn: lambda a, b: not _in(a, b)}
_KONSTANTEN = {"none": None, "true": True, "false": False}

# was ein Ausdruck aufrufen darf; Winkel in Grad
FUNKTIONEN = {
    "sin": lambda w: math.sin(math.radians(w)),
    "cos": lambda w: math.cos(math.radians(w)),
    "tan": lambda w: math.tan(math.radians(w)),
    "atan": lambda x: math.degrees(math.atan(x)),
    "sqrt": math.sqrt, "abs": abs, "min": min, "max": max, "round": _runden,
    "first": lambda *a: next((x for x in a if x is not None), None),
}


def rechne(ausdruck: str, werte: dict, funktionen=FUNKTIONEN):
    """Der Wert von ``ausdruck`` mit den Namen aus ``werte``."""

    schritte = 0

    def r(n):
        nonlocal schritte
        x = _r(n)
        schritte += 1 + _groesse(x)
        if schritte > MAX_SCHRITTE:
            raise TextFehler("der Ausdruck rechnet zu lange")
        if isinstance(x, (int, float)) and not _endlich(x):
            raise TextFehler("das ist keine endliche Zahl bis 1e15")
        return x

    def _r(n):
        k = type(n)
        if k is ast.Constant and isinstance(n.value, (int, float, str)):
            return n.value
        if k is ast.Name:
            if n.id in _KONSTANTEN:
                return _KONSTANTEN[n.id]
            if n.id not in werte:
                raise _unbekannt(n.id, werte)
            return werte[n.id]
        if k is ast.List:
            return _liste([r(x) for x in n.elts])
        if k is ast.BinOp and type(n.op) in _RECHNEN:
            return _RECHNEN[type(n.op)](r(n.left), r(n.right))
        if k is ast.UnaryOp and isinstance(n.op, ast.Not):
            return not r(n.operand)
        if k is ast.UnaryOp and isinstance(n.op, ast.USub):
            return -r(n.operand)
        if k is ast.BoolOp:
            oder = isinstance(n.op, ast.Or)
            v = None
            for x in n.values:
                v = r(x)
                if bool(v) == oder:
                    break
            return v
        if k is ast.IfExp:
            return r(n.body) if r(n.test) else r(n.orelse)
        if k is ast.Compare:
            links = r(n.left)
            for op, c in zip(n.ops, n.comparators):
                rechts = r(c)
                if type(op) not in _VERGLEICH:
                    raise TextFehler("dieser Vergleich ist nicht erlaubt")
                if not _VERGLEICH[type(op)](links, rechts):
                    return False
                links = rechts
            return True
        if k is ast.Call and isinstance(n.func, ast.Name) \
                and n.func.id in funktionen and not n.keywords:
            return funktionen[n.func.id](*map(r, n.args))
        raise TextFehler("das ist in einem Ausdruck nicht erlaubt")

    try:
        baum = ast.parse(ausdruck.strip(), mode="eval").body
        wert = r(baum)
    except TeilFehler:
        raise
    except (SyntaxError, RecursionError, MemoryError):
        raise TextFehler(f"„{ausdruck.strip()}“ ist kein Ausdruck") from None
    except (TypeError, ValueError, ArithmeticError, KeyError) as e:
        raise TextFehler(f"„{ausdruck.strip()}“ lässt sich nicht "
                         f"rechnen ({e})") from None
    return wert


def einsetzen(text: str, werte: dict) -> str:
    """``{name}`` und ``{name:.1f}`` durch die Werte ersetzt."""

    def wert(m):
        if m[1] not in werte:
            raise _unbekannt(m[1], werte)
        if isinstance(werte[m[1]], (list, dict)):
            raise TextFehler(f"„{m[1]}“ ist kein einzelner Wert")
        try:
            return format(werte[m[1]], m[2] or "")
        except (TypeError, ValueError):
            raise TextFehler(f"„{m[0]}“ passt nicht zum Wert") from None

    platz = r"\{(\w+)(?::(\.?\d?[gf]))?\}"
    if m := re.search(r"\{[^}]*\}?|\}", re.sub(platz, "", text)):
        raise TextFehler(f"„{m[0]}“ ist kein Platzhalter: {{name}}, "
                         "{name:g} oder {name:.1f}")
    out = re.sub(platz, wert, text)
    if len(out) > MAX_LAENGE:
        raise TextFehler("die Meldung ist zu lang")
    return out


def teile(zeile: str, trenner: str) -> list:
    """``zeile`` an ``trenner`` zerlegt, wo er weder in Klammern noch in
    Anführungszeichen steht."""
    out, tiefe, text, start, i = [], 0, False, 0, 0
    while i < len(zeile):
        c = zeile[i]
        if c == '"':
            text = not text
        elif not text and c in "([{":
            tiefe += 1
        elif not text and c in ")]}":
            tiefe -= 1
        if not text and not tiefe and zeile.startswith(trenner, i):
            out.append(zeile[start:i])
            i += len(trenner)
            start = i
            continue
        i += 1
    return out + [zeile[start:]]


def bedingt(rest: str, werte: dict) -> tuple:
    """``(Anweisung, gilt sie)`` zu ``… when <Bedingung>``."""
    stuecke = teile(rest, " when ")
    if len(stuecke) > 2:
        raise TextFehler("mehr als ein „when“")
    return stuecke[0].strip(), (len(stuecke) == 1
                                or bool(rechne(stuecke[1], werte)))


def lies(muster: str, wort: str, rest: str):
    """``rest`` nach dem Muster seiner Anweisung zerlegt."""
    m = re.fullmatch(muster, rest)
    if not m:
        raise TextFehler(f"„{wort} {rest}“ ist nicht zu lesen")
    return m


def zahl(x, was: str) -> float:
    if not isinstance(x, (int, float)) or not math.isfinite(x) \
            or abs(x) > MAX_MASS:
        raise TextFehler(f"{was}: {x!r} ist keine Zahl bis {MAX_MASS:g}")
    return float(x)


def punkt(p) -> tuple:
    if not (isinstance(p, list) and len(p) == 2):
        raise TextFehler("ein Punkt ist [r, z] aus zwei Zahlen")
    return zahl(p[0], "r"), zahl(p[1], "z")


def zeilen(quelle: str):
    """``(Zeilennummer, Anweisung)``; eine offene Klammer, ein ``=`` oder
    ``,`` am Ende zieht die nächste Zeile mit."""
    alle = quelle.splitlines()
    if len(alle) > MAX_ZEILEN:
        raise TextFehler(f"Der Text hat mehr als {MAX_ZEILEN} Zeilen.")
    offen, ab = "", 0
    for nr, roh in enumerate(alle, 1):
        # ein Kommentar beginnt überall außer in Anführungszeichen
        zeile = re.match(r'(?:"[^"]*"|(?!//).)*', roh)[0].strip()
        if not zeile:
            continue
        ab = ab if offen else nr
        offen = f"{offen} {zeile}".strip()
        if len(offen) > MAX_ZEICHEN:
            raise TextFehler(f"Zeile {ab}: mehr als {MAX_ZEICHEN} Zeichen")
        ohne = re.sub(r'"[^"]*"', "", offen)
        if not ohne.endswith(("=", ",")) and \
                sum(map(ohne.count, "([")) <= sum(map(ohne.count, ")]")):
            yield ab, offen
            offen = ""
    if offen:
        raise TextFehler(f"Zeile {ab}: die Anweisung hört nicht auf")
