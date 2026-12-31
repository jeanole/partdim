# Reference

What PartDim can say today, statement by statement. The exact rules and what is
planned are in the [specification](../SPEC.md). Every example below is a file in
[`examples/`](../examples) and is run by the tests.

- [The file](#the-file): [values](#values) · [points](#points)
- [Dimensions](#dimensions): [lengths](#lengths) · [diameters](#diameters) ·
  [angles](#angles) · [text in place of the number](#text-in-place-of-the-number) ·
  [tolerances](#tolerances)
- [Beside the dimensions](#beside-the-dimensions):
  [lines across the axis](#lines-across-the-axis) · [note](#note) ·
  [conditions](#conditions)
- [What is checked](#what-is-checked)
- [What the drawing program decides](#what-the-drawing-program-decides)
- [What it cannot say yet](#what-it-cannot-say-yet)

## The file

A PartDim file describes the drawing of one part. This is
[`bush.dim`](../examples/bush.dim), complete:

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

![The drawing: a bush with a collar, five dimensions and a note](img/bush.svg)

The first line names the language and its version. After it stands one statement
per line: `point`, `dim`, `cross` or `note`. An open bracket or a trailing `=` or
`,` continues a line. `//` starts a comment.

The file says nothing about the solid. The part is a file of its own beside it, here
[`bush.part`](../examples/bush.part). It is written in Partdown, which has its
[own documentation](https://pzfreo.github.io/partup/partdown-2/).

### Values

`d`, `da`, `l` are names of the part. PartDim uses them and never defines or changes
one. The command takes them from the file of the same name beside the drawing, or
from the one given with `--part`:

- **`NAME.part`**, a Partdown 2 or 3 part. Read are the numbers of its parameters and
  `let` bindings, and the tolerances of its sizes. Nothing else is looked at, and the part is
  not checked; that is the job of a Partdown program. A binding that is not a
  plain number (a list, a formula, a member of something else) is passed over.
  Using it is an error that says so. A unit its version does not have (`1 inch`
  in Partdown 2) is an error, too, and so is a part of more than 500 000 characters.
- **`NAME.json`**, for values from anywhere else. They may also be texts or `true`
  and `false`. `points` and `tolerances` may be left out:

```json
{
  "values": {"d": 20, "form": "blind"},
  "points": {"I": [10, 50]},
  "tolerances": {"d": {"fit": "H7"}}
}
```

`--set NAME=VALUE` replaces a parameter, or gives the number of a binding that
could not be read. Lengths are in mm, angles in degrees.

### Points

`point NAME = [r, z]` names a place in the half section: `r` is the distance from
the axis (the **radius**), `z` the position along it. The axis runs from left to
right. Both may be any expression over the values: `[(d + da)/4, l - t]`.

A point has to stand above the statement that uses it. Points that come with the
values are known from the start.

## Dimensions

`dim NAME: …` adds one dimension. **The name matters.** If a value of the same
name exists, the dimension has to measure it, to 0.01:

```text
Zeile 8: das Maß „l“ misst 29, der Wert ist 30
```

A value that is no finite number, such as the text `"30"`, cannot be measured and
is refused as well. A dimension with a name of its own is measured and printed
without that check. Names count once per drawing; upper and lower case are the same.

### Lengths

`dim l: A to B below` is the distance of A and B **along the axis**. `above` or
`below` is the side of the part it stands on. The order of the points does not
matter, and their radii only decide where the extension lines begin.

```partdim
partdim 0.1

point P = [15, 0]
point Q = [15, a]
point R = [12, a + b]
point S = [8, l]

dim a: P to Q above
dim b: Q to R above
dim l: P to S below
```

The part is [`shaft.part`](../examples/shaft.part). Its last step has no
dimension of its own: it follows from the other three.
(The diameters are left out here to keep the example short.)
Lengths that touch end to end share a row.

![The stepped shaft with a chain of two lengths above and the total length below](img/shaft.svg)

### Diameters

`dim da: dia B right` is twice the radius of B. `left` or `right` is the end of
the part it stands beyond. Several on one side are placed side by side, the
smallest next to the part.

### Angles

`dim w: angle A from S to K` is the angle at A between the lines to S and to K,
at most 180°.

```partdim
partdim 0.1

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

The part is [`chamfer.part`](../examples/chamfer.part). S does not have to be a
corner of the part. Here it is the point straight above A, so that the angle is
measured from the end face.

![A bush with a 45 degree chamfer, dimensioned by its angle](img/angle.svg)

### Text in place of the number

A string after a dimension is printed instead of the measured number. It is
meant for designations:

```partdim
partdim 0.1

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

The part is [`thread.part`](../examples/thread.part). PartDim only prints the
designation. The thin root line and the limit of the thread in the picture are the
drawing program's work, from what it knows about the thread.

The text may contain values, as in a [note](#note): `"{thread}"`.

A text hides the measured number and nothing compares the two. Use it where the
number is not wanted, never to correct one.

### Tolerances

A tolerance belongs to the part, not to one of its drawings, so there is no
statement for it here. **The dimension of the same name prints it.** In
[`bush.part`](../examples/bush.part) the bore carries a fit named `d`; `dim d` in
`bush.dim` therefore prints 27.2 H7.

A Partdown part says a fit or deviations, and either is read:

```text
tolerance d  = size(bore.wall, fit: "H7")
tolerance da = size(ring.sides, plus: 0, minus: 0.1)
```

With JSON values they stand under `tolerances`, as in
[`ring.json`](../examples/ring.json) for this drawing:

```partdim
partdim 0.1

point A = [da/2, 0]
point B = [da/2, l]
point I = [d/2, l]

dim l: A to B below
dim d: dia I right
dim da: dia B right
```

![A ring with a fit H7, one-sided deviations and a symmetric tolerance](img/tolerances.svg)

| In JSON | Printed |
| --- | --- |
| `{"fit": "H7"}` | H7 |
| `{"plus": 0.2, "minus": 0.2}` | ±0.2 |
| `{"plus": 0, "minus": 0.1}` | upper deviation 0, lower deviation −0.1 |

A tolerance that no dimension shows is a warning. That dimension and tolerance mean
the same face is for a program to check that knows the solid.

PartUp 0.2.31 accepts a fit on the wall of a hole and on the sides of an extruded
circle. It refuses one on a revolved face. It knows `plus` and `minus` but does not
build a part that has them yet; `partdim` prints them all the same. Where the part
cannot carry a tolerance, a text can: `dim d: dia I right "%%c{d:g} H7"`. Whether
PartDim should get a statement of its own for this is an
[open question](open-questions.md#5-where-do-tolerances-belong).

## Beside the dimensions

### Lines across the axis

`cross hidden at z (dia: d)` draws a dashed line of length `d` across the axis,
`cross center at z (dia: d)` a dash-dotted one: the end of a thread inside a
bore, the boundary of two zones.

### Note

Each `note "…"` is one line under the drawing. `{name}` inserts a value,
`{name:g}` a number without trailing zeros, `{name:.1f}` with one decimal, and
`%%c` the diameter sign.

### Conditions

Any statement may end in `when` and a condition. The collar of the bush gets its
line in the note only from 4 mm on:

`note "Collar %%c{dc:g} x {b:g} mm" when b >= 4`

Two statements may share a name, as long as only one of them applies:

- `dim da: dia B right when l > 20`
- `dim da: dia A right when l <= 20`

A condition compares numbers or texts, `form == "blind"`, and joins them with `and`,
`or` and `not`. A statement that does not apply still has to be written correctly, but
the points it names need not exist.

## What is checked

A text is refused, with the number of the line, if

- its first line does not name the version,
- a statement cannot be read or is not one of PartDim,
- a name is unknown,
- a dimension uses an unknown point,
- a dimension does not measure the value it is named after, or that value is no
  number,
- two points or two dimensions that apply have the same name,
- a dimension measures nothing: its points coincide or lie on one line,
- a placeholder in a text is wrong.

A value the part does not allow is told apart from an error in a text:
`partdim.TeilFehler` for the first, its subclass `TextFehler` for the second.

A warning is given for a tolerance that no dimension shows, and for a dimension named
after a value that could not be read.

**Not checked yet:** that no size is given twice, that none is missing, and that
the points lie on the part. [How it could be done](../SPEC.md#61-deciding-d08-and-d09)
is worked out in the specification.

## What the drawing program decides

Rows and their order, distances, text height, arrowheads, scale, sheet and title
block, line types, hatching, how a thread is drawn. The text states none of
these, so a drawing can move to another sheet or house style without a change to
the part.

## What it cannot say yet

| Missing | Until then |
| --- | --- |
| radii and chamfers | a note, or an angle and a length |
| hole patterns and end views | a note |
| dimensions in parentheses | leave them out |
| number of decimals (one is printed) | a text, with care |
| surface finish, form and position tolerances, datums | a note |
| lengths from a face or frame of the part | a point with its radius and position |
| parts that are not turned | – |

Radii, chamfers, hole patterns, end views, parentheses, decimals and surface finish
have a proposed syntax in the [specification](../SPEC.md#4-statements).
