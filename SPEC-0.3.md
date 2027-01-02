# PartDim 0.3 (draft)

[0.2](SPEC.md) dimensions a turned part in a fixed set of views. 0.3 says **which views
a drawing has**, where their details and sections lie, and what is dimensioned
in each, for any part, turned or not. Expressions, blocks (`when`, `each`) and placeholders are
those of 0.2. A file that begins with `partdim 0.2` stays one and is read as before; `dim NAME`,
`chamfer` and the list of open sizes are only in 0.2 so far; `extra auto` has [another meaning](#what-the-program-adds).

This is a draft: a later release may change it. Complete files are
[`bracket.dim`](examples/views/bracket.dim), [`bush.dim`](examples/views/bush.dim) and, with a bent section,
[`taps.dim`](examples/views/taps.dim).

The views are projected from the part's solid by the program that draws. A text never draws a
contour; it names places on one.

## Views

```
partdim 0.3
front from left up y

view F = look(from: front)
view L = look(from: left, beside: F)
view A = section(from: right, through: O, mark: F)
view Z = detail(of: A, at: K, d: 8, scale: 10)
```

- **Directions are Partdown's.** `front` looks at the part from -y, `back` from
  +y, `left` from -x, `right` from +x, each with z up; `top` from +z with y up,
  `bottom` from -z. Any other direction is an axis `x`, `y`, `z`, a vector
  `[a, b, c]`, or a frame, which stands for its z axis. Up is +z, along z what
  `top` and `bottom` have, unless `up:` says otherwise.
- **`front from … up …`** states another front view, once, before the first
  view, where Partdown's would show the part end-on or standing: a bend, a
  turned part drawn lying. Names in this statement are Partdown's; the six
  names after it are told from it. Either part may be left out (`front up x`).
  It belongs to the part, not to one drawing: another tool that chooses its own
  views can turn the part by it.
- **`look`** is seen from a direction. `turn:` turns the view about z, in
  degrees.
- **`section`** cuts square to that direction through a point. `mark: F` draws
  the section line and its letters on view F. `behind: false` leaves out what
  stands behind the cut.
- **`section(…, through: P, about: AXIS, to: Q)`** bends: the cut runs from the axis
  through P, and from the axis through Q. The second half is turned about the axis
  until it lies opposite the first, in the plane of the picture. The axis is `x`,
  `y`, `z` through the origin, that of a frame, or the one along z through a
  point; it lies with P in a plane square to `from`. What stands behind the turned
  half is left out, `behind:` speaks of the first. `mark:` needs a view along the
  axis. Every place named in such a view, or in a detail of it, lies on one of the
  two halves, and is measured and shown where it stands after the turn. From one
  half into the other only a length along the axis is true; any other measure is
  refused.
- **`section(…, through: P, about: AXIS, fold: [A, B right])`** is a flat section with
  single holes turned into it. `A` and `B` are the frames of the holes; each is turned
  about the axis into the plane, to the side it stands nearer to or to the one named:
  `left` or `right` where the axis stands upright in the view, `above` or `below` where it
  lies. One equally near to both needs its side. The axis of a hole lies in one plane
  with that axis, and its frame does not start on it. A place beside such a hole, in
  the half plane from the axis through it, is measured and shown where it stands after the turn;
  every other place named in the view lies in the cutting plane. Between places turned
  by different angles only a length along the axis is true. `fold` and `to` do not go
  together. `mark:` draws the straight line of the flat cut.
- **Drawing folded holes** is right only where, next to the hole, the cut at the hole's own
  angle matches the cut in the plane. That the program with the solid checks, and that two
  folded holes do not partly cover each other; two that match exactly are drawn once. At its
  own place a folded hole is left out of the view.
- **`detail`** enlarges the ink in a circle of diameter `d` round `at`. The
  scale is chosen from 2, 2.5, 5, 10, 20, 50, 100 unless given.
- `title:`, `beside:`, `under:`, `hidden:` on any of them.

## Places

`point P = [x, y, z]`, or `[u, v] on PLANE` with a plane written as Partdown
writes that of a sketch: `xy`, `xz`, `yz`, moved along its normal `yz(3)`, a
frame, or `place(…)`. `[r, z]` alone is a place of the half section, which is
the plane `yz`.

`frame f = place(origin: O, z: [cos(w), sin(w), 0], x: [-sin(w), cos(w), 0])`
is Partdown's too: z is the normal, x is made square to it, y is z × x; without
`x:` it is the global x, near that axis the global y. The one above is the half
section turned by w about z. Frames of the part (its ports, its bends) are
places too, and carry a direction. `let n = …` names a value.

## The parts of an assembly

```
dim span: nozzle_1.end_b to nozzle_2.end_b below in F
dim nozzle_1.l: nozzle_1.end_a to nozzle_1.end_b left in F
note "{nozzle_1.da:g} x {nozzle_1.s:g}" at nozzle_1.end_b in F when nozzle_1 != none
```

A place of one part of an assembly is `MEMBER.NAME`, in an assembly within an assembly
`GROUP.MEMBER.NAME`. It stands wherever a frame or point may be named. All places are in the
coordinates of the assembly: the host places the parts and hands over their frames, points and values. What a text
itself names with `point`, `frame`, `let` or `view` has no dot.

- A dimension `nozzle_1.l` measures the value `l` of `nozzle_1` (D01) and prints the tolerance handed over as
  `nozzle_1.l`.
- `#` is replaced inside such a name as in any other: `dim nozzle_#.l: nozzle_#.end_a to nozzle_#.end_b left in F`.
- A member that is not there is an error (D02). A line whose `when` is false does not look for its places: ask for
  the number of members, or for `nozzle_2 != none` where the host hands over `none` for an absent one.
- `hole MEMBER.NAME` is refused (D04): which equal holes belong to which part is not handed over. A `hole` at
  a frame of the text counts those of the whole assembly.

## What the program adds

A program that draws may annotate by itself. Here the text says what of it is wanted:

```
extra auto
extra none welds on customer
without nozzle_2.angle
```

- **`extra auto`** wants all the program can add, `extra none` nothing. With a kind, `dims`, `overall`, `balloons` or
  `welds`, the line speaks of that alone. A later line counts. Without any, nothing is added.
- **`without NAME`** leaves out one item, in every kind that has the name, wherever the line stands.
- A dimension of the text takes the place of the one of the same name in `dims` and `overall`, on the sheets
  where it stands.
- `when`, `each` and `on workshop` or `on customer` hold as for any line.

**The host decides what is added.** In 0.2 PartDim works it out from the shape; here it measures nothing of it. The
host hands over, by kind, the names it can add (`extras`) and gets back those it is to add. A name it does not have is
refused (D02), and so is a kind it does not have, or either statement where it hands over nothing (D04). Two duties
stay with it: to leave out what measures the same as a dimension of the text under another name, and to print the part's
tolerance at a dimension it adds.

## Position numbers and welds

```
balloon nozzle_1 in F
balloon flange_1 at flange_1.face in L
weld flange_1.n1 in F
weld flange_1.n2 in F on workshop
```

The text may also name single ones of the `balloons` and `welds` the host can add, and the view each stands in:

- **`balloon MEMBER`** shows the position number of a part. The number is the host's, from its parts list; the
  text does not state it. `at PLACE` says where the leader points, without it the host chooses.
- **`weld NAME`** shows the symbol of a seam. What it says (type, size, all round) belongs to the assembly, as a
  tolerance belongs to the part.
- The names are those the host hands over in `extras`. One it does not have is refused (D02), and so is the statement
  where it hands over none of that kind (D04). The same one twice in one view is refused (D06); in two views it may stand.
- One the text writes takes the place of the one added, on the sheets where it stands. `extra none` and `without`
  speak only of what is added: what the text writes stays.
- On a sheet whose text writes a `balloon`, every part the host can number and that has no number there is a warning
  (`no_balloon`), and likewise a seam where it writes a `weld` (`no_weld`). None is given for one that `extra auto`
  adds, that `without` names, or whose line holds for another sheet or is left out by its `when`.

## What stands in a view

```
dim l: A to B below "<> mm" in F
dim d: dia P about bore in A
dim r: radius P about C in Z
dim b: hole bolt in F
dim w: angle P from Q to R in F
dim h: A to B left nominal(h, within: 1) in F
dim width: overall below in F
axis A to B            axis A to B about M        axis ring(d: k) in F
line thin A to B in F  line hidden A to B in F
note "text" at P in F  finish P ra 0.8 "text" in Z
                       finish P ra 3.2 to 6.3 in F
lettering text("SN 7", height: 2.5, at: P) in F
table t "Title" columns "a | b"                   row t "1 | 2"
```

`hole FRAME` says what `dim hole` of 0.2 says of the hole there: its
diameter, depth, sinks and thread. In front stands how many are bored alike, one
on the axis of the part included. It is read from the shape of the part, also of one that
turns only in part (a handle, a slot). Of one that does not turn about z only
the round holes along that direction are counted, those as wide and as long.

A side is `above`, `below`, `left`, `right`, or `true` for the real length of
a straight that lies aslant. `ref` puts the number in brackets. `on workshop`
or `on customer` limits a line to one sheet.

`overall` is the size of the whole body from left to right (`above`, `below`) or from bottom to top (`left`, `right`);
the side is needed. PartDim does not know the body: the host hands over the `box` round it, along x, y and z. In a view
in which the side runs along none of these the size is refused (D28), in a detail too (D07), and without a box (D21). In
a section it is the size of the whole body, not of what the cut leaves; in a bent one or one with `fold` only the size
along the axis of the turn is true. One the text writes takes the place of the added one
[of the same name](#what-the-program-adds).

`nominal(VALUE, within: LENGTH)` prints a value in place of the measured size, for a table of a
standard that rounds: 210 where the geometry gives 209.1. It stands after the side and before the
text, in which `<>` is then the nominal, and belongs to a length, a diameter or a radius. If the
measured size is further off than `within`, the dimension is refused (D30); `within` has no default.
A value of the part with the dimension's name is compared with the nominal instead of the measured
size (D01).

`lettering` is what is engraved or stamped on the part, written like Partdown's
`text(…)` and centred on its place. It keeps its true size: `height` is
millimetres of the part, not of the sheet.

In a `table` the title and the heads of the columns may have placeholders, as the cells of a `row`: so a parts list
can take its rows and its language from the host ([`parts_list.dim`](examples/views/parts_list.dim)).

`axis ring(center: P, d: k)` stands about another place than the origin.

## Tolerances

As in 0.2, section 7: a tolerance belongs to the part, not to a drawing. The
part hands it over by name (`{"plus": 0.4, "minus": 0}`, `{"fit": "H7"}`) and
the dimension of that name prints it. A text that writes one itself is
refused; a limit of a standard may stand in brackets, `"<> (0.5 d ± 0.02 d)"`.

`"nominal"` beside `plus` and `minus` is the size to print, as in 0.2. Where a dimension prints a
nominal, from there or from `nominal(…)`, the measured size has to lie inside the tolerance around
it, with a fit at the nominal itself, and the two nominals have to agree (D20).

Not carried over from 0.2 yet: finding the dimension by the tolerance's faces.

## Notes and arrangement

A hint under the drawing is a `note` without a place; a long one is broken at
a word where the drawing ends. What it says when belongs to the text: a part of
a line comes from a `let` (`let taper = ", 1:16" if cone else ""`), a whole
line falls away with `when`. Where views, dimensions
and notes land on the sheet is the program's; a text says at most beside which
view another stands and on which side a dimension goes.

## What is refused

The rules of 0.2 hold ([SPEC.md, section 8](SPEC.md#8-rules)), and these:

| Rule | | Checked here |
|---|---|---|
| D01 | A dimension named like a value of the part measures that value. | yes |
| D07 | A dimension measures something in its view. | yes |
| D26 | An end lies on a drawn edge or an axis of its view. The centre of a radius, the corner of an angle and its reference leg are free. | drawing |
| D27 | A section meets the part. | drawing |
| D28 | A length without a side is not foreshortened in its view, a diameter's axis lies along the view or square to it, and a section line stands on a view the section is square to, a bent one on a view along its axis. In a bent section nothing but a length along its axis reaches from one half into the other, nor between places that `fold` turns by different angles. | yes |
| D29 | A dimension does not state a tolerance itself. | yes |
| D30 | A dimension with `nominal(…)` measures that value, to `within`. | yes |
| D31 | The axis of a bent section lies in its plane, `through` and `to` lie beside it in two different halves, and every place named in the view lies on one of them. In a section with `fold` it lies in the cutting plane or in the half plane of a folded hole. | yes |
| D32 | The axis folded holes are turned about lies in the cutting plane. The axis of each hole lies in one plane with it, its frame does not start on it, and its side is clear. Two in one half plane go to the same side. | yes |
| D33 | Next to a folded hole the cut at its own angle matches the cut in the plane, and two folded holes do not partly cover each other. | drawing |

"Drawing" means that only a program with the solid can tell. **The tool here has none**: that a
point lies on the part is not checked, in contrast to 0.2 with a profile. A tolerance
of the part that no dimension prints is the warning `unshown`.

## In the tool

`partdim FILE.dim` measures every dimension in its view and lists them; `--sheet customer` reads the
other sheet, `--json` gives everything as data. In Python:

```python
import partdim_views

sheet = partdim_views.read(text, values, frames, "workshop", tolerances, form, points, extras)
sheet.views, sheet.dimensions, sheet.notes, sheet.extra, sheet.warnings
```

- `frames` are `{"origin", "axis"}`, perhaps with `"x"`; `points` are `[x, y, z]`, or `[r, z]` of the
  half section. Those of a part of an assembly have names with dots, `"nozzle_1.end_b"`; its values are an object, `{"nozzle_1": {"da": 60.3}}`. `form` is what `hole` reads: `profile`, `holes`, `threads`, `unread` as in 0.2, or
  `cylinders`, the round faces as `partup inspect --json` lists them, and for `overall` the `box`, its lowest and its highest corner,
  `[[-40, 0, 0], [40, 50, 60]]`, in a JSON file the key `"box"`. For a `.part` file the command
  asks PartUp for it. There a frame for a hole is named as in 0.2, or placed by the text.
- `extras` is what the host can add, `{"dims": ["nozzle_1.l"], "balloons": ["nozzle_1"]}`, in a JSON file the key
  `"extras"`. `sheet.extra` has the same kinds with the names to be added. The command lists them and adds nothing.
- `sheet.balloons` has what `balloon` names, each with `name`, `view` and `at` (`[x, y, z]` or `None`), `sheet.welds` the
  same without `at`. They are no longer in `sheet.extra`: a program that hands over `balloons` or `welds` has to draw
  these, too, or they are missing.
- A dimension has `name`, `kind` (`length`, `diameter`, `radius`, `angle`, `hole`), `value`, `printed`
  (without the tolerance), `points` (`[x, y, z]`), `about` (a point and a direction), `view`, `side`,
  `ref`, `tolerance`, `text`, `line`, where it prints another size than the measured `value` also `nominal`, for a hole `count` and `after`, what follows the diameter, and for `overall` `overall`:
  true. The `points` of such a one lie on the box, on the side where the dimension stands, in a bent or folded section on the
  axis of the turn: not on an edge of the body. Its extension lines are for the program that draws to end.
- A view has `name`, `kind`, `from` and `up`, or for a detail `of`, `at` and `dia`, and what its
  brackets say. `partdim_views.camera(sheet, view)` tells what is right, up and towards the viewer in
  it; its `flat(point)` is where a point lies in the view.
- A bent section has `about` (a point and a direction), `to`, and `bend`: by how many degrees the second
  half is turned about that direction, right-handed. In its camera `flat(point)` gives the place after the
  turn and refuses one off the cut (D31). `camera(…).bend.half(point)` is 1 or 2, 0 on the axis and `None` off the
  cut: ask it first for an `axis` without a view, which stands in every view it can. A program that does
  not know `about` would draw a plain section: it should refuse such a view.
- A section with folded holes has `fold` and neither `about` nor `bend`: `{"about": (point, direction), "holes":
  […]}`, each hole with `hole` (its name), `origin`, `axis`, `side`, `toward` (from the axis of the turn to
  the hole, before it) and `angle`, by how many degrees it is turned about that direction, right-handed. Its camera's
  `flat(point)` gives the place after the turn. `camera(…).fold.half(point)` is 0 on the axis, 1 in the
  cutting plane, 2 and up beside the holes in their order (several in one half plane: the first) and `None` off all of
  them. A program that does not know `fold` would leave the holes out: it should refuse such a view.
- Messages have `code` and `params` as in [0.2](SPEC.md#61-for-a-host-application).

## Beside Partdown 3

What both languages have is written the same: the header, `//`, `name =
op(arg: value)`, lists and vectors, the six directions, `xy | xz | yz (offset)`,
`frame … = place(…)`, `on`, `ring(center:, d:)`, holes and tolerances by the
names the part gives them.

PartDim's own, which Partdown 3 does not have: `when`, `each`, `a if c else b`
and `{…}` in strings (since 0.2); the statements of a drawing, among them
`dia P` and `radius P`; `turn:` of a view. Lengths are millimetres and angles
degrees, without a unit: numbers with one (`8 mm`, `30 deg`) are not read.
`mark ring(dia: …)` of 0.2 keeps its spelling: a 0.2 text is read as before.
