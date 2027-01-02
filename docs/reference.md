# Reference

What PartDim can say, by example. The exact rules are in the [specification](../SPEC.md).
All but the last chapter is about version 0.2. Every example below is a file in [`examples/`](../examples) and is run by the tests.

- [The file and its part](#the-file-and-its-part)
- [Measures from points](#measures-from-points)
- [Sizes by value](#sizes-by-value) · [Holes and angles around](#holes-and-angles-around) ·
  [What is added](#what-is-added)
- [Details, surfaces, notes](#details-surfaces-notes) · [Tables](#tables)
- [Tolerances](#tolerances)
- [Sheets, conditions, repeats](#sheets-conditions-repeats)
- [What is checked](#what-is-checked)
- [Views of your own: version 0.3](#views-of-your-own-version-03) · [A section that bends](#a-section-that-bends) ·
  [Holes turned into a section](#holes-turned-into-a-section) ·
  [A standard that rounds](#a-standard-that-rounds)

## The file and its part

A PartDim file describes the drawing of one part. This is
[`bush.dim`](../examples/bush.dim), complete:

```partdim
partdim 0.2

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

![The drawing: a bush with a collar, five dimensions and a note](img/bush.svg)

The first line names the language and its version. After it stands one statement per line. An
open bracket or a trailing `=` or `,` continues a line. `//` starts a comment.

`d`, `da`, `l` are names of the part. PartDim uses them and never defines or changes one. The
command takes them from the file of the same name beside the drawing, or from the one given
with `--part`:

- **`NAME.json`**, the full form: values, points, frames, the profile, holes and tolerances
  ([all keys](../SPEC.md#2-the-part-as-data)). [`flange.json`](../examples/flange.json) is one.
- **`NAME.part`**, a Partdown 2 or 3 part. Read are the numbers of its parameters and `let`
  bindings, and the tolerances of its sizes. Its shape comes [from PartUp](#the-shape-of-a-part-file),
  if that is installed. A binding that is not a plain number (a list, a formula, a
  member of something else) is passed over; using it is an error that says so. A unit its version
  does not have (`1 inch` in Partdown 2) is an error, too, and so is a part of more than 500 000
  characters.

`--set NAME=VALUE` replaces an input. It changes a value, not a shape given as data: with
`NAME.json` a dimension of that name is then refused, because it no longer measures its value. With
`NAME.part` PartUp builds the shape anew.

### The shape of a .part file

With [PartUp](https://github.com/pzfreo/partup) installed (`pip install partup`, or `$PARTUP` naming the
program), `partdim` has it build the part and takes the half section and the holes from the faces of the
solid. No JSON is needed: sizes are looked up on the shape, points are checked against it and open sizes
are listed. [`cover.part`](../examples/partup/cover.part) with
[`cover.dim`](../examples/partup/cover.dim) is an example.

This works for parts turned about the z axis, with holes along it, across it or slanted: plain, stepped,
countersunk or blind. Domed caps and dished ends belong to them, if their spheres have the centre on the
axis and the part has no other faces; `dim h` reaches the crown. Of a part with other faces too (flats, bosses, a handle, engraving, a hole past the
axis) what turns is taken, and a warning says how many faces are left out. Without such faces the section has
to have the volume of the solid; where it has not, or PartUp does not build the part, a warning says why and
only the numbers are used. `--no-shape` leaves PartUp out.

**Holes have the names of the part.** After `bolts = hole(…)` in the part, `dim hole bolts` dimensions
them, `bolts_1`, `bolts_2`, … are the single ones, counterclockwise from +x, and
`dim w: angle bolts_1 to bolts_2` is the angle between two. The same holds for `port = cut(…)`. It does
not work if another statement of the part needs the hole, such as a chamfer on its edge; the message
says so.

## Measures from points

`point NAME = [r, z]` names a place in the half section: `r` is the distance from the axis (the
**radius**), `z` the position along it. The axis runs from left to right. Both may be any
expression over the values: `[(d + da)/4, l - t]`.

`dim NAME: …` adds one dimension. **The name matters.** If a value of the same name exists, in
upper or lower case, the dimension has to measure it:

```text
line 8: the dimension "l" measures 29, the value is 30 [D01]
```

**Lengths.** `dim l: A to B below` is the distance **along the axis**. The side, `above` or
`below`, may be left out; the drawing program then chooses. With `left` or `right` the distance
is measured across the axis.

```partdim
partdim 0.2

point P = [15, 0]
point Q = [15, a]
point R = [12, a + b]
point S = [8, l]

dim a: P to Q above
dim b: Q to R above
dim l: P to S below
```

The part is [`shaft.part`](../examples/shaft.part). Its last step has no dimension of its own: it
follows from the other three. (The diameters are left out to keep the example short.)

![The stepped shaft with a chain of two lengths above and the total length below](img/shaft.svg)

**Diameters.** `dim da: dia B right` is twice the radius of B; `left` or `right` is the end of the
part it stands beyond.

**Angles.** `dim w: angle A from S to K` is the angle at A between the lines to S and to K, at most
180°. S need not be a corner of the part. Here it is straight above A, so that the angle is
measured from the end face:

```partdim
partdim 0.2

point A = [dk/2, 0]
point K = [da/2, zk]
point S = [da/2, 0]
point B = [da/2, l]
point I = [d/2, 0]

dim w: angle A from S to K
dim l: A to B below
dim da: dia B right
dim dk: dia A left
dim d: dia I left
```

![A bush with a 45 degree chamfer, dimensioned by its angle](img/angle.svg)

**Chamfers.** `dim c: chamfer A` prints `1.0x45°` for the bevelled edge at A. It needs the profile.

**Text in place of the number.** A string after a dimension is printed instead of the number; `<>`
in it stands for the number, as in `"<> clear"`. ⌀ and a count are written along:
`"%%c<> ground"`. A size looked up by its value takes one, too: `dim dia da "%%c<> ground"`. Without `<>` it is meant for designations:

```partdim
partdim 0.2

point A = [da/2, 0]
point B = [da/2, l]
point I = [d/2, l]
point T = [da/2, l - t]

dim l: A to B below
dim t: T to B above
dim g: dia B right "M18x1.5"
dim d: dia I left
note "Thread M18x1.5, {t:g} mm long"
```

![A bush with an external thread, its diameter printed as M18x1.5](img/thread.svg)

The part is [`thread.part`](../examples/thread.part). A text without `<>` hides the number, and
nothing compares the two.

**`ref`** at the end marks an auxiliary dimension: `dim rest: S to B above ref` prints `(17.75)`.

## Sizes by value

If the part gives its profile, most sizes need only their name. `dim l` finds the length of the
value `l` on the shape, `dim dia da, k` the diameters: a hole (`6x ⌀11.0`), a turned surface or a
pitch circle. A size the shape does not have is refused:

```text
line 3: the shape has no diameter l = 40 [D15]
```

This is [`flange.dim`](../examples/flange.dim); what the command prints for it stands in the
[README](../README.md#try-it):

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

## Holes and angles around

A hole is named by a **frame** on its axis. `dim hole bolt_1` gives all about it: diameter and
count, depth, sinks and thread, pitch circle or position, pitch: `4x ⌀6.0x15.0 / ⌀11.0x6.0` is four blind
holes 15 deep with a counterbore ⌀11, 6 deep; `⌀11.0x90°` is a countersink; `4x M8 / ⌀6.8x12.0` a thread in a
hole drilled 12 deep. A slanted hole also gets its lean, the angle against the plane square to the axis. `dim q: dia tap_1` is only its diameter, `dim h: tap_1 to
face` its distance from the frame `face`.

`dim w: angle tap_1 to tap_2` is the angle between two holes in the end view. `up`, `down`, `left`
and `right` may stand in place of a frame. `dim taps: angles around tap_# from up` goes once
around, from each hole to the next; `tap_#` stands for `tap_1`, `tap_2`, …. The last angle closes
the circle and is printed in parentheses.

## What is added

`extra auto` adds every size the text leaves open, and nothing twice. `extra auto` alone dimensions
a whole part. Without it nothing is added, and the command lists what is `open`. Which rules it
follows stands in the [specification](../SPEC.md#5-named-and-added-dimensions). It cannot know which
size matters for the function of the part: name those.

## Details, surfaces, notes

- `view Z = detail(at: A, dia: 8)` draws the circle around A enlarged. Lengths, angles, surfaces and
  notes that end in `in Z` stand there.
- `finish A ra 3.2 "both sides"` puts a surface symbol at A.
- `note "Deburr"` is a line under the drawing, `note "no burr" at A` a text with a leader. `{name}`
  inserts a value, `{name:g}` a number without trailing zeros, `{name:.1f}` one with one decimal,
  `%%c` is ⌀.
- `cross hidden at z (dia: d)` draws a dashed line across the axis, `cross center …` a dash-dotted one.
- `mark ring(dia: k, count: 8)` draws ticks on a circle of the end view, `flow a to b` the arrow of
  the flow.

## Tables

`table marking "Marking|on the rim"` is a framed table with title and subtitle, each `row marking
"…"` its next line. What only the order knows, such as the heat of the material, comes as a value of
the part and is left out with `when` while it is unknown: `row marking "Heat {heat}" when heat !=
none`.

**With columns** a table is a parts list or a table of the sizes a part comes in. `|` parts the
cells, and a row that has too few or too many is an error. This is
[`family.dim`](../examples/family.dim), one drawing for three flanges:

```partdim
partdim 0.2

dim dia da "%%cD"
dim dia d "%%cB"
dim dia k "%%cK"
dim dia dk
dim l "L"

table sizes "Sizes" columns "DN|D|B|K|L"
each s in sizes {
  row sizes "{s.dn}|{s.da}|{s.d}|{s.k}|{s.l}"
}

table parts "Parts list" columns "Pos|Qty|Part|Material"
row parts "1|1|Flange DN {dn}|{material}"
row parts "2|6|Hexagon bolt M10 x 40|A2-70"
row parts "3|6|Washer 10|A2"
```

```text
da            diameter          120  ⌀D
d             diameter           50  ⌀B
k             pitch circle       90  ⌀K
dk            hole               11  6x ⌀11.0
l             length             18  L
table: sizes  Sizes
       DN | D   | B  | K   | L
       50 | 120 | 50 | 90  | 18
       65 | 140 | 65 | 110 | 18
       80 | 160 | 80 | 128 | 20
table: parts  Parts list
       Pos | Qty | Part                  | Material
       1   | 1   | Flange DN 50          | 1.4571
       2   | 6   | Hexagon bolt M10 x 40 | A2-70
       3   | 6   | Washer 10             | A2
open: diameter 118, z = 17, angle 60°
```

![A flange with letters at its dimensions, a table of three sizes and a parts list](img/family.svg)

The dimensions print letters, and the table says what each letter is for every size. They are still
measured on the part that is drawn. The rows come from `sizes`, a table among the values of
[`family.json`](../examples/family.json). A `.part` file holds no such table; there you write
each row: `row sizes "50|120|50|90|18"`.

`{material}` is what the part says under `material`; a `.part` file gives it, too, and the thread of a
hole `bolts = hole(…, thread: "M8")` as `{bolts.thread}`. So neither has to be typed again.

**Not checked:** that the numbers in a row belong to a real size, and that a parts list is complete.
PartDim knows the one part it measures and no assembly.

## Tolerances

A tolerance belongs to the part, so there is no statement for it here. **The dimension of the same
name prints it.** A Partdown part says a fit or deviations, and either is read:

```text
tolerance d  = size(bore.wall, fit: "H7")
tolerance da = size(ring.sides, plus: 0, minus: 0.1)
```

With JSON they stand under `tolerances`, those of lengths, too, as in
[`ring.json`](../examples/ring.json) for this drawing:

```partdim
partdim 0.2

point A = [da/2, 0]
point B = [da/2, l]
point I = [d/2, l]

dim l: A to B below
dim d: dia I right
dim da: dia B right
```

![A ring with a fit H7, one-sided deviations and a symmetric tolerance](img/tolerances.svg)

In JSON a tolerance may also say [where it holds](../SPEC.md#7-tolerances). Then the dimension that
measures the same faces prints it, whatever its name. A tolerance that no dimension shows is a
warning.

PartUp 0.2.31 accepts a fit on the wall of a single hole and on the sides of an extruded circle. It refuses
one on a revolved face. It knows `plus` and `minus` but does not build a part that has them yet;
`partdim` prints them all the same. If PartUp is installed, it also says for which face a tolerance
holds: one named `d` that stands at another diameter than the value `d` is refused, and where the face
is not known, a warning says so. Where the part cannot carry a tolerance, a text can:
`dim d: dia I right "<> H7"`. Whether PartDim should get a statement of its own for this is an
[open question](open-questions.md#7-where-do-tolerances-belong).

## Sheets, conditions, repeats

- `… on workshop` or `… on customer` puts a statement on one of two sheets. The same name may stand on
  each once, measured or worded differently.
- `… when b >= 4` lets a statement apply for some values only. Two statements may share a name if only
  one of them applies. `when b >= 4 {` begins a block of several.
- `each t in taps { … }` repeats statements for every row of a table of the part, `each i in 1..4 { … }`
  for every number. Inside, `tap_#` is `tap_1`, then `tap_2`.

The order is: statement, `ref`, `in Z`, `on workshop`, `when …`.

## What is checked

A text is refused with the number of the line and the id of the [rule](../SPEC.md#8-rules): a statement
that cannot be read, an unknown name, a dimension that does not measure the value it is named after or
measures nothing, a point off the shape, a size the shape does not have, a name used twice, data that is
missing. In Python that is `partdim.TextError`; its base class `partdim.PartError` stands for part data
that is wrong.

**Not checked:** that a text without `<>` agrees with the number, and that named dimensions form no
closed chain.

## Views of your own: version 0.3

A file that begins with `partdim 0.3` says which views the drawing has and what stands in each. The part
need not be turned: [`bracket.dim`](../examples/views/bracket.dim) in the
[README](../README.md#views-of-your-own-03-draft) is an angle bracket. This version is a draft and may
still change; its exact rules are in [SPEC-0.3.md](../SPEC-0.3.md). Values, expressions, `when`, `each`, tables
and tolerances are as above.

This is [`bush.dim`](../examples/views/bush.dim), a bush with a groove, drawn lying, from its end, cut, and
with the groove enlarged:

```partdim
partdim 0.3
front from left up y            // drawn lying, the axis across the sheet

point O = [0, 0]                // [r, z] of the half section
point P = [da/2, 0]
point Q = [da/2, l]
point I = [d/2, l]
point G1 = [da/2, a]
point G2 = [da/2, a + b]
point N = [dn/2, a + b/2]
point E1 = [0, l]
point M = [da/2, l - 8]

view F = look(from: front)
view E = look(from: right, beside: F)
view A = section(from: front, through: O, mark: E, under: F)

axis O to E1

dim l: P to Q below in F
dim da: dia Q right in A
dim d: dia I left in A

view Z = detail(of: A, at: N, d: 12, scale: 5)
dim a: P to G1 above in A
dim b: G1 to G2 above in Z
dim dn: dia N right in Z
finish N ra 0.8 to 1.6 "ground" in Z
lettering text("B 30", height: 3, at: M) in F
```

`partdim examples/views/bush.dim` prints:

```text
view: F  look from [-1, 0, 0]
view: E  look from [0, 0, 1]
view: A  section from [-1, 0, 0]
view: Z  detail of A at [0, 22, 13.5] ⌀12
l             length             40  40.0  in F
da            diameter           50  ⌀50.0  in A
d             diameter           30  ⌀30.0  in A
a             length             12  12.0  in A
b             length              3  3.0  in Z
dn            diameter           44  ⌀44.0  in Z
finish: Ra 0.8-1.6 ground  at [0, 22, 13.5]  in Z
lettering: B 30, 3 high  at [0, 25, 32]  in F
```

**Views.** `look` is seen from a direction, `section` cuts square to it through a point, `detail` enlarges
a circle of another view. The six names `front`, `back`, `left`, `right`, `top` and `bottom` are Partdown's: the
front looks at the part from -y, z up. `front from left up y` states another front, and the six names are
told from that one. `mark: E` draws the line of the section on the view E. `beside:` and `under:` say next to which
view it stands; the rest of the arrangement is up to the program that draws.

**Places.** `[x, y, z]` is a point of the part, `[r, z]` one of its half section, the plane yz.
`[u, v] on xz(3)` lies on a plane moved along its normal. A frame,
`frame h = place(origin: [20, 0, 0], z: x)`, has directions as well: a hole and the axis of a diameter need one.

**Dimensions** end in `in` and their view.

- `dim l: P to Q below in F` measures what the view shows from left to right, `left` and `right` what it shows from
  bottom to top. Without a side it is the distance of the two, and `true` the real length of an edge that lies
  aslant.
- `dim d: dia P in F` is a diameter about the z axis, `dia P about h` one about the axis of a frame,
  `radius P about C` a radius.
- `dim width: overall below in F` is the size of the whole body from left to right, with `left` or `right` from bottom
  to top. It needs the box round the body: of a `.part` PartUp gives it, in a JSON file it is the key `box`, the lowest
  and the highest corner. In a view turned so that the side runs along none of x, y and z it is refused.
- `dim b: hole h in F` counts the holes like the one at the frame `h` and says depth, sinks and thread. It
  reads them from the shape of the part. Of a `.part` that does not turn about z it counts the round
  holes along the same direction, as wide and as long.
- `nominal(w, within: 1)` after the side of a length, a diameter or a radius prints the value `w` and checks that the
  part comes near it: [a standard that rounds](#a-standard-that-rounds).

**An assembly.** A place of one of its parts is `nozzle_1.end_b`, a value of it `{nozzle_1.da:g}`, and a dimension
named `nozzle_1.l` is checked against the value `l` of that part
([`nozzles.dim`](../examples/views/nozzles.dim)). `hole` does not count the holes of a single part yet.
[The rules](../SPEC-0.3.md#the-parts-of-an-assembly).

**What the program adds.** Where a program that draws can annotate by itself, `extra auto` asks for it, `extra none welds`
leaves out a kind (`dims`, `overall`, `balloons`, `welds`) and `without nozzle_2.angle` a single item. A dimension you
write replaces the added one of its name. The names come from that program; where it has none, these lines are
refused. [The rules](../SPEC-0.3.md#what-the-program-adds).

**Position numbers and welds.** `balloon nozzle_1 in F` shows the position number of a part, `balloon flange_1 at
flange_1.face in L` with its leader at that place, and `weld flange_1.n1 in F` the symbol of a seam. Number and symbol
come from the program that draws; you say only that they stand there. One you write replaces the added one. Where you write
some yourself, a warning names the parts still without a number and the seams not shown; `without nozzle_2` says that one
is left out on purpose.
[The rules](../SPEC-0.3.md#position-numbers-and-welds).

**A parts list** is a table. Where the program that draws hands over its parts as a list of rows, the list follows them,
and the text says which columns it has:

```text
table list "{words.title}" columns "{words.pos} | {words.part}" on workshop
each p in parts {
  row list "{p.pos} | {p.name}" on workshop
}
```

The names (`parts`, `pos`, `words`) are those of that program. `on workshop` stands on both lines: on the rows alone, the
other sheet shows a table without rows. PartDim does not check that the list is complete, nor that its numbers
are those at the balloons; take both from one source ([`parts_list.dim`](../examples/views/parts_list.dim)).

A length the view shows foreshortened is refused:

```text
line 9: "t": the view F shows 80.00 of 94.34 mm, foreshortened [D28]
```

**One sheet at a time.** The command lists the workshop's sheet, with `--sheet customer` the other. In Python
`partdim_views.read` does the same ([its arguments](../SPEC-0.3.md#in-the-tool)).

**Not checked:** whether a point lies on the part. Only a program with the solid can tell. A dimension
named after a value still has to measure it. Nor are there sizes by value, `chamfer` and the list of
open sizes; these are only in 0.2.

### A section that bends

Two taps 60° apart do not lie in one plane, so no plain section shows both. This one runs through the first as far as the
axis, bends there and leaves through the second. Its second half is turned into the picture:

![A ring from its end with the bent section line, and the section with one tap above and one below](img/taps.svg)

A small script made this picture to explain the view; it shows fewer dimensions than the file,
[`taps.dim`](../examples/views/taps.dim):

```partdim
partdim 0.3
// A ring with two radial taps, w apart. One section shows both: it bends at
// the axis, and its second half is turned into the picture.

let s = sin(w/2)
let c = cos(w/2)

point O = [0, 0, 0]
point P1 = [-da/2 * s, da/2 * c, 0]            // in the half of tap_1
point Q1 = [-da/2 * s, da/2 * c, l]
point I1 = [-d/2 * s, d/2 * c, l]
point W1 = [-d/2 * s, d/2 * c, l1 + dt/2]      // on the wall of tap_1
point P2 = [da/2 * s, da/2 * c, 0]             // in the half of tap_2
point W2 = [d/2 * s, d/2 * c, l2 + dt/2]

view F = look(from: z)
view A = section(from: [-c, -s, 0], up: tap_1, through: tap_1, about: z, to: tap_2,
                 mark: F, beside: F)

dim w: angle O from tap_1 to tap_2 in F
dim l1: P1 to tap_1 above in A
dim l2: P2 to tap_2 below in A
dim l: P1 to Q1 above in A
dim dt: dia W1 about tap_1 in A
dim dt_2: dia W2 about tap_2 in A
dim da: dia Q1 right in A
dim d: dia I1 left in A
```

`partdim examples/views/taps.dim` prints:

```text
view: F  look from [0, 0, 1]
view: A  section from [-0.866, -0.5, 0], through [-50, 86.6025, 15] and [50, 86.6025, 45]
w             angle              60  60.0°  in F
l1            length             15  15.0  in A
l2            length             45  45.0  in A
l             length             60  60.0  in A
dt            diameter            8  ⌀8.0  in A
dt_2          diameter            8  ⌀8.0  in A
da            diameter          200  ⌀200.0  in A
d             diameter          100  ⌀100.0  in A
```

- `about` is the axis it bends at: `x`, `y` or `z`, or that of a frame. `through` and `to` name a place in each half.
  If the taps move, the section follows.
- `from` is square to the axis and to `through`, as in any section, and `mark` needs a view along the axis.
- Every place used in this view, or in a detail of it, lies on one of the halves. It is measured where it stands after the
  turn, so depth, diameter and place along the axis are true.
- From one half into the other only a length along the axis is measured. The angle between the taps belongs into the
  view along the axis, here F.

### Holes turned into a section

A bent section has two halves. Where more holes stand at more angles, `fold` turns them one by one into a flat section
([`folded.dim`](../examples/views/folded.dim)):

```partdim
partdim 0.3
// A ring with two kinds of taps and a vent, each at its own angle. One flat
// section shows them all: single holes are turned into its plane.

point O = [0, 0, 0]
point P1 = [da/2 * cos(w1), da/2 * sin(w1), 0]      // beside tap_1
point W1 = [d/2 * cos(w1), d/2 * sin(w1), l1 + dt/2]
point P2 = [da/2 * cos(w2), da/2 * sin(w2), 0]      // beside tap_2
point B2 = [da/2 * cos(w2), da/2 * sin(w2), l2 - 10]
point P3 = [da/2 * cos(w3), da/2 * sin(w3), 0]      // beside the vent
point Q = [0, da/2, l]
point M2 = [(da/2 - 10) * cos(w2), (da/2 - 10) * sin(w2), l2 - 10]  // on the axis of tap_2
point R = [0, -da/2, 0]
point S = [0, -da/2, l]

view F = look(from: z)
view A = section(from: x, through: O, about: z, fold: [tap_1, tap_2, vent left],
                 mark: F, beside: F)

dim l: R to S left in A
dim l1: P1 to tap_1 right in A
dim l2: P2 to tap_2 left in A
dim l3: P3 to vent left in A
dim step: tap_1 to tap_2 right in A
dim dt: dia W1 about tap_1 in A
dim slant: angle tap_2 from B2 to M2 in A
dim da: dia Q above in A
dim w12: angle O from tap_1 to tap_2 in F
```

`partdim examples/views/folded.dim` prints:

```text
view: F  look from [0, 0, 1]
view: A  section from [1, 0, 0], with tap_1 turned right by 30°, tap_2 turned left by -30°, vent turned left by 90°
l             length             60  60.0  in A
l1            length             15  15.0  in A
l2            length             45  45.0  in A
l3            length             12  12.0  in A
step          length             30  30.0  in A
dt            diameter            8  ⌀8.0  in A
slant         angle              45  45.0°  in A
da            diameter          200  ⌀200.0  in A
w12           angle             120  120.0°  in F
```

- Each name in `fold` is the frame of a hole. It is turned about `about` to the side it stands nearer to; `vent left`
  says the side, and has to where both are equally near. The sides are `left` and `right` where the axis
  stands upright in the view, `above` and `below` where it lies.
- Places beside a folded hole, at its own angle, are measured after the turn. All others lie in the cutting plane.
- Between two different angles only a length along the axis is measured, as `step` here. The angle between the
  holes belongs into the view along the axis.
- A hole whose axis passes the axis of the turn at a distance is refused, and so is one whose frame starts on it.
- **Not checked:** whether the body around a hole looks the same in the plane it is turned into. A program that draws
  has to.

### A standard that rounds

A table may give 210 where the part, built from its radius and diameter, measures 209.15
([`elbow.dim`](../examples/views/elbow.dim)):

```partdim
partdim 0.3
view F = look(from: front)
point A = [R + da/2, 0, 0]
point T = [R, 0, R + da/2]
dim w: A to T right nominal(w, within: 1) in F
```

It prints `210.0`, and as data `value` stays 209.15 with 210 in `nominal`. With another radius and the old table value it is
refused, where a typed number would stay and be wrong:

```text
line 5: the dimension "w" measures 247.15, more than 1 off its nominal 210 [D30]
```

`within` has to be said. For a plain `210` a text follows: `nominal(w, within: 1) "{w:g}"`. If the part has a tolerance of this
name, the measured size has to lie inside it around the nominal. A tolerance of the part may bring a nominal
itself: `{"plus": 1, "minus": 1, "nominal": 210}`.
