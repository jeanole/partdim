# PartDim on one page

For agents and for people in a hurry. Details: [reference](reference.md). Version 0.2 is for
turned parts and comes first; [version 0.3](#version-03-views-of-your-own), a draft, is for any part and
for views of your own.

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
`tolerance` out of the `.dim` file (0.3 has a `let` of its own).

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

## Version 0.3: views of your own

A draft: it may still change. Take it for a part that is not turned, or to choose the views yourself. Rules
1 to 8 hold here, too, but **every dimension says its view**, and points are measured from, not sizes looked up: there is no
`dim l` alone, `dim hole FRAME`, `chamfer` or `open`, and `extra auto` means something else. [Complete files](../examples/views).

```text
partdim 0.3                                  first line of every file
front from DIRECTION [up DIRECTION]          another front view; once, before the views
view F = look(from: front)                   front back left right top bottom, x y z, [a, b, c], a frame
view A = section(from: right, through: P, mark: F)    cut through P, its line drawn on F
view B = section(from: D, through: P, about: z, to: Q, mark: F)   bent at the axis: half through P, half through Q
view C = section(from: D, through: P, about: z, fold: [h1, h2 right])   flat, the holes at these frames turned into it
view Z = detail(of: A, at: P, d: 8, scale: 5)         enlarged circle
  … beside: F  under: F  title: "…"  hidden: true  turn: 30  behind: false
point NAME = [x, y, z]                       or [r, z], the half section: the plane yz
point NAME = [u, v] on xy(5)                 on a plane, a frame or place(…)
frame NAME = place(origin: P, z: D, x: D)    a place with directions, as in Partdown
let NAME = EXPRESSION                        a value of the text
dim NAME: P to Q [above|below|left|right|true] in F   along the sheet; true: its real length
dim NAME: overall above|below|left|right in F     the whole body, from its box
dim NAME: dia P [about FRAME] in F           diameter about the z axis, or that of a frame
dim NAME: radius P about Q in F
dim NAME: angle P from Q to R in F           angle at P
dim NAME: hole FRAME in F                    count, diameter, depth, sinks, thread
  … nominal(VALUE, within: 1)                after the side: prints VALUE, refused if measured further off
  … "%%c<> text"  ref                         after the side, before in F
axis P to Q [about C] | axis ring(d: k) [in F]
line hidden|thin P to Q in F
note "text" [at P in F]                      without a place: a line under the drawing
finish P ra 3.2 [to 6.3] ["text"] in F
lettering text("SN 7", height: 3, at: P) in F         engraved, true size
extra auto|none [dims|overall|balloons|welds]         what the drawing program adds by itself, if it can
without NAME                                 … except this one
balloon MEMBER [at P] in F                   its position number, if the drawing program has one
weld NAME in F                               the symbol of a seam, likewise
table, row, flow, each, when, on workshop|customer    as in 0.2; flow P to Q in F
```

In an assembly a place is `MEMBER.NAME` (`nozzle_1.end_b`), a value `{nozzle_1.da:g}`, a dimension of a part
`dim nozzle_1.l: …`. Not after `hole`. For a member that may be absent: `when n > 1` or `when nozzle_2 != none`.

`partdim NAME.dim` lists one sheet, `--sheet customer` the other. It measures each dimension in its view
but has no solid: whether a point lies on the part is **not** checked. Name the dimensions after
values, then D01 finds a wrong point.

| Rule | Meaning | Do |
| --- | --- | --- |
| D28 | foreshortened, or the axis stands at a slant in this view | another view, a side, or `true` |
| D29 | the text states a tolerance | put it in the part |
| D30 | measured further from `nominal(…)` than `within` | correct the points or the value; widen `within` only if the standard rounds so |
| D31 | a place off both halves of a bent section or not beside a folded hole, or a section that cannot bend so | take a point on the half; `from` square to the axis and to `through` |
| D32 | a hole that cannot be turned into the section | name its side, or give it a view of its own |

## Loop

1. Write `NAME.dim` beside `NAME.json` or `NAME.part`.
2. `partdim NAME.dim --json`. With a `.part` again with `--set NAME=VALUE` for the smallest and the
   largest size.
3. Exit code 0: compare the listed dimensions with what the drawing should show, and read `open` (0.2) and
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
