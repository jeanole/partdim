# partdim

What the drawing of a parametric part shows, as **text**: which sizes are
dimensioned, from which points, on which side, and what the note says.

```
part "Bush" {
  param {
    field l: length = 30 "Length (mm)"
    let d = 20
  }
  shape { … }
  dim {
    point A = [d/2, 0]
    point B = [d/2, l]
    dim l: A to B below
    dim d: dia B right
    note "Bush %%c{d:g} x {l:g} mm"
  }
}
```

```python
import partdim

sheet = partdim.lesen(text, {"l": 40})
sheet.masse      # the dimensions: name, kind, measured points, value, side
sheet.hinweis    # the lines of the note
```

It says what is shown, not where a dimension line goes: the program that draws
decides that. A dimension named like a value has to measure that value, so a
wrong point is an error and not a wrong drawing.

It is one of three layers, each knowing only the one before it:

1. **PartParam**: inputs become values (this package uses it)
2. the shape, e.g. as Partdown
3. **PartDim**: the dimensioned drawing of that shape (this repository)

The package takes no shape and draws nothing. Tolerances belong to the part and
are stated with its shape; the dimension of the same name prints them.

The language is defined in `SPEC.md`; `conformance/` holds the cases an
interpreter has to meet (`python conformance/run.py`). A full example is
`examples/bush.part`. Early state: the language may still change, and messages
and function names are German for now.

Tests, with a checkout of `partparam` beside this one:

```bash
python -m pytest
```
