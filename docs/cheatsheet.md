# PartDim on one page

For agents and for people in a hurry. Details: [reference](reference.md).

PartDim is the block `dim { … }` of a part text. It names what the drawing of a
turned part shows. The axis runs horizontally; lengths in mm, angles in degrees.

```
part "Bush" {
  param {
    field l: length = 30 "Length (mm)"
    let d = 20
    let da = 30
  }
  shape {
    form "Bush" = [[d/2, 0], [da/2, 0], [da/2, l], [d/2, l]]
  }
  dim {
    point A = [da/2, 0]
    point B = [da/2, l]
    point I = [d/2, l]
    dim l: A to B below
    dim da: dia B right
    dim d: dia I right
    note "Bush %%c{da:g} / %%c{d:g} x {l:g} mm"
  }
}
```

## Statements

```text
point NAME = [r, z]                          r radius, z position along the axis
dim NAME: P to Q above|below                 length |z(P) - z(Q)|
dim NAME: dia P left|right                   diameter 2 * r(P)
dim NAME: angle P from Q to R                angle at P, at most 180
dim … "text"                                 prints text in place of the number
cross hidden|center at z (dia: d)            line across the axis
note "text {name} {name:g} {name:.1f} %%c"   %%c prints the diameter sign
STATEMENT when CONDITION                     only if it holds
```

## Rules

1. Name a dimension after the value it shows (`dim l` for `let l`). It is then
   checked against that value.
2. Points carry the **radius**, not the diameter: `[d/2, 0]`.
3. Declare a point before it is used. Points of the `shape` block can be used.
4. No arithmetic for new values here. A missing size goes into `param` as `let`.
5. One statement per line, names in ASCII, each name once.
6. Give every size once. Do not dimension each piece of a chain and the whole.
7. Never state positions, rows or text heights: the drawing program places them.
8. Tolerances go into `shape`: `tolerance d = size(I, fit: "H7")`.
9. Radii, chamfers, hole patterns, `ref`, `digits`, `finish`, `view` do not work
   yet. Say so in the note, or tell the user; do not invent syntax.

## Loop

1. Write the block.
2. `partdim FILE --json`, and again with `--set NAME=VALUE` for other sizes,
   the smallest and the largest included.
3. Exit code 0: compare the listed values with what the drawing should show.
   Exit code 1: the message starts with the line, `Zeile 17: …`. Fix that line.

| Message | Meaning | Do |
| --- | --- | --- |
| `das Maß „l“ misst 29, der Wert ist 30` | the dimension does not measure the value it is named after | correct its points, or rename it |
| `kein Punkt „Q“` | unknown point | declare it above |
| `… ist nicht zu lesen` | syntax | compare with the statements above |
| `„let“ gehört in den Block param` | wrong block | move it |
| `das Maß „l“ gibt es schon` | name used twice | rename one, or give both a `when` |
| `das Maß „w“ misst nichts` | points coincide or lie on a line | choose other points |
| `… ist kein Platzhalter` | wrong format | use `{x}`, `{x:g}` or `{x:.1f}` |
