# PartDim 0.2

PartDim is a small text language that says *what* the drawing of a turned part shows:
which sizes, holes, notes and tables. It does not say where a dimension line goes; the
program that draws decides that.

Its task is to bring what the text names onto the drawing, exactly that and at the right place:
dimensions, what is to be said beside them, at a diameter, a hole or a face, and tables. The rules of [section 8](#8-rules) serve that. Whether a drawing is complete is the
author's to decide, not PartDim's.

Views of one's own, sections, and parts that are not turned are the draft
[PartDim 0.3](SPEC-0.3.md), a version of its own beside this one.

This page defines the language. What the tool in this repository does not do is said
where it matters and listed in [section 10](#10-not-implemented-not-covered).

## 1. Scope

| File | Holds |
|---|---|
| the part, e.g. `flange.json` or `bush.part` | values, and the shape as data |
| **the drawing, `flange.dim`** | what a dimensioned 2D drawing of it shows |

- PartDim never computes a new value of the part and never changes its shape.
- It never states a tolerance. A tolerance belongs to the part, not to one of its
  drawings; the dimension that measures the size prints it ([section 7](#7-tolerances)).
- Version 0.2 covers turned parts with holes along the axis, across it or slanted.
  Views: one longitudinal section with the axis horizontal, one end view, enlarged
  details.
- Out of scope: title block, sheet size, scale, hand edits. They belong to
  the sheet around the drawing. A parts list can be written as a table; PartDim does not gather
  it from an assembly.

A host application may keep the same statements inside a text of its own, as a block
`dim { … }`. The block then takes the place of the header line; nothing else changes. The
tool here reads files only.

### 1.1 What Partdown says already

PartDim extends Partdown 2 and 3. What a part can say has no statement here, and a text takes it
from the part, so that no fact has to stand in two places:

| Fact | Stands in the part as | In PartDim |
|---|---|---|
| inputs, their range and unit, computed sizes | `param`, `let` | used by name |
| tolerance of a size | `tolerance n = size(…, fit:)` or `size(…, plus:, minus:)` | printed by the dimension `n` |
| datum, position tolerance | `datum`, `tolerance n = position(…)` | not shown; a warning for the tolerance |
| material | `material "1.4571"` | the value `material`, as in `"{material}"` |
| thread of a hole | `bolts = hole(…, thread: "M8")` | printed by the hole, as in `4x M8`; also the value `bolts.thread` |
| name of holes | `bolts = hole(…)`, `x = cut(…)` | the frames `bolts`, `bolts_1`, `bolts_2`, … |
| designation, process | `designation`, `made by` | not read; what a table or note prints of it comes as a value |
| components and their number | an assembly | not read; a parts list is [written and unchecked](#4-statements) |
| limits of the part | `check` | not read |
| the solid with its radii, chamfers and holes | `sketch`, `extrude`, `hole`, … | not read; the shape is taken off the [built solid](#23-the-shape-of-a-partdown-part) or comes [as data](#2-the-part-as-data) |
| points, dimensions, surfaces, lines, notes and tables of a drawing | – | `point`, `dim`, `finish`, `view`, `mark`, `flow`, `cross`, `note`, `table` |

## 2. The part as data

Lengths in mm, angles in degrees. In a JSON file each input is a key; in Python it is an
argument of `partdim.read`. All may be left out.

| Key | Form |
|---|---|
| `values` | name → number, text, `true`, `false`, `null`; a list or an object of those; or a table, a list of objects with the same keys |
| `points` | name → `[r, z]`: distance from the axis, position along it |
| `frames` | name → `{"origin": [x, y, z], "axis": [x, y, z]}` |
| `profile` | the closed half section **without the holes**: a list of corners `[r, z]` or `[r, z, bulge]` |
| `holes` | a list of `{"origin": …, "axis": …, "steps": [[t0, r0, t1, r1], …], "blind": false, "thread": "M8"}`; the last two may be left out |
| `threads` | a list of objects with `crest` and `root`, both diameters |
| `tolerances` | name → see [section 7](#7-tolerances) |
| `unread` | how many faces of the part `profile` and `holes` do not show: flats, handles, engraving; 0 if left out |

- **Coordinates.** The part turns about z. `r` is √(x² + y²). An angle around the axis
  counts from +x (right) counterclockwise, seen from +z; +y is up.
- **`profile`** runs once around, in either direction, with `r ≥ 0`; the last corner joins
  the first. `bulge` belongs to the piece that begins at its corner: tan(sweep / 4) of an
  arc, positive counterclockwise, 0 for a straight piece.
- **`holes`**: each step is a cylinder or cone of radius `r0` at distance `t0` from `origin`
  along `axis`, to `r1` at `t1`. The hole's diameter is that of its smallest cylinder.
  `blind` says that it ends inside the part, `thread` is the designation of its thread. The axis of a hole is either parallel to the
  part's axis or meets it; one that runs past it is refused. Holes need a `profile`; without
  the key there are none.
- **`frames`**: a frame on the axis stands for the plane face at its z; one on the axis of a
  hole, pointing along it, stands for that hole.
- **`threads`**: a point on the crest or root of a thread counts as on the shape. Other keys
  of a thread are passed over.
- An unknown key, `NaN`, an infinite number, a number above 1e15 (a length above 100 000)
  and deeper nesting are refused.

### 2.1 Without a shape

With values and points alone, every measure taken from points works. A statement that needs
more is an error that names the missing key (D21). What only the shape can check (D10, D09)
is skipped, with one warning.

With a shape that leaves faces out (`unread` above 0) all of it is dimensioned as far as it goes,
with one warning. A point that lies on nothing the shape shows may lie on one of the other faces:
that is a warning too and not D10.

### 2.2 Values from a Partdown part

The command also reads a Partdown 2 or Partdown 3 file, and nothing of it but this:

- `param` with its default and range; another value may be given from outside, inside the range.
  In Partdown 3 the kind may be left out where the default is one number with a unit
  (`param d = 8 mm in 4..12 mm`). A bare lower bound has the unit of the upper: `1..2 cm`;
- `let`, where it is a number: arithmetic, parentheses, the units mm, cm, m, deg, rad, g, kg, in
  Partdown 3 also inch, `pi` and the functions `sin cos tan asin acos atan atan2 sqrt abs min max round floor`;
- `tolerance NAME = size(FEATURE.ROLE, fit: "CLASS")` and
  `tolerance NAME = size(FEATURE.ROLE, plus: LENGTH, minus: LENGTH)`. Where it holds,
  PartUp says ([2.3](#23-the-shape-of-a-partdown-part));
- the text of `material` as the value `material`, and that of `thread:` in `NAME = hole(…)` as
  `NAME.thread`, unless a number of the part has the name.

A `let` that is no such number is unread: using it is an error, and a dimension of its name
is a warning, because it could not be compared. A name given twice, a unit of another kind than the
input (`param x: length = 5 deg`) are refused, and `round` of a half is unread, as in PartUp. Other tolerances are a warning. The part is not
checked. A word in the place of a unit that is none in
the version of the part (`1 inch` in Partdown 2) and a file of more than 500 000 characters are
refused. Masses are in grams.

### 2.3 The shape of a Partdown part

If PartUp is installed, the command has it build a `.part` file for a text of version 0.2 and takes
`profile` and `holes` from the faces of the solid. That needs one solid of planes square to z and of
cylinders, cones, tori and spheres: around z they are the section, beside z, hollow and along z, the holes. A
hollow cylinder or cone whose axis meets z is a hole across or slanted, a plane square to it its
bottom or a shoulder. The section less the holes has to have the volume of the solid; what holes
across the axis take is summed up numerically and may differ by 0.2 %. Where the part has other faces too, they are
counted as `unread` and what turns about z is taken without that comparison; a round face that runs less than
60 % of the way around is one of them. A sphere has its
centre on the axis and runs all the way around; PartUp only counts spheres, so its radius and centre come from its
edge and the normal there, and where it has one edge the volume says on which side of it the sphere lies. Spheres in a
part with other faces are therefore not read. If the faces around z do not join to a section, there is no shape (2.1), and a
warning gives the reason; so does the message of a statement that needs one. `size(…, plus:, minus:)`
is kept from PartUp, which builds no part that has it; no tolerance changes the solid. `threads` are not given.

PartUp does not name the faces of a hole. For each `NAME = hole(…)` or `NAME = cut(…)` that the text
names or that has a `thread:`, PartUp therefore builds the part once more without that statement: the
holes that are gone are those of `NAME`. They get the frames `NAME_1`, `NAME_2`, … counterclockwise
from +x, `NAME` stands for the first, and the thread. That does not work where another statement
needs the feature, or where other holes change without it; the message or a warning says so. A bore
on the axis is a diameter, not such a hole. A `point` of the same name goes first.

## 3. Grammar

The first line is the header. It names the language, as `partdown 3` does in a part, and not the
release of the program: a text that uses something newer is refused at that line, and the command
then says which release it is. After it stands one statement per line. A line continues while
a bracket is open or if it ends in `=` or `,`. `//` outside a string starts a comment.

```ebnf
file       = "partdim" "0.2" { item } ;
item       = statement [ "on" sheet ] [ "when" expr ]
           | "each" name "in" ( expr | expr ".." expr ) "{" { item } "}"
           | "when" expr "{" { item } "}" ;
sheet      = "workshop" | "customer" ;
statement  = short | dim | point | view | mark | finish | flow | cross | note
           | table | row | extra ;

short      = "dim" ( [ "dia" | "hole" ] ref { "," ref } | [ "dia" ] ref string )
             [ "ref" ] [ "in" name ] ;
dim        = "dim" ref ":" measure [ string ] [ "ref" ] [ "in" name ] ;
measure    = ref "to" ref [ "above" | "below" | "left" | "right" ]
           | "dia" ref [ "left" | "right" ]
           | "angle" ref "from" ref "to" ref          (* at a corner *)
           | "angle" ref "to" ref                     (* around the axis *)
           | "angles" "around" ref "," ref { "," ref } [ "from" ref ]
           | "chamfer" ref ;

point      = "point" ref "=" "[" expr "," expr "]" ;              (* [r, z] *)
view       = "view" name "=" "detail" "(" "at" ":" ref "," "dia" ":" expr
             [ "," "scale" ":" expr ] ")" ;
mark       = "mark" "ring" "(" "dia" ":" expr "," "count" ":" expr
             [ "," "start" ":" expr ] ")" ;
finish     = "finish" ref "ra" expr [ string ] [ "in" name ] ;
flow       = "flow" ref "to" ref ;
cross      = "cross" ( "hidden" | "center" ) "at" expr "(" "dia" ":" expr ")" ;
note       = "note" string [ "at" ref [ "in" name ] ] ;
table      = "table" name string [ "columns" string ] ;
row        = "row" name string ;
extra      = "extra" ( "auto" | "none" ) ;

ref        = name [ "#" | "{" expr "}" ] ;
name       = ( letter | "_" ) { letter | digit | "_" } ;
string     = '"' { character | "{" name [ "." name ] [ ":" format ] "}"
                 | "<>" | "%%c" | "%%d" } '"' ;
format     = [ "." ] [ digit ] ( "f" | "g" ) ;

expr       = either [ "if" either "else" expr ] ;
either     = both { "or" both } ;
both       = negation { "and" negation } ;
negation   = "not" negation | comparison ;
comparison = sum { ( "<" | "<=" | ">" | ">=" | "==" | "!=" | "in" | "not" "in" ) sum } ;
sum        = product { ( "+" | "-" ) product } ;
product    = factor { ( "*" | "/" ) factor } ;
factor     = "-" factor | base { "." name | "[" select "]" } ;
base       = number | text | "true" | "false" | "none" | name
           | function "(" [ expr { "," expr } | loop ] ")"
           | "[" [ expr { "," expr } | loop ] "]" | "(" expr ")" ;
loop       = expr "for" name "in" expr [ "if" expr ] ;
select     = expr | [ expr ] ":" [ expr ]             (* one entry, some *)
           | name ":" expr { "," name ":" expr } ;    (* the rows that match *)
function   = "sin" | "cos" | "tan" | "atan" | "sqrt" | "abs" | "min" | "max"
           | "round" | "floor" | "first" | "len" | "sum" | "any" | "all"
           | "join" | "number" ;
text       = '"' { character } '"' ;
```

`letter` is `a`–`z`, `A`–`Z`. A `name` in an expression is a value of the part. Angles are in
degrees. `a < b < c` compares both pairs. `round(x, n)` keeps n decimals, `first(…)` is the
first argument that is not `none`, `join(", ", list)` a text, `number("12")` a number or
`none`. `rows.nr` is a column as a list, `rows[nr: 2]` the rows whose `nr` is 2.

**Repeating.** `each r in rows { … }` runs its statements once per row or entry, `each i in
1..4` once per number. Inside, `tap_#` is the name with the number of the turn: the row's
`nr` if it has one, the number itself, else 1, 2, 3 …. `tap_{r.nr + 1}` computes one. Outside
of `each`, `tap_#` in a `dim` stands for all frames `tap_1`, `tap_2`, … in order.

**Order.** A point, a table and a detail stand above the statements that use them. The order
has no other meaning.

**`when`.** A statement that does not apply still has to be written correctly, but the points
and values it names need not exist.

## 4. Statements

**`point A = [r, z]`** names a place in the half section. Points and frames are used alike.

**`dim l, c`** dimensions the lengths whose value is `l` and `c`; **`dim dia d, k`** the
diameters: a hole, a turned surface, a pitch circle or the end of a cone. The value is looked
up on the shape; if it is not there, that is an error (D15). A length found twice, such as the
depth of a recess on both sides, is shown twice, the second as `c.2`. Equal holes are shown
once, with their count; holes that differ in depth, sinks, thread or lean are not equal and stand
apart, as `d`, `d.2`. A bore on the axis that is like them counts as one. `dim dia` prints the
diameter alone.

**`dim hole f`** gives everything about the hole at frame `f`: `f.d`, its diameter with the
count of equal holes; `f.circle`, its pitch circle, or `f.position`, where its axis leaves the
shape, from the nearer end face; `f.lean`, for a slanted hole its angle against the plane square
to the axis; `f.pitch`, the angle to the next one, if three or more are
evenly spaced.

`f.d` says all of the hole beside its diameter: `4x ⌀6.0x15.0 / ⌀11.0x6.0` is a blind hole 15 deep with
a counterbore 6 deep, `⌀11.0x90°` a countersink. Depths count from the mouth, that of a blind hole to
the end of its cylinder, without the tip of the drill. With a thread the designation stands first:
`4x M8`, blind `4x M8 / ⌀6.8x12.0`, where the depth is that of the drilled hole; how long the thread
is, no data says. A through hole has no depth.

**`dim n: A to B`** is the distance along the axis. With `left` or `right` it is the distance
across the axis, |r(A) − r(B)|, also without a side if one of them is a hole along the axis.

**`dim n: dia A`** is 2·r(A), or the diameter of the hole at frame A with the count
of all that are equal, on whatever circle.

**`dim n: angle P from Q to R`** is the angle at P, at most 180°.

**`dim n: angle f to g`** is the angle around the axis between two frames, as the end view
shows it, at most 180°. `up`, `down`, `left`, `right` are directions, too. If the part has a
value `n` that is the other way around, that one is shown.

**`dim n: angles around f, g, …`** is a chain once around, counterclockwise from the first:
`n.1`, `n.2`, …. Equal directions count once. The last angle closes the circle and stands in
parentheses; between two directions only one angle is shown, as `n`. `from up` adds `n.from`,
where the first one lies, unless one of them lies there.

**`dim n: chamfer A`** is the bevelled edge at A, printed `1.0x45°`: its length along the axis
and the angle to the axis.

**A string after a measure**, or after one size as in `dim dia d "%%c<> ground"`, is printed in
place of the number, of ⌀ and of the count of equal holes. `<>` in it stands for the
number.

**`ref`** marks an auxiliary dimension. It is printed in parentheses.

**`view Z = detail(at: P, dia: 8)`** draws the circle around P enlarged. Without `scale` the
drawing program chooses one. A length, an angle, `finish` or `note … at` with `in Z` stands
there and lies inside the circle.

**`finish A ra 3.2 "both sides"`** puts a surface symbol at A.

**`mark ring(dia: k, count: 8, start: 22.5)`** draws short ticks on a circle of the end view,
e.g. where the bolts of a flange sit.

**`flow a to b`** is the direction of flow along the axis. **`cross`** draws a line of length
`dia` across the axis, dashed or dash-dotted.

**`note "…"`** adds a line under the drawing, **`note "…" at A`** a text with a leader. In a
string `{name}` inserts a value, `{r.tag}` one of a row or of an object, also of one
inside it (`{g.m.tag}`), `{name:g}` a number without trailing zeros, `{name:.1f}` one with one decimal; `%%c` is ⌀ and `%%d` is °.

**`table marking "Marking|on the rim"`** adds a framed table, `|` parting title and subtitle.
**`row marking "DN {dn}"`** is its next line. With **`table parts "Parts list" columns
"Pos|Qty|Part"`** the table has columns, and `|` parts the cells of its rows. Each row fills all
of them, an empty cell included (D25). What stands in a row is not checked against anything:
neither a number nor whether a list is complete. A `|` that comes with a value parts nothing.
What an order says and the shape does not (material, serial number) comes as further values.

**`extra auto`** lets every size be added that the shape still leaves open; `extra none`, the
default, adds nothing ([section 5](#5-named-and-added-dimensions)).

**`on workshop`**, **`on customer`** limits a statement to one sheet. Without it, it holds for
both. The same name may stand once on each. `point` and `flow` take no sheet.

## 5. Named and added dimensions

1. Every dimension the text names is on its sheet. A drawing program never drops one for lack
   of room (D16).
2. `extra auto` adds what is still open. An added dimension never repeats a named one and never
   closes a chain. Added ones are named `auto.d1`, `auto.l1`, `auto.chamfer1`, `auto.r1`,
   `auto.hole1`, `auto.circle1`, `auto.position1`, `auto.lean1`, `auto.pitch1`, `auto.angle1`.
3. Sizes nothing determines are listed as `open`, not printed on the sheet. That is a hint, not a
   check that the drawing is complete: how long a thread is, is not in it. Where a dimension
   gives a hole only its diameter, its depth and sinks are listed as `hole_depth` and `sink` and not added.
4. The same text and data always give the same dimensions.

What is added, in this order: each turned diameter once, the overall length, chamfers up to
3 mm (or 3 % of the part), the radii of arcs, steps from the nearer end face, the ends of
cones, then for the holes diameter with depth, sinks and thread (holes that differ in them are not equal), pitch circle or position, lean, pitch, and the angles between
single ones, the largest gap left out.

**How it is decided.** Unknown are the positions z and radii r of the profile's corners and the
centres and radii of its arcs; one z is held, r = 0 is known. Every dimension without `ref` is
one equation: a length z_B − z_A = v, a diameter 2·r_A = v, an angle linear in small changes of
its three points. A dimension is added only if it raises the rank. An unknown that is not in the
row space at the end is open.

Two sizes that are equal by coincidence for one set of values look like one. Look at several.

## 6. Result

`partdim FILE --json` prints one object; `partdim.read` returns the same as attributes.

| Key | Holds |
|---|---|
| `dimensions` | the named ones, in the order of the text |
| `added` | sheet → dimensions from `extra auto`; empty without a profile |
| `open` | sheet → list of `{"kind", "value"}`; `null` without a profile |
| `lines` | `kind` (`hidden`, `center`), `z`, `dia`, `sheet` |
| `notes` | `text`, `at` (`[r, z]` or `null`), `name`, `detail`, `sheet` |
| `finishes` | `ra`, `text`, `at`, `name`, `detail`, `sheet` |
| `details` | `name`, `at`, `dia`, `scale` or `null`, `sheet` |
| `marks` | `dia`, `count`, `start`, `sheet` |
| `tables` | `name`, `head` (title, subtitle), `columns` (their heads, empty without columns), `rows` of `text`, `cells` (one per column, else the text), `sheet`; `sheet` |
| `flow` | 1 towards +z, −1 towards −z, or `null` |
| `extra` | sheet → whether `extra auto` holds |
| `warnings` | texts |

`sheet` is `workshop`, `customer` or `null` for both. Every dimension has `name`, `kind`,
`value`, `printed` (without the tolerance), `text` (the string of the statement), `side`,
`sheet`, `ref`, `detail` and `tolerance` (or `null`). Beside these:

| `kind` | Keys |
|---|---|
| `length`, `across` | `points`, the two ends by z or by r; `holes`, the index of the hole each stands for, or `null` |
| `diameter` | `points`, one |
| `angle` | `points`: the corner and its two legs; `hole` where it is the lean of one |
| `around` | `from`, the direction it starts at, counterclockwise; `chain`, the name of its chain |
| `hole` | `hole`, the index of one of them; `count`; from `dim hole` and `extra auto`, where the hole has it, `thread`, `depth` and `sinks`, a list of `{"diameter", "depth"}` or `{"diameter", "angle"}` from the mouth inwards |
| `pitch_circle` | `hole` |
| `chamfer` | `points`, `angle`, `count` |
| `radius` | `points`, `bulge`; only added |

One decimal is printed, two where a size is fixed to the hundredth (1.25), below 1 two digits
that count (0.16, 0.025). Beside a tolerance as many stand there as its deviations have, beside a
fit up to three, without zeros at the end. Any other size is rounded to one. Where that prints a
number more than 0.01 off the value the dimension is named like, a warning says so;
`"{l:g}"` prints the value whole. Other tools refer to a dimension by its name, so a name is a contract.

### 6.1 For a host application

What stands here is kept from version to version; other names in the modules are not.

- **`partdim.read(text, values, points, tolerances, frames=, profile=, holes=, threads=, unread=)`**
  gives a `Drawing` with the keys above as attributes, and beside them `shape`, `points` (name →
  `(r, z)`), `at_shape`, the finishes and the notes with a place in the order of the text, and
  `work`, how much of the 600 000 units of D22 the text has taken: a host that
  limits what it computes itself adds it. A host that keeps the statements in a block of its own
  puts the header line in place of the block's head and leaves the lines where they are, so that
  every message names the right one.
- **Tables of a host.** A list of rows with an attribute `columns` stays a table when it is
  empty; `partdim.Table(rows, columns)` is one.
- **`partdim.Shape(frames, profile, holes, threads, unread)`**, also `Drawing.shape`, answers what a
  drawing asks. `corners` are `(r, z, bulge)` counterclockwise, `edges` `(from, to, bulge)`,
  `cylinders` `(r, z0, z1, inside)`, `planes` `(z, r0, r1)`, `ends` the lowest and highest z.
  `frames` are `Frame`s by name, `holes` are `Hole`s with `origin`, `axis`, `steps`, `blind`, `axial`, `diameter`; they are moved
  so that t counts from z = 0 or from the axis of the part outwards. `groups` are `Group`s of
  equal holes with `axial`, `place` (radius or z), `slope`, `diameter`, `steps`, `blind`, `holes`
  (their indices by angle), `angles`, `even`, `bore()` and `like(other)`: `bore` tells `thread`, `depth` and `sinks` as in the table above. `alike(group)` is how many holes are like it, `centre_bore(group)` the steps of such a bore on the axis. `group(i)`, `hole_at(origin,
  axis)`, `hole_of(frame)`, `name_of(i)`, `mouth(i)`, `locate(frame)`, `direction(frame)`,
  `face(point, cylinder)` and `chamfers()` look something up.
- **`partdim.lookup(shape, value, diameter=False)`** gives the dimensions `dim NAME` or
  `dim dia NAME` would enter for a value, without a name; empty where the shape lacks the size.
- **`partdim.centre(from, to, bulge)`** is the centre and radius of an arc, **`on_sheet(entries,
  sheet)`** what stands on a sheet, **`decimals(value, tolerance)`** how many are printed. `RELEASE` is that of the modules, `SHEETS`,
  `STATEMENTS` and `VERSIONS` are those of the language, `EQUAL` (mm) is how close two
  lengths must be to count as one, `SMALLEST` the least a dimension measures.
- **Messages.** A refusal (`PartError`; `TextError` where the text is wrong) has `rule`, `line`,
  `message`, and `code` with `params`. A warning is a string with `code` and `params`, a `Message`.
  `partdim.MESSAGES` maps each code to its words. For another language give a table with the same
  codes to `partdim.say(error, table)`; a code it lacks is said in English. The codes and the
  names of their params are kept, the words are not.

## 7. Tolerances

| Data | Printed |
|---|---|
| `{"fit": "H7"}` | H7 |
| `{"plus": 0.2, "minus": 0.2}` | ±0.2 |
| `{"plus": 0, "minus": 0.1}` | +0/−0.1 |

`plus` is added, `minus` subtracted; if both limits lie above the size, `minus` is negative.

A tolerance may say where it holds: `"size": P` for the diameter at P, `"distance": [P, Q]` for
the length between two faces, each P a name or `[r, z]`. That needs the profile. `"nominal": 27`
beside `plus` and `minus` is the size to print where the shape is built elsewhere inside the
tolerance. A fit needs a diameter.

A dimension prints the tolerance of its own name, ignoring case; where the part has both `d` and
`D`, each has its own. If there is none and it has no string, it prints the one that holds for
the same faces, whatever its name; so does an added one, but as that may find no room, the
tolerance still counts as not shown. For a `.part` file PartUp says for which face a tolerance
holds. `"hole": 8` stands for the diameter of a hole beside the axis; only the dimension of the
same name prints it, and only if it stands for one hole. If a value of the part has the name of a
tolerance and another size than its face, that is an error (D01). Where PartUp finds no face,
such as for a pattern of holes or a revolved face, the name alone counts, and a warning says so.
A tolerance that no dimension shows is a warning; so is a fit for a bore on an outside face, or
the reverse.

## 8. Rules

The id stands behind every message, as in `line 8: the dimension "l" measures 29, the value is
30 [D01]`, and in `rule` of the exception.

| Id | Rule | Checked here |
|---|---|---|
| D01 | A dimension named like a value, ignoring case, measures it, to 0.01 (more at an angle with short legs). A value that is no finite number is an error. Where names differ only by case, the exact one counts | yes |
| D02 | Every name used exists: value, point, frame, hole, detail, table, column | yes |
| D03 | Every statement, and the header, matches the grammar | yes |
| D04 | The text holds only statements of its version | yes |
| D05 | No text meets another text, the outline, the axis or a foreign dimension line | drawing |
| D06 | Each point, table and detail occurs once, and each dimension once per sheet, ignoring case | yes |
| D07 | A measure is not zero, and the legs of an angle do not lie on one line | yes |
| D08 | No size is fixed twice: no closed chain without a `ref` | no; added dimensions never do |
| D09 | Every size of the shape is determined | listed as `open` |
| D10 | Every measured point lies on the shape | yes |
| D11 | A string does not hide a number that contradicts it | no |
| D12 | A size fixed to the hundredth is printed with two decimals, and none finer than its tolerance is cut off | yes |
| D13 | Names are ASCII | yes, as D03 |
| D14 | A placeholder in a string is well formed and fits its value | yes |
| D15 | A named size exists on the shape | yes |
| D16 | Every named dimension is on the sheet | drawing |
| D17 | No two dimensions can be read as one | drawing |
| D18 | One size has one tolerance | yes |
| D19 | What stands in a detail lies in its circle | yes |
| D20 | A dimension and a tolerance of one name measure the same, and the size lies inside | yes |
| D21 | The data a statement needs is given | yes |
| D22 | The text keeps to the limits below | yes |
| D23 | An expression can be computed, and its value fits its place | yes |
| D24 | The part data is as section 2 says | yes |
| D25 | A row has a cell for every column of its table | yes |

"Drawing" means that only a program that draws can tell; D05 and D17 depend on the values, so it
should look at several. In 0.2 a point counts as on the shape for a length if a corner has its z,
and for a diameter if a corner has its r: a length may end beyond a chamfered corner.

**Limits.** 600 lines, 120 dimensions, 100 notes, 40 finishes and notes with a place, 100 lines,
12 details, 12 marks, 200 rows, 20 columns of a table, 200 turns of a count, blocks 20 deep, 500 corners, 200 holes, 500
frames. All work is counted, not timed, so a text is refused everywhere or nowhere.

## 9. Drawing

For a program that draws. None of this is in this repository.

1. Lengths of one side are sorted by value; each goes into the innermost row in which neither
   its line nor its text meets another. Chained lengths share a row. A side that is not stated
   is the program's to choose.
2. Two dimensions on one row may touch at their ends and never overlap. No extension line ends
   on a dimension line it does not belong to.
3. The section shows one hole of each kind, turned into the plane. Its angle is read in the end
   view, which is drawn only for a part with holes.
4. A part with a bore is drawn as a full section: cut faces hatched, behind them the visible
   edges. A solid part is drawn from outside.
5. Threads need no statement. They are drawn after ISO 6410-1.
6. Added dimensions come last. They never move or crowd a named one and are left out where there
   is no room.

The standards these rules lean on were not at hand; check each against its current text.

| Topic | Standard |
|---|---|
| Auxiliary dimensions in parentheses, equal features as `n x`, each size once | ISO 129-1 |
| Features turned into the section plane | ISO 128-3 |
| Threads | ISO 6410-1 |
| Surface symbols | ISO 21920-1, formerly ISO 1302 |

## 10. Not implemented, not covered

- **Not in this tool:** drawing, and so D05, D16 and D17; building a solid or finding holes in
  one, which is why they come as data or from PartUp; D08 and D11.
- **Not in the language:** parts that are not turned, holes that run past the axis, spheres beside the axis, hexagons,
  weld symbols, form and position tolerances, sections along another plane, a named measure of
  a radius (the added one exists), assemblies.

## 11. Version 0.1

A file that begins with `partdim 0.1` is read as before and gives the same numbers. It has
`point`, `dim`, `cross` and `note`, each perhaps with `when`; a length states `above` or `below`
and a diameter `left` or `right`. Everything else is refused in it (D04, D03). The shape is not
looked at, also if it is given.

## 12. Conformance

`conformance/*.dim` are complete files; the part of each stands in `conformance/parts/`. The
comment lines at the top say what must happen: accepted with these dimensions, or refused by
this rule.

```
// expect: ok | error D01 | finding D05
// rule: what the case is about
// part: ring.part
// set: l=35 b=4
// shows: l | length | 35 | 35.0
```

`python conformance/run.py` runs them and explains all keys at its top. Marked and counted
apart are cases with `needs: drawing`, described for programs that draw, and `status: planned`,
rules no interpreter has to meet yet. `--with MODULE` runs them against another
implementation.
