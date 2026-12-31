# PartDim 0.2, draft

**Not implemented in this repository.** `SPEC.md` (0.1) is what `partdim` here reads.
This page is the next version as one host already runs it; it is meant to be argued with.
"[today]" and "Checked: yes" below mean that host, not the tool of this repository.

Two differences to 0.1 decide the rest. That host keeps the drawing in a block
`dim { … }` behind the part. In a file of its own the same statements follow the header
`partdim 0.2`; nothing in them depends on where they stand. And holes are measured on
the **built body**.

**What the tool in this repository cannot do without the body.** It reads text and
numbers, no solid. So it cannot

- find a hole, count equal ones, or draw or measure them (`dim hole`, `angles around`);
- look up a value on the shape (`dim dia d4, d1`), or say that it is not there (D15);
- check that a point lies on the shape (D10) or which sizes stay open (D09, `extra`);
- check that a dimension and a tolerance mean the same faces;
- place anything: rows, details, the must rule (§6).

It could read the grammar, measure points it is given, and hold the angles of a chain
against each other if a host hands it `holes` and `profile` as data (§2). Until then it
refuses a file that says `partdim 0.2` and says why.

PartDim is a small text language that says *what* a drawing of a part
must show: which sizes, holes and notes. It does not say where a dimension line goes;
the renderer decides that.

Marks used below: **[today]** is implemented in the current interpreter and covered by
a case in `conformance/`. **[proposed]** is not implemented; its syntax may change.

## 1. Scope

A part text has these layers. Each knows only the ones before it.

| Layer | Block | Turns | Into |
|---|---|---|---|
| PartParam | `param { … }` | inputs | values |
| Shape | `shape { … }` | values | a body, with its tolerances and what it is made from |
| **PartDim** | `dim { … }` | values and body | an annotated 2D drawing |

Checks that hold for every such part (`check { … }`) and the block behind the part that
works out one part's inputs from tables (`build { … }`) are PartParam; PartDim never sees them.

- PartDim never computes a new value and never changes the shape. A size that is
  missing belongs in `param`, an edge that is missing in `shape`.
- PartDim never states a tolerance. It belongs to the part, not to one of its drawings;
  the dimension that measures the size prints it (§5).
- Out of scope: title block, sheet size, scale selection, parts list, hand edits.
  They belong to the sheet around the drawing.
- Version 0.2 covers turned parts with holes: along the axis (also on pitch circles),
  across it or slanted, stepped, countersunk or blind. Views: one longitudinal
  section with the axis horizontal, one end view, enlarged details.

## 2. Interface

What PartDim receives. Lengths in mm, angles in degrees.

| Input | Form |
|---|---|
| `values` | name → number, text, boolean, `none`, table row |
| `profile` | closed half section without the holes, list of `(r, z, bulge)`, `r ≥ 0`, `z` along the axis, bulge = tan(sweep / 4) |
| `holes` | per hole: a point on its axis, the axis outward, steps `(t0, r0, t1, r1)` along it, bottom (through, flat, cone) |
| `frames` | name → origin and axis, as placed in the shape |
| `points` | name → `(r, z)`, named in the shape |
| `threads` | per end: inside/outside, `z`, direction, `depth`, `crest`, `root`, `taper`, `limit`, designation |
| `tolerances` | name, kind (diameter or length), value, the faces it holds for, and a fit class, `±a` or upper and lower deviation |

**Where the geometry comes from.** `profile` and `holes` are read off the built body, not
off the text: a hole may be written as `hole`, as a cut circle, as a pattern or as a
swept cut, and each looks the same afterwards. A form written as a plain half section
needs no kernel; it gives a profile and no holes. So an interpreter without a CAD
kernel can do everything here except holes, and anything about a shape whose text it
cannot read as a half section. It must say so instead of drawing without them.

What PartDim returns: the list of measures (name, kind, points, value, printed text,
sheet), what was added automatically (§6), which sizes stay open, and a drawing in which
every annotation carries its name. Other tools refer to annotations by that name, so a
name is a contract: renaming a dimension is a breaking change of the part text.

## 3. Grammar

One statement per line. A line continues while a bracket is open or if it ends in `=`
or `,`. `//` outside a string starts a comment.

