# PartDim

**What the drawing of a parametric part shows, as text.** In a small file of its own you write
the dimensions, notes and tables that belong on the drawing. PartDim measures them on the
part and gives them out as a list, or as data for a program that draws. It does not draw
itself. Change an input of the part and the same file fits the next size.

| as written | `l = 60`, `b = 3` |
| --- | --- |
| ![Bush with a collar, five dimensions](docs/img/bush.svg) | ![The same text for a bush 60 mm long with a collar of 3 mm](docs/img/bush-60.svg) |

Both drawings show what this one file says ([`examples/bush.dim`](examples/bush.dim)). A CAD
application that uses PartDim drew them; it is not in this repository.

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

The part itself is a file beside it, here an ordinary Partdown one,
[`examples/bush.part`](examples/bush.part). PartDim uses its names: `l`, `da`, `dc`. The fit
H7 on the bore comes from there, too.

PartDim is a language beside Partdown 2 and 3, in a file beside the part; nothing of it goes into
the `.part` file. What Partdown can say stays in the part and is taken from there: inputs, units,
tolerances, the material, the thread of a hole. It adds what Partdown has no words for, the
points, dimensions, lines, notes and tables of a drawing ([who says
what](SPEC.md#11-what-partdown-says-already)).

[Reference](docs/reference.md) · [Card for agents](docs/cheatsheet.md) ·
[Specification](SPEC.md) · [Draft 0.3: views](SPEC-0.3.md) · [Open questions](docs/open-questions.md)

## What it is for

PartDim brings what its text names onto the drawing of the part, exactly that and at the right
place. Beside the dimensions that is further information the part does not hold: a word at an
outside diameter, a note at a hole, one more dimension, a table. All four stand in
[`cover.dim`](examples/partup/cover.dim), for a flange written in Partdown,
[`cover.part`](examples/partup/cover.part):

```partdim
partdim 0.2

point B = [k/2, l]
point R = [da/2, 0]

dim dia da "%%c<> ground"
dim dia dk "{n}x %%c<> for M10"
dim dia d, k
dim l
dim rest: B to R right
note "deburr" at B

table marking "Marking|on the rim"
row marking "Cover {da:g} x {l:g}  {material}"
row marking "{n} x M10 on %%c{k:g}"
```

`da`, `k` and `n` are values of the part, `B` and `R` points `[radius, position along the axis]`. In a
text `<>` stands for the measured number, `%%c` for ⌀ and `{n}` for a value. With
[PartUp](docs/reference.md#the-shape-of-a-part-file) installed, which builds the part,
`partdim examples/partup/cover.dim` prints:

```text
da            diameter          120  ⌀120.0 ground
dk            hole               11  6x ⌀11.0 for M10
d             diameter           50  ⌀50.0 H7
k             pitch circle       90  ⌀90.0
l             length             18  18.0
rest          across             15  15.0
table: marking  Marking | on the rim
       Cover 120 x 18  1.4571
       6 x M10 on ⌀90
note: deburr  at [45, 18]
open: diameter 118, z = 17, angle 60°
```

A table may have columns, for a parts list or for the sizes a part comes in. The dimensions then
print letters, and one drawing serves every size ([`family.dim`](examples/family.dim)):

![A flange with letters at its dimensions, a table of three sizes and a parts list](docs/img/family.svg)

The dimensions, their texts and all that stands in the tables come from PartDim. **PartDim does
not check what stands in a table**: a number in a row may belong to no real size, and a parts list
may lack a part. Values in `{}` follow the part; what is typed does not. Where the tables go and
how they look is up to the program that draws; here that was a small script for this picture.

PartDim's checks serve that purpose: a named dimension has to fit the part. Whether the drawing is
complete is not its job but the author's. The line `open` in the list above names sizes no dimension
gives. It is a hint and no promise: it does not list, for example, how long a thread is.
`extra auto` adds dimensions, only where the text asks for it.

## Views of your own (0.3, draft)

A file that begins with `partdim 0.3` says itself which views the drawing has: seen from a side,
cut, or enlarged. The part need not be turned. This is
[`bracket.dim`](examples/views/bracket.dim) for an angle bracket,
[`bracket.part`](examples/views/bracket.part):

```partdim
partdim 0.3

// seen from the wall's back, from the left and from above
view F = look(from: front)
view L = look(from: left, beside: F)
view T = look(from: top, under: F)

point O = [-l/2, 0, 0]
point R = [l/2, 0, 0]
point H = [-l/2, 0, h]
point B = [-l/2, b, 0]
point S = [-l/2, b, s]

dim l: O to R below in F
dim h: O to H left in F
dim b: O to B below in L
dim s: B to S left in L

// the hole in the wall, and those in the foot
frame wall_hole = place(origin: [0, 0, hp], z: y)
frame left_hole = place(origin: [-a/2, b - 15, 0], z: z)
point right_hole = [a/2, b - 15, 0]
dim dp: hole wall_hole in F
dim hp: O to wall_hole right in F
dim d: hole left_hole in T
dim a: left_hole to right_hole above in T
dim edge: left_hole to B left in T

note "Break all edges"
```

Every dimension is measured in its view, and one the view would show foreshortened is refused.
Whether an end lies on the part, only a program with the solid can tell. Sections, details, surface
symbols and engraved text are in [`bush.dim`](examples/views/bush.dim); the language is described in
[SPEC-0.3.md](SPEC-0.3.md). Files of version 0.2 are read as before.

A section may also bend at the axis, to show two taps in one view that do not lie in one plane
([`taps.dim`](examples/views/taps.dim), [how it is written](docs/reference.md#a-section-that-bends)):

![A ring from its end with the bent section line, and the section with one tap above and one below](docs/img/taps.svg)

## Why

- **Text CAD stops before the drawing.** Languages such as Partdown describe a solid in text
  that people and AI agents can read, compare and change. The shop still asks for a
  dimensioned drawing, usually made by hand or by code written for one part.
- **You say what matters, not where it goes.** Rows, spacing and text positions are the job
  of the program that draws.
- **A wrong drawing is an error.** A dimension named like a value has to measure that value,
  and a size the shape does not have is refused, with the line number, instead of printed.
- **Every dimension has a name.** Tools, tolerances and hand edits still find `l` after the
  part has changed.

## Try it

```sh
git clone https://github.com/jeanole/partdim
cd partdim
python3 -m venv .venv && . .venv/bin/activate
pip install .
partdim examples/flange.dim
```

This is a flange with a circle of holes and the table of its marking,
[`examples/flange.dim`](examples/flange.dim). Its shape comes as data,
[`examples/flange.json`](examples/flange.json), so most sizes need only their name:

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

```text
da            diameter          120  ⌀120.0
d             diameter           50  ⌀50.0 H7
l             length             18  18.0
bolt_1.d      hole               11  6x ⌀11.0
bolt_1.circle pitch circle       90  ⌀90.0
bolt_1.pitch  around             60  60.0°
first         around             30  30.0°
c             chamfer             1  1.0x45°
finish: Ra 3.2 both sides  at [40, 18]  on workshop
detail: Z ⌀8 at [60, 17]
table: marking  Marking | on the rim
       DN 50  1.4571
note: Deburr all edges  on workshop
```

It needs Python 3.11 or newer and nothing else. `--json` gives everything as data,
`--set heat=A17` another value; a shape given as JSON does not change with it. In Python, with your
own data in place of `...`:

```python
import partdim

drawing = partdim.read(text, {"d": 50, "da": 120, "l": 18}, profile=[...], holes=[...])
drawing.dimensions   # name, kind, value, printed, points, sheet, tolerance, ...
drawing.tables       # with their rows
drawing.open         # sizes no dimension gives
drawing.warnings     # what is not wrong, but worth a look
```

## What it can say

| You want | You write | |
| --- | --- | --- |
| a size by its value | `dim l` · `dim dia d, k` | [Sizes](docs/reference.md#sizes-by-value) |
| everything about a hole | `dim hole bolt_1` | [Holes](docs/reference.md#holes-and-angles-around) |
| a length or diameter from points | `dim l: A to B below` · `dim d: dia A` | [Points](docs/reference.md#measures-from-points) |
| an angle, a chamfer | `dim w: angle A from S to K` · `dim c: chamfer A` | [Points](docs/reference.md#measures-from-points) |
| all angles of the end view | `dim taps: angles around tap_# from up` | [Holes](docs/reference.md#holes-and-angles-around) |
| the rest by itself | `extra auto` | [Added](docs/reference.md#what-is-added) |
| an enlarged detail | `view Z = detail(at: A, dia: 8)` | [Details](docs/reference.md#details-surfaces-notes) |
| a surface symbol, a note | `finish A ra 3.2` · `note "DN {dn}"` | [Details](docs/reference.md#details-surfaces-notes) |
| a table | `table marking "Marking"` · `row marking "DN {dn}"` | [Tables](docs/reference.md#tables) |
| a parts list, a table of sizes | `table parts "Parts list" columns "Pos\|Qty\|Part"` | [Tables](docs/reference.md#tables) |
| something on one sheet only | `… on workshop` · `… on customer` | [Sheets](docs/reference.md#sheets-conditions-repeats) |
| something for some sizes only | `… when b >= 4` | [Conditions](docs/reference.md#sheets-conditions-repeats) |
| a fit or a tolerance | in the part; the dimension prints it | [Tolerances](docs/reference.md#tolerances) |
| views of your own (0.3) | `view F = look(from: front)` · `view A = section(…)` | [Views](docs/reference.md#views-of-your-own-version-03) |
| a section through two planes (0.3) | `section(…, about: z, to: tap_2)` | [Bent](docs/reference.md#a-section-that-bends) |
| single holes turned into a section (0.3) | `section(…, about: z, fold: [tap_1, vent left])` | [Folded](docs/reference.md#holes-turned-into-a-section) |
| the size of the whole body (0.3) | `dim width: overall below in F` | [Views](docs/reference.md#views-of-your-own-version-03) |
| a position number, a weld symbol (0.3) | `balloon nozzle_1 in F` · `weld flange_1.n1 in F` | [Views](docs/reference.md#views-of-your-own-version-03) |
| the rounded size of a standard (0.3) | `dim w: A to B left nominal(w, within: 1)` | [Rounded](docs/reference.md#a-standard-that-rounds) |

## Where it stands

Version 0.3.6, early: the language may still change. Version 0.3 of the language is a draft.

- **Works:** turned parts with holes along, across or slanted to the axis; everything in the
  table above is read, measured and checked. `conformance/` holds 103 cases; `run.py` meets
  100 of them here. Of the others, two are rules nobody has to meet yet and one needs a
  program that draws.
- **Not in this repository:** a program that draws, and one that builds solids. The shape,
  with its holes, comes [as data](SPEC.md#2-the-part-as-data), or for a `.part` file from
  [PartUp](docs/reference.md#the-shape-of-a-part-file) if that is installed
  (`pip install ".[partup]"`) and the part is turned, with holes along or across its axis. Else only the
  numbers of a `.part` are read: measures from points work, looking a size up on the shape
  does not, and the message says so. In the other pictures on these pages hatching and
  visible edges were added.
- **Not covered in 0.2:** parts that are not turned (of one that is turned but for a flat or a handle,
  what turns is dimensioned and a warning names the rest), and
  [more](SPEC.md#10-not-implemented-not-covered).

**New in 0.3.6:** where a text of version 0.3 writes a `balloon` itself, a warning names each part that has no position
number on that sheet, and likewise each seam not shown where it writes a `weld`. `without nozzle_2` says that one is left out
on purpose. Nothing is refused that was accepted before.

**New in 0.3.5:** in files of version 0.3 `dim width: overall below in F` is the size of the whole body along a side of a
view. It is measured on the box round the body, which PartUp gives of a `.part`; a program that draws hands it over as
`box`. The ends of such a dimension lie on that box, not on an edge: where its extension lines end is for that program to
find. Where the side runs along none of x, y and z the size is refused.

**New in 0.3.4:** in files of version 0.3 the text names single position numbers and weld symbols, `balloon nozzle_1 in F` and
`weld flange_1.n1 in F`, out of those a program that draws hands over (`extras`). Such a program has to draw
`sheet.balloons` and `sheet.welds`, too: what the text writes is no longer in `sheet.extra` and would be missing. The
heads of a table's columns may have placeholders, as in 0.2; braces there were printed as they stood, and are now refused
where they are no placeholder.

**New in 0.3.3:** in files of version 0.3 a place or a value of one part of an assembly has a name, `nozzle_1.end_b` and
`{nozzle_1.da:g}`, and `extra auto`, `extra none` and `without nozzle_2.angle` say what a program that draws adds by itself.
Such a program hands over the names it can add (`extras`) and adds what `sheet.extra` gives back; until it does, these
lines are refused. A dimension named `nozzle_1.l` is now compared with the value `l` of that part: a drawing that was
accepted may be refused. In all versions a placeholder may reach deeper, `{group.nozzle_1.da:g}`.

**New in 0.3.2:** in files of version 0.3 single holes may be turned into a flat section (`fold`), for parts with holes at
more angles than a bent section can show. A program that draws should refuse a section with `fold` until it can turn the
holes; it would leave them out instead. Whether the body around a hole lets it be turned is for that program to check.

**New in 0.3.1:** in files of version 0.3 a section may bend at an axis (`about`, `to`), and
`nominal(…)` prints the rounded size of a standard and checks it. A `nominal` in the tolerance data of a part, which
0.3.0 passed over there, is now printed and checked as in 0.2: such a drawing may print another number, or be refused
where the part lies outside its tolerance. A program that draws should refuse a section with `about` until it can cut
one; it would draw a plain section instead.

**New in 0.3.0:** views, sections, details and a front view stated by the text, for any part, in files that
begin with `partdim 0.3`; engraved text, a range of roughness, radii and frames as in Partdown. In Python that
is the new module `partdim_views`. Files of 0.2 and 0.1 give what they gave before,
and a `.part` with spherical faces about its axis, a domed cap or a dished end, now has a shape: its
arcs are read, and `dim h` reaches the crown.

**New in 0.2.5:** a stepped `.part` whose shoulder looks down (−z) gets its shape at any height. Before, it was
refused with "do not join" unless that face lay at z = 0. The language is the same.

**New in 0.2.4:** a slanted hole says how far it leans, in `dim hole` and `extra auto`, and `open` lists it.
Only holes that are alike are counted together: four through and four blind ones of ⌀6 are `d` and `d.2`
and no longer `8x`, and a bore on the axis like the holes around it is always one of them. Sizes below 1 mm and
sizes with a tolerance are no longer rounded away (`⌀200.004 ±0.005`), and a warning names a value the
sheet prints rounded. A part with flats, a handle or engraving gets a shape of what turns. A line this release
cannot read is refused with the release's number, which `partdim --version` tells, too. A drawing with such holes
or sizes prints something else than before.

**New in 0.2.3:** a hole says its depth, counterbore and countersink (`6x ⌀6.0x15.0 / ⌀11.0x6.0`) and
its thread (`4x M8`), in `dim hole` and `extra auto`, and `open` lists a depth or sink that is not
said. From a `.part` file come holes across the axis or slanted, and the names of holes:
`bolts = hole(…)` is dimensioned with `dim hole bolts`, without JSON. A drawing that used `dim hole`
or `extra auto` for such a hole prints more than before.

**New in 0.2.2:** a tolerance of a `.part` file stands only at the face it holds for (0.2.1 could print
a fit at another diameter if the names matched), `{material}` and `{bolts.thread}` come from the
part, and inputs PartUp refuses, such as one given twice, are refused here, too.

**New in 0.2.1:** a text at a size looked up by its value (`dim dia da "%%c<> ground"`), tables with
columns, the shape of a `.part` file from PartUp, whole numbers for a count given with `--set`. Files
still begin with `partdim 0.2`, and every file of 0.2.0 stays valid; 0.2.0 refuses the new texts and
columns. The tables in `--json` have two more keys, `columns` and `cells`.

**Changed from 0.1:** a file that says `partdim 0.1` still works and gives the same numbers.
The Python names, the messages and the keys of `--json` are now English and different:
`partdim.read`, `PartError`, `TextError`, `Drawing.dimensions`. The old names are gone.

## Take part

The most useful thing right now is a drawing PartDim cannot describe: a photo or sketch of a
real one, and what is missing. Then the [open questions](docs/open-questions.md), where the
language could still go either way.

```sh
pip install pytest
python -m pytest              # every example in these pages is run, too
python conformance/run.py
```

If `partup` is on the path, the tests also check every Partdown file here with it.

## Related

- [Partdown](https://pzfreo.github.io/partup/partdown-2/) is the text language for solids by
  Anthropic, in which the parts here are written. Versions 2 and 3 are read.
- [PartUp](https://github.com/pzfreo/partup) is an independent open-source program that builds
  Partdown parts as STEP files. PartDim takes the shape of a part from it, if it is there.
- [PartParam](https://github.com/jeanole/partparam) is a separate language for tables, choices
  and rules that feed values into a part; PartDim does not need it.

PartDim is not affiliated with Partdown, PartUp or Anthropic.

## Licence

Apache-2.0, see [`LICENSE`](LICENSE).
