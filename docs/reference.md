# Reference

What PartDim can say today, statement by statement. Every block that starts
with `part` is a complete text and is run by the tests. The exact rules and what
is planned are in the [specification](../SPEC.md).

- [The frame](#the-frame): [part text](#a-part-text) · [points](#points)
- [Dimensions](#dimensions): [lengths](#lengths) · [diameters](#diameters) ·
  [angles](#angles) · [text in place of the number](#text-in-place-of-the-number) ·
  [tolerances](#tolerances)
- [Beside the dimensions](#beside-the-dimensions):
  [lines across the axis](#lines-across-the-axis) · [note](#note) ·
  [conditions](#conditions)
- [What is checked](#what-is-checked)
- [What the drawing program decides](#what-the-drawing-program-decides)
- [What it cannot say yet](#what-it-cannot-say-yet)

## The frame

### A part text

```
part "Ring" {
  param {
    field l: length = 30 "Length (mm)"
    let d = 10
    let da = 18
  }
  shape {
    form "Ring" = [[d/2, 0], [da/2, 0], [da/2, l], [d/2, l]]
  }
  dim {
    point A = [da/2, 0]
    point B = [da/2, l]
    dim l: A to B below
    dim da: dia B right
  }
}
```

`param` computes the values, `shape` makes the solid from them, `dim` describes
the drawing. The blocks stand in this order. `form` is the half section: the
corners of the part above its axis, turned once around it.

One statement per line; an open bracket or a trailing `=` or `,` continues it.
`//` starts a comment.

### Points

`point NAME = [r, z]` names a place in the half section: `r` is the distance from
the axis (the **radius**), `z` the position along it. The axis runs from left to
right. Both may be any expression over the values: `[(d + da)/4, l - t]`.

A point has to stand above the statement that uses it. Points named in `shape`
are known in `dim`.

## Dimensions

`dim NAME: …` adds one dimension. **The name matters.** If a value of the same
name exists, the dimension has to measure it, to 0.01:

```text
Zeile 17: das Maß „l“ misst 29, der Wert ist 30
```

A dimension with a name of its own is measured and printed without that check.
Names count once per drawing; upper and lower case are the same.

### Lengths

`dim l: A to B below` is the distance of A and B **along the axis**. `above` or
`below` is the side of the part it stands on. The order of the points does not
matter, and their radii only decide where the extension lines begin.

```
part "Stepped shaft" {
  param {
    let l = 60
    let a = 20
    let b = 25
  }
  shape {
    form "Shaft" = [[0, 0], [15, 0], [15, a], [12, a], [12, a + b], [8, a + b], [8, l], [0, l]]
  }
  dim {
    point P = [15, 0]
    point Q = [15, a]
    point R = [12, a + b]
    point S = [8, l]
    dim a: P to Q above
    dim b: Q to R above
    dim l: P to S below
  }
}
```

The last step has no dimension of its own: it follows from the other three.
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

```
part "Cone" {
  param {
    let d = 10
    let da = 18
    let dk = 14
    let l = 30
    let w = 45
    let zk = (da - dk)/2 * tan(w)
  }
  shape {
    form "Cone" = [[d/2, 0], [dk/2, 0], [da/2, zk], [da/2, l], [d/2, l]]
  }
  dim {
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
  }
}
```

S does not have to be a corner of the part. Here it is the point straight above
A, so that the angle is measured from the end face.

![A bush with a 45 degree chamfer, dimensioned by its angle](img/angle.svg)

### Text in place of the number

A string after a dimension is printed instead of the measured number. It is
meant for designations:

```
part "Threaded end" {
  param {
    let d = 10
    let da = 18
    let l = 30
    let thread = "M18x1.5"
    let t = 12
  }
  shape {
    form "Ring" = [[d/2, 0], [da/2, 0], [da/2, l], [d/2, l]]
    port end: pipe_end at l up (od: da, di: d)
    thread end: outside "{thread}" (depth: t, crest: da, root: 16.16, pitch: 1.5, limit: true)
  }
  dim {
    point A = [da/2, 0]
    point B = [da/2, l]
    point I = [d/2, l]
    point T = [da/2, l - t]
    dim l: A to B below
    dim t: T to B above
    dim g: dia B right "{thread}"
    dim d: dia I left
    note "Thread {thread}, {t:g} mm long"
  }
}
```

![A bush with an external thread, its diameter printed as M18x1.5](img/thread.svg)

The thread itself belongs to `shape`; the drawing shows its root line and its
limit without a word in `dim`.

A text hides the measured number and nothing compares the two. Use it where the
number is not wanted, never to correct one.

### Tolerances

A tolerance belongs to the part, not to one of its drawings. It stands in
`shape`, spelled as in Partdown, and the dimension of the same name prints it:

```
part "Fitted ring" {
  param {
    let d = 20
    let da = 40
    let l = 50
  }
  shape {
    form "Ring" = [[d/2, 0], [da/2, 0], [da/2, l], [d/2, l]]
    point A = [da/2, 0]
    point B = [da/2, l]
    point I = [d/2, l]
    tolerance d = size(I, fit: "H7")
    tolerance da = size(B, plus: 0, minus: 0.1)
    tolerance l = distance(A, B, plus: 0.2, minus: 0.2)
  }
  dim {
    dim l: A to B below
    dim d: dia I right
    dim da: dia B right
  }
}
```

![A ring with a fit H7, one-sided deviations and a symmetric tolerance](img/tolerances.svg)

The interpreter in this repository does not read `tolerance`; it is the job of
the program that takes the shape. `distance` is not part of Partdown.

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

Any statement may end in `when` and a condition. Two statements may then share a
name, as long as only one of them applies:

```
part "Sleeve, open or closed" {
  param {
    field form: choice("open", "closed") = "open" "Form"
    let l = 40
    let t = 30 if form == "closed" else l
  }
  shape {
    form "Open" = [[8, 0], [15, 0], [15, l], [8, l]] when form == "open"
    form "Closed" = [[0, 0], [15, 0], [15, l], [8, l], [8, l - t], [0, l - t]] when form == "closed"
  }
  dim {
    point A = [15, 0]
    point B = [15, l]
    point I = [8, l]
    point G = [8, l - t] when form == "closed"
    dim l: A to B below
    dim t: G to I above when form == "closed"
    dim d: dia I right
    note "Open at both ends" when form == "open"
    note "Bore {t:g} mm deep" when form == "closed"
  }
}
```

A statement that does not apply still has to be written correctly, but the
points it names need not exist.

## What is checked

A text is refused, with the number of the line, if

- a statement cannot be read or stands in the wrong block,
- a dimension uses an unknown point,
- a dimension does not measure the value it is named after,
- two points or two dimensions that apply have the same name,
- a dimension measures nothing: its points coincide or lie on one line,
- a placeholder in a text is wrong.

Refused inputs (a length out of range, a rule of the part) are told apart from
errors in the text: `partparam.TeilFehler` for the first, its subclass
`TextFehler` for the second.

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
| parts that are not turned | – |

The first four and surface finish have a proposed syntax in the
[specification](../SPEC.md#4-statements).