```ebnf
block      = "dim" "{" { item } "}" ;
item       = statement [ "on" sheet ] [ "when" expr ]
           | "each" name "in" expr "{" { item } "}"
           | "when" expr "{" { item } "}" ;
sheet      = "werkstatt" | "kunde" ;                 (* workshop, customer *)
statement  = short | dim | point | view | mark | finish | flow | cross | note
           | table | row | extra ;

short      = "dim" [ "dia" | "hole" ] name { "," name } [ "ref" ] [ "in" name ] ;
dim        = "dim" name ":" measure [ side ] [ string ] [ "ref" ] [ "in" name ] ;
measure    = name "to" name                          (* length *)
           | "dia" name
           | "angle" name "from" name "to" name      (* at a vertex *)
           | "angle" name "to" name                  (* between two holes *)
           | "angles" "around" name "," name { "," name } [ "from" direction ]
           | "chamfer" name ;
side       = "above" | "below" | "left" | "right" ;
direction  = "up" | "down" | "left" | "right" ;

point      = "point" name "=" "[" expr "," expr "]" ;                 (* [r, z] *)
view       = "view" name "=" "detail" "(" "at" ":" name "," "dia" ":" expr
             [ "," "scale" ":" expr ] ")" ;
mark       = "mark" "ring" "(" "dia" ":" expr "," "count" ":" expr
             [ "," "start" ":" expr ] ")" ;
finish     = "finish" name "ra" expr [ string ] [ "in" name ] ;
flow       = "flow" name "to" name ;
cross      = "cross" ( "hidden" | "center" ) "at" expr "(" "dia" ":" expr ")" ;
note       = "note" string [ "at" name [ "in" name ] ] ;
table      = "table" name string ;                   (* "title|subtitle" *)
row        = "row" name string ;                     (* its next line *)
extra      = "extra" ( "auto" | "none" ) ;

name       = letter { letter | digit | "_" } [ "#" ] ;
string     = '"' { character | "{" expr [ ":" format ] "}" | "<>" | "%%c" } '"' ;
format     = [ "." ] [ digit ] ( "f" | "g" ) ;
expr       = (* PartParam's expressions *) ;
```

Inside `each`, `tap_#` is the frame of the current row (`tap_1`, `tap_2`, …). Outside, it
stands for all of them in order: `dim holes: angles around tap_#`. The order of
statements has no other meaning.

## 4. Statements

All **[today]** unless marked.

**`dim l, c`** dimensions the lengths whose value is `l` and `c`, **`dim dia d4, d1`** the
diameters: a turned face, a hole (`8x ⌀18`) or a pitch circle. The value is looked up on
the shape. If it occurs there twice (both sides of a symmetric part) both are shown;
if it does not occur, that is an error. **`dim hole f`** takes everything about the hole
whose axis carries frame `f`: diameter with count, position or pitch circle, pitch angle.

**`dim n: A to B`** is the axial distance between two points or frames; `left` or `right`
measures across the axis. **`dim n: dia A`** is 2·r(A) or the diameter of the hole at
frame A. **`dim n: angle P from Q to R`** is the angle at P, at most 180°. **`angle f to
g`** is the angle between two holes in the end view. A side is optional.

**`dim n: angles around f, g, … from up`** is a chain once around the end view: from each
hole to the next, holes at the same angle once, the closing angle in parentheses. The
angles are positive and add up to 360°. `from up` adds the position of the first hole
from 12 o'clock unless it is 0. Nominal input such as "middle and spread" stays in
`param`; the drawing shows what is drilled.

**`dim n: chamfer A`** prints `0.5x45°` for the chamfer at A.

**String after a measure** replaces the printed text; `<>` in it stands for the measured
value. [proposed] A string without `<>` is only allowed for a thread designation (D11).

**`ref`** marks an auxiliary dimension, printed in parentheses.

**`view Z = detail(at: P, dia: 8)`** draws the circle around P enlarged, with its letter in
the section. `scale` is chosen by the renderer if it is not given. A measure, `finish`
or `note … at` with `in Z` stands there and must lie inside the circle.

**`finish A ra 3.2 "both sides"`** puts a surface symbol on the edge at A. **`mark ring`**
draws short ticks on a circle, e.g. where the flange's bolts sit. **`flow a to b`** turns
the section so that the flow runs left to right and draws its arrow. **`cross`** adds a
line across the axis. **`note "…"`** adds a line under the drawing, **`note "…" at A`** a
text with a leader.

