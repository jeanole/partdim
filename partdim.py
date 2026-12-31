"""PartDim: was die Zeichnung einer fertigen Form zeigt.

Benannte Punkte, Maße, Linien quer zur Achse und der Hinweis. Gerechnet
wird mit Namen und Werten, die von außen kommen; weder sie noch die Form
werden geändert, und *wo* ein Maß steht, bestimmt der Zeichner.

:func:`lesen` macht aus einer PartDim-Datei und den Werten des Teils die
Maße als einfache Daten; ein Wirt mit eigenem Leser ruft :func:`anweisung`
je Zeile.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

from partdim_expr import (MAX_ZAHL, NAME, TeilFehler, TextFehler, Werte,
                          bedingt, einsetzen, lies, punkt, rechne, zahl,
                          zeilen)

VERSION = "0.1"             # der Sprache, steht in der ersten Zeile

ENTWURF = "0.2"             # docs/draft-0.2.md: braucht den Körper
KLEINSTES = 1e-3            # mm, Grad

MUSTER = {
    "point": rf"({NAME}) = (.+)",
    "cross": r"(hidden|center) at (.+) \(dia: (.+)\)",
    "dim": (rf"({NAME}): (?:(dia) ({NAME}) (left|right)"
            rf"|angle ({NAME}) from ({NAME}) to ({NAME})"
            rf'|({NAME}) to ({NAME}) (above|below))(?: "([^"]*)")?'),
    "note": r'"([^"]*)"',
}


def anweisung(b, wort: str, rest: str) -> None:
    """Eine Anweisung des Blocks, eingetragen in den Bau ``b``."""
    w = b.werte
    rest, gilt = bedingt(rest, w)
    m = lies(MUSTER[wort], wort, rest)
    if not gilt:
        return
    if wort == "point":
        if m[1] in b.punkte:
            raise TextFehler(f"den Punkt „{m[1]}“ gibt es schon")
        b.punkte[m[1]] = punkt(rechne(m[2], w))
    elif wort == "cross":
        b.linien.append({"art": m[1], "z": zahl(rechne(m[2], w), "die Lage"),
                         "d": zahl(rechne(m[3], w), "dia")})
    elif wort == "dim":
        # in der Zeichnung heißt ein Maß klein geschrieben
        if m[1].lower() in (x["name"].lower() for x in b.masse):
            raise TextFehler(f"das Maß „{m[1]}“ gibt es schon")
        b.masse.append(_mass(b, m))
    else:
        b.hinweis.append(einsetzen(m[1], w))


def _namens(name: str, namen) -> str | None:
    """Wie ``name`` in ``namen`` geschrieben ist. Groß und klein gilt gleich;
    wo es beide gibt, zählt die genaue Schreibweise."""
    if name in namen:
        return name
    gleich = [n for n in namen if n.lower() == name.lower()]
    if len(gleich) > 1:
        raise TextFehler(f"„{name}“ kann {' oder '.join(gleich)} heißen: "
                         "genau so schreiben wie im Teil")
    return gleich[0] if gleich else None


def _mass(b, m) -> dict:
    """Ein Maß aus seinen Punkten gemessen. Heißt es wie ein Wert des
    Textes, muss es ihn auch messen -- sonst steht ein Punkt falsch."""

    def p(name):
        if name not in b.punkte:
            raise TextFehler(f"kein Punkt „{name}“")
        return b.punkte[name]

    name, dia, an, seite, ecke, q, r, a, z, lage, text = m.groups()
    if dia:
        out = {"art": "dia", "punkte": [p(an)], "seite": seite,
               "wert": 2 * p(an)[0]}
    elif ecke:
        o, u, v = p(ecke), p(q), p(r)
        w = abs(math.degrees(math.atan2(u[0] - o[0], u[1] - o[1])
                             - math.atan2(v[0] - o[0], v[1] - o[1])))
        out = {"art": "angle", "punkte": [o, u, v], "seite": "above",
               "wert": min(w, 360 - w)}
    else:
        out = {"art": "laenge", "punkte": sorted((p(a), p(z)),
                                                 key=lambda x: x[1]),
               "seite": lage, "wert": abs(p(a)[1] - p(z)[1])}
    if not out["wert"] > KLEINSTES or ecke and (
            min(math.dist(o, u), math.dist(o, v)) <= KLEINSTES
            or out["wert"] > 180 - KLEINSTES):
        raise TextFehler(f"das Maß „{name}“ misst nichts: seine Punkte "
                         "liegen aufeinander oder auf einer Linie")
    # gerundete Stationen (ein Kegel auf 0,001 mm): an einem kurzen
    # Schenkel dreht das den Winkel um mehr als 0,01°
    spiel = 0.01
    if ecke:
        spiel = max(spiel, math.degrees(0.002 / max(
            min(math.dist(o, u), math.dist(o, v)), 0.002)))
    wert = _namens(name, b.werte)
    if wert is not None:
        soll = b.werte[wert]
        if isinstance(soll, bool) or not isinstance(soll, (int, float)) \
                or not abs(soll) <= MAX_ZAHL:       # auch nicht nan
            raise TextFehler(f"das Maß „{name}“ misst {out['wert']:.10g}, der "
                             f"Wert {str(soll)[:40]!r} ist keine Zahl")
        if abs(soll - out["wert"]) > spiel:
            raise TextFehler(f"das Maß „{name}“ misst {out['wert']:.10g}, der "
                             f"Wert ist {soll:.10g}")
    return {"name": name, "text": einsetzen(text, b.werte) if text else "",
            **out}


@dataclass
class Blatt:
    """Was der Text für seine Zeichnung bestimmt."""
    werte: dict = field(default_factory=dict)
    punkte: dict = field(default_factory=dict)      # Name -> (r, z)
    masse: list = field(default_factory=list)
    linien: list = field(default_factory=list)
    hinweis: list = field(default_factory=list)
    warnungen: list = field(default_factory=list)


def lesen(quelle: str, werte: dict | None = None, punkte: dict | None = None,
          toleranzen: dict | None = None) -> Blatt:
    """Eine PartDim-Datei mit den Werten des Teils: Punkte, Maße, Linien und
    Hinweise.

    ``werte``       Name -> Zahl, Text, wahr/falsch oder ``None``
    ``punkte``      Name -> ``[r, z]``, die das Teil schon benennt
    ``toleranzen``  Name -> ``{"fit": "H7"}`` oder ``{"plus": 0, "minus": 0.1}``;
                    das Maß gleichen Namens trägt sie als ``toleranz``
    """
    b = Blatt(werte=Werte() if werte is None else werte)
    b.punkte = {n: punkt(list(p)) for n, p in (punkte or {}).items()}
    alle = list(zeilen(quelle))
    if alle and alle[0][1] == f"partdim {ENTWURF}":
        raise TextFehler(
            f"Zeile {alle[0][0]}: partdim {ENTWURF} ist ein Entwurf "
            "(docs/draft-0.2.md). Seine Maße liest man am gebauten Körper ab, "
            "und dieses Werkzeug baut keinen")
    if not alle or alle[0][1] != f"partdim {VERSION}":
        raise TextFehler(f"Zeile {alle[0][0] if alle else 1}: eine "
                         f"PartDim-Datei beginnt mit „partdim {VERSION}“")
    for nr, zeile in alle[1:]:
        wort, _, rest = zeile.partition(" ")
        try:
            if wort not in MUSTER:
                raise TextFehler(f"„{wort}“ ist keine Anweisung von PartDim: "
                                 + ", ".join(MUSTER))
            anweisung(b, wort, rest)
        except TextFehler as e:
            raise TextFehler(f"Zeile {nr}: {e}") from None
    _toleranzen(b, toleranzen or {})
    ungelesen = getattr(b.werte, "ungelesen", {})
    for m in b.masse:
        if _namens(m["name"], b.werte) is None and (
                n := _namens(m["name"], ungelesen)):
            b.warnungen.append(
                f"das Maß „{m['name']}“ ist nicht geprüft: der Wert ließ "
                f"sich nicht lesen ({ungelesen[n]})")
    return b


def _toleranzen(b: Blatt, toleranzen: dict) -> None:
    """Jede Toleranz an das Maß ihres Namens; was keine Zeichnung zeigt,
    sagt eine Warnung."""
    masse = {m["name"].lower(): m for m in b.masse}
    for name, t in toleranzen.items():
        if not _ist_toleranz(t):
            raise TeilFehler(f"die Toleranz „{name}“ ist weder eine Passung "
                             "noch ein Paar aus plus und minus")
        m = masse.get(name.lower())
        # neben „d“ kann es „D“ geben: dessen Maß trägt nicht die von „d“
        if m and (m["name"] == name or m["name"] not in toleranzen and not (
                m["name"] in b.werte and name in b.werte)):
            m["toleranz"] = dict(t)
        else:
            b.warnungen.append(f"die Toleranz „{name}“ steht in keiner "
                               "Zeichnung: kein Maß heißt so")


def _ist_toleranz(t) -> bool:
    if not isinstance(t, dict):
        return False
    if set(t) == {"fit"}:
        return isinstance(t["fit"], str) and bool(re.fullmatch(
            r"([A-Z]{1,2}|[a-z]{1,2})([1-9]|1[0-8])", t["fit"]))
    return set(t) == {"plus", "minus"} and all(
        isinstance(x, (int, float)) and not isinstance(x, bool)
        and math.isfinite(x) for x in t.values()) and t["plus"] > -t["minus"]
