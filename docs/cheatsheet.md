# PartDim on one page

For agents and for people in a hurry. Details: [reference](reference.md). This is version 0.2; for parts that are not
turned and views of one's own see the draft [0.3](../SPEC-0.3.md).

PartDim is a file that names what the drawing of a turned part shows. It stands beside the file of the
part and uses the names of its values. The axis runs horizontally; lengths in mm, angles in degrees.

`flange.dim`, for the part data [`flange.json`](../examples/flange.json):

```partdim
partdim 0.2

dim dia da, d
dim l
dim hole bolt_1
dim first: angle right to bolt_1

view Z = detail(at: edge, dia: 8)
dim c: chamfer edge
finish face ra 3.2 "both sides" on workshop

table marking "Marking|on the rim"
row marking "DN {dn}  {material}"
row marking "Heat {heat}" when heat != none
note "Deburr all edges" on workshop
```

PartDim is not Partdown. Keep `dim`, `note` and `point` out of a `.part` file, and `param`, `let` and
`tolerance` out of the `.dim` file.

## Statements

```text
partdim 0.2                                  first line of every file
dim NAME, NAME                               lengths, found on the shape by value
dim dia NAME, NAME                           diameters, holes, pitch circles by value
dim hole FRAME                               diameter, count, depth, sinks, thread, position, pitch
point NAME = [r, z]                          r radius, z position along the axis
dim NAME: P to Q [above|below]               length |z(P) - z(Q)|
dim NAME: P to Q left|right                  across the axis |r(P) - r(Q)|
dim NAME: dia P [left|right]                 diameter 2 * r(P), or of the hole at a frame
dim NAME: angle P from Q to R                angle at P, at most 180
dim NAME: angle FRAME to FRAME               around the axis; also up down left right
dim NAME: angles around tap_# [from up]      once around, hole to hole
dim NAME: chamfer P                          1.0x45°
  … "%%c<> text"  ref  in Z                   printed text, (auxiliary), in a detail
extra auto | extra none                      add what is still open, or not
view Z = detail(at: P, dia: 8)               enlarged circle
finish P ra 3.2 ["text"] [in Z]              surface symbol
note "text {name} {name:g} %%c" [at P [in Z]]
table NAME "Title|subtitle"                  then: row NAME "text"
table NAME "Title" columns "Pos|Qty|Part"    then: row NAME "1|6|Bolt", a cell per column
cross hidden|center at z (dia: d)            line across the axis
mark ring(dia: k, count: n, start: w)        ticks in the end view
flow P to Q                                  direction of the flow
each r in rows { … }   each i in 1..4 { … }  tap_# is the current one
STATEMENT on workshop|customer when CONDITION
```

## Rules

1. Name a dimension after the value it shows. It is then checked against that value.
2. Points carry the **radius**, not the diameter: `[d/2, 0]`.
3. A point, table or detail stands above its use.
4. No new values here. A missing size goes into the part.
5. Names in ASCII, each once per sheet.
6. Give every size once. Mark one that closes a chain `ref`.
7. Never state positions, rows or text heights: the drawing program places them.
8. No tolerances here. They stand in the part, `tolerance d = size(bore.wall, fit: "H7")` or
   `size(…, plus: 0, minus: 0.1)`; name the dimension like it.
9. `dim l`, `dim dia d`, `dim hole`, `chamfer`, `extra auto` need the shape of the part: from PartUp for a
   `.part`, if installed and the part is turned about z with holes along or across z, else as JSON. In `dim hole NAME` the
   name is that of `NAME = hole(…)` in the part, or a frame of the JSON. Without a shape use points.

## Loop

1. Write `NAME.dim` beside `NAME.json` or `NAME.part`.
2. `partdim NAME.dim --json`. With a `.part` again with `--set NAME=VALUE` for the smallest and the
   largest size.
3. Exit code 0: compare the listed dimensions with what the drawing should show, and read `open` and
   `warnings`. Exit code 1: the message names the line and the rule. Fix that line.

| Rule | Meaning | Do |
| --- | --- | --- |
| D01 | does not measure the value it is named after | correct its points, or rename it |
| D02 | unknown name | declare it above, or correct it |
| D03, D04 | cannot be read, or no statement of PartDim | compare with the statements above |
| D06 | name used twice | rename one, or give both a `when` or a sheet |
| D07 | measures nothing | choose other points |
| D10 | the point is not on the shape | correct it; `r` is the radius |
| D14 | wrong placeholder | `{x}`, `{x:g}` or `{x:.1f}` |
| D15 | the shape has no such size | wrong name, or measure it from points |
| D18, D20 | tolerances disagree with each other or with the dimension | correct the part |
| D19 | outside the circle of its detail | larger `dia`, or leave out `in Z` |
| D21 | the part gives no profile or frames | use points, or give the shape |
| D22, D23 | too much, or cannot be computed | simplify the expression |
| D24 | the part data is wrong | [the format](../SPEC.md#2-the-part-as-data) |