**`table marking "Marking|engraved on the rim"`** puts a framed table under the drawing,
**`row marking "DN {dn}"`** its next line; the notes move beside it. A row before its table,
or a second table of the same name on one sheet, is an error. What the order says and the
shape does not (material, tag, serial number) is the renderer's to provide; stutzi names it
`auftrag.material`, `auftrag.tag_nr`, `auftrag.sn`, empty while unknown.

**`on werkstatt`**, **`on kunde`** limits a statement to one sheet; without it, it holds for
both. The same name may stand once per sheet.

## 5. Tolerances

They stand in the shape layer, in Partdown's spelling:

```
tolerance d    = size(bore.wall, fit: "H7")
tolerance d1   = size(A, plus: 0, minus: 0.1)
tolerance l    = distance(A, B, plus: 0.2, minus: 0.2)
tolerance tap  = distance(tap_1, face, nominal: 27, plus: 0, minus: 0.5)
```

`plus` is added, `minus` subtracted: +0/−0.1 above. If both limits lie above the nominal
size, `minus` is negative. `nominal` states the nominal size where the body is built
elsewhere inside the tolerance.

One record feeds the drawing, the 3D view and STEP. The dimension that measures the same
faces prints it, on each sheet that shows it, whatever its name. Two different
tolerances on one size are an error; a tolerance no dimension shows is a warning.

Unmodified Partdown (`partup`, checked with the version the interpreter pins) accepts of
this: `size(…, fit:)` on the wall of a named hole or on the round side of an extruded
circle. It rejects `plus`/`minus`, `size` on a revolved face or a named point, and
`distance` ("not yet supported", "unsupported PMI declaration"). It has no `point A =
[…]`. An interpreter therefore takes these lines out before it hands the shape on.

## 6. What is shown: must and extra

1. **Must.** Every measure the block names is on the sheet. It is never dropped for lack
   of room: next row, other side, smaller scale. If it cannot be placed, the sheet is
   refused or visibly marked as incomplete, naming the measure.
2. **Extra.** `extra auto` lets the renderer add what the shape still leaves open; `extra
   none` adds nothing. A block that says neither means `extra none`. A part without any
   `dim` block is dimensioned automatically, and the interpreter says so.
3. Extras come after all named measures are placed. They never move, crowd or repeat one,
   never close a chain, and are left out silently where there is no room. The
   interpreter lists them, each with the statement that would name it, if there is one.
4. With `extra none` the interpreter still lists the sizes nothing determines, as a hint
   for the author, not on the sheet.
5. The same text and inputs always give the same set of measures.

Automatic dimensioning knows these rules and no others: every diameter once, step
lengths from one base face, the overall length, per hole its diameter, position and
direction, equal holes once with their count, a pitch circle with its pitch angle and the
angle of its first hole, chamfers up to 5 mm as `c x 45°`. It cannot know which of two
equivalent chains the workshop measures, which size is functional, what a note says or
how rough a face must be.

## 7. Layout

1. Lengths of one side are sorted by value; each goes into the innermost row in which
   neither its line nor its text meets another. Chained lengths share a row.
2. Two dimensions on one row, straight or around, may touch at their ends and never
   overlap. No extension line ends on a dimension line it does not belong to.
3. The section shows one hole per kind, turned into the plane; its angle and its instance
   are read in the end view. What is written at it holds for all of its kind (side,
   diameter, position), never one instance's number.
4. The end view is drawn only for a part with holes. The angles of a chain stand on one
   radius; a number too wide for its arc stands outside close to it.
5. A part with a bore is drawn as a full section: the cut faces hatched, behind them the
   visible edges at end faces, shoulders and hole mouths. A solid part is drawn from
   outside, unhatched. The text states neither edges nor hatching.
6. Threads need no statement. They are drawn after ISO 6410-1.
7. One decimal is printed, two where the value needs them.

## 8. Constraints

A text is valid if, for every permitted input, it satisfies all of these. Messages of
today are quoted as they are.

