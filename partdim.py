"""PartDim: was die Zeichnung einer fertigen Form zeigt.

Benannte Punkte, Maße, Linien quer zur Achse und der Hinweis des Blocks
``dim { … }``. Gerechnet wird mit den Werten von PartParam; weder sie noch
die Form werden geändert, und *wo* ein Maß steht, bestimmt der Zeichner.

:func:`lesen` macht aus einem Teiltext und den Eingaben die Maße als
einfache Daten; ein Wirt mit eigenem Leser ruft :func:`anweisung` je Zeile.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import partparam
from partparam import (NAME, TextFehler, bedingt, einsetzen, lies, punkt,
                       rechne, zahl)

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
    soll = b.werte.get(name)
    # gerundete Stationen (ein Kegel auf 0,001 mm): an einem kurzen
    # Schenkel dreht das den Winkel um mehr als 0,01°
    spiel = 0.01
    if ecke:
        spiel = max(spiel, math.degrees(0.002 / max(
            min(math.dist(o, u), math.dist(o, v)), 0.002)))
    if isinstance(soll, (int, float)) and abs(soll - out["wert"]) > spiel:
        raise TextFehler(f"das Maß „{name}“ misst {out['wert']:g}, der Wert "
                         f"ist {soll:g}")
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


def lesen(quelle: str, eingaben: dict | None = None,
          tabelle=partparam._keine_tabelle) -> Blatt:
    """Der Teiltext mit diesen Eingaben: die Werte des Blocks ``param``, die
    Punkte aus ``shape`` und ``dim``, die Maße, Linien und Hinweise. Die
    Form selbst bleibt ungelesen -- sie gehört der Schicht dazwischen.
    """
    werte, warnungen = partparam.auswerten(quelle, eingaben, tabelle)
    b, block = Blatt(werte=werte, warnungen=warnungen), None
    for nr, zeile in list(partparam.zeilen(quelle))[1:]:
        wort, _, rest = zeile.partition(" ")
        if zeile == "}" or rest == "{":
            block = None if zeile == "}" else wort
        elif block == "dim" or block == "shape" and wort == "point":
            try:
                if wort not in MUSTER:
                    heim = ("gehört in den Block param { … }"
                            if wort in partparam.MUSTER
                            else "ist keine Anweisung")
                    raise TextFehler(f"„{wort}“ {heim}")
                anweisung(b, wort, rest)
            except TextFehler as e:
                raise TextFehler(f"Zeile {nr}: {e}") from None
    return b
