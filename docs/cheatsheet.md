# PartDim on one page

For agents and for people in a hurry. Details: [reference](reference.md).

PartDim is a file that names what the drawing of a turned part shows. It stands
beside the file of the part and uses the names of its values. The axis runs
horizontally; lengths in mm, angles in degrees.

`bush.dim`, for the Partdown part (version 2 or 3) [`bush.part`](../examples/bush.part):

```partdim
partdim 0.1

point A = [dc/2, 0]
point B = [da/2, l]
point C = [dc/2, b]
point I = [d/2, l]

dim l: A to B below
dim b: A to C above
dim dc: dia A left
dim d: dia I right
dim da: dia B right

note "Bush %%c{da:g} / %%c{d:g} x {l:g} mm"
note "Collar %%c{dc:g} x {b:g} mm" when b >= 4
```

PartDim is not Partdown. Keep `dim`, `cross`, `note` and `point` out of the `.part`
file, and `param`, `let` and `tolerance` out of the `.dim` file.

## Statements

```text
partdim 0.1                                  first line of every file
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

1. Name a dimension after the value it shows (`dim l` for the value `l`). It is then
   checked against that value.
2. Points carry the **radius**, not the diameter: `[d/2, 0]`.
3. Declare a point before it is used.
4. No new values here. A missing size goes into the part.
5. One statement per line, names in ASCII, each name once.
6. Give every size once. Do not dimension each piece of a chain and the whole.
7. Never state positions, rows or text heights: the drawing program places them.
8. No tolerances here. They stand in the part, `tolerance d = size(bore.wall, fit: "H7")`
   or `size(…, plus: 0, minus: 0.1)`; name the dimension like it.
9. Radii, chamfers, hole patterns, `ref`, `digits`, `finish`, `view` do not work
   yet. Say so in the note, or tell the user; do not invent syntax.

## Loop

1. Write `NAME.dim` beside `NAME.part`.
2. `partdim NAME.dim --json`, and again with `--set NAME=VALUE` for other sizes,
   the smallest and the largest included. Values from elsewhere: `--part FILE.json`.
3. Exit code 0: compare the listed values with what the drawing should show.
   Exit code 1: the message names the line, `Zeile 8: …`. Fix that line.

| Message | Meaning | Do |
| --- | --- | --- |
| `das Maß „l“ misst 29, der Wert ist 30` | the dimension does not measure the value it is named after | correct its points, or rename it |
| `kein Punkt „Q“` | unknown point | declare it above |
| `„x“ ist nicht bekannt` | the part has no value `x` | correct the name |
| `„x“ steht im Teil, ließ sich aber nicht lesen` | `x` is in the part but no plain number | `--set x=…` |
| `… ist nicht zu lesen` | syntax | compare with the statements above |
| `„let“ ist keine Anweisung von PartDim` | belongs to the part | move it there |
| `das Maß „l“ gibt es schon` | name used twice | rename one, or give both a `when` |
| `das Maß „w“ misst nichts` | points coincide or lie on a line | choose other points |
| `… ist kein Platzhalter` | wrong format | use `{x}`, `{x:g}` or `{x:.1f}` |
| `… beginnt mit „partdim 0.1“` | first line missing | add it |