| Id | Rule | Checked | Message |
|---|---|---|---|
| D01 | A dimension named like a value measures that value (±0.01, more at an angle with very short legs); a value that is no finite number, such as the text `"30"`, is an error | yes | `das Maß „l“ misst 29, der Wert ist 30` |
| D02 | Every point or frame used exists | yes, active statements only | `kein Punkt „Q“ und kein Rahmen der Form` |
| D03 | Every statement matches the grammar | yes | `… ist nicht zu lesen` |
| D04 | `dim` holds only PartDim statements | yes | `„let“ gehört in den Block param { … }` |
| D05 | No text meets another text, the outline, the axis or a foreign dimension line | run over all choices | `„d“ trifft „linie da“` |
| D06 | Among active statements each point and, per sheet, each dimension name occurs once, ignoring case | yes | `das Maß „l“ gibt es schon` |
| D07 | A measure is not degenerate: length and diameter > 0, legs of an angle not collinear | yes | `das Maß „w“ misst nichts` |
| D08 | No size is fixed twice: no closed chain without a `ref` | extras only | – |
| D09 | Every size of the shape is fixed by a dimension or a thread designation | hint | `z = 12` |
| D10 | Every measured point lies on the shape | yes | `„Q“ [7, 12] liegt nicht auf der Form` |
| D11 | A replacing text does not hide the value | no | – |
| D12 | The printed number equals the value to 0.01 | yes | – |
| D13 | Names are ASCII | yes | – |
| D14 | A placeholder in a string is well formed | yes | – |
| D15 | A named size exists on the shape | yes | `einen Ø l = 40 hat die Form nicht` |
| D16 | Every named measure is on the sheet (§6) | on every sheet | `das Maß „l“ fehlt` |
| D17 | No two dimensions can be read as one (§7, 2) | run over all choices | `„a“ liest man mit „b“ zusammen` |
| D18 | One size has one tolerance | yes | `„b“ und „a“ tolerieren dasselbe Maß verschieden` |

D05, D16 and D17 are findings per choice of inputs, D09 a hint, the rest errors.

### 8.1 Deciding D08 and D09

Take as unknowns the axial positions zᵢ and radii rⱼ of the profile's corners, plus
each thread's depth. Equal coordinates are one unknown; r = 0 is known; one zᵢ is held.
Every dimension without `ref` is one equation: a length z_B − z_A = v, a diameter
2·r_A = v, an angle linear in small changes of its three points.

Add them in the order of the text. If the rank does not grow, the dimension violates
D08; an extra is then not added. At the end, an unknown whose unit vector is not in the
row space violates D09. For holes, each kind needs its diameter, its position and, on a
circle or across the axis, its angle.

Limit: two sizes that are equal by coincidence for one input look like one. Run the
check over several inputs and report a violation if any of them shows it.

## 9. Relation to standards

Only the rules PartDim relies on. The standards themselves were not at hand for this
draft; verify every line against the current text before a release.

| Topic | Standard | Confidence |
|---|---|---|
| Auxiliary dimensions in parentheses, without tolerance | ISO 129-1 | high |
| Each size indicated once, no closed chain | ISO 129-1, general practice | medium: wording to be checked |
| Equal features as `n x`, pitch circle and pitch angle | ISO 129-1 | medium |
| Thread: crest thick, root thin, limit of full thread thick; end view about ¾ circle | ISO 6410-1 | high |
| Features turned into the section plane | ISO 128-3 | medium |
| General tolerances for lengths and angles, classes f, m, c, v | ISO 2768-1 | high |
| Surface texture symbols: ISO 1302 replaced by ISO 21920-1 | – | medium |
| Decimal comma on drawings (today a point is printed) | ISO 129-1 | low |

## 10. Not covered

Parts that are not turned, hexagons, edge fillets at a hole, weld and
form-tolerance symbols, sections along another plane, `radius` as a named measure of an
arc (the automatic one exists), a third kind of cross hole that falls on the other two in
the section, and assemblies.

## 11. Conformance

`conformance/*.part` are complete part texts. The comment lines at the top say what must
happen:

```
// expect: ok | error <id> | finding <id> | hint <id>
// status: today | proposed
// message: …          part of the message
// needs: body         the case has holes: it needs a kernel (§2)
// today: accepted | rejected | crash <type>     (only for proposed)
```

`check.py <interpreter directory>` runs them all; `--no-body` leaves out the cases that need
one. For a proposed case it verifies that the interpreter still behaves as `today` says;
when the rule is implemented the case fails there and its header is changed to
`status: today`.
