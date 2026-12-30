# PartDim

**The dimensioned drawing of a parametric part, as text.** PartDim says which
sizes a drawing shows, from which points, on which side, and what the note
says. Change an input of the part and the drawing follows, for every size of a
family, without anyone touching a drawing.

| `dn = 20` | `dn = 25, l = 60` |
| --- | --- |
| ![Bush DN 20 with five dimensions](docs/img/bush.svg) | ![The same text, DN 25 and 60 mm long](docs/img/bush-25.svg) |

Both drawings come from this one text ([`examples/bush.part`](examples/bush.part)):

```
dim {
  point C = [dc/2, b]
  dim l: A to B below
  dim b: A to C above
  dim dc: dia A left
  dim d: dia I right
  dim da: dia B right

  note "Bush DN {dn}, %%c{da:g} / %%c{d:g} x {l:g} mm"
  note "Collar %%c{dc:g} x {b:g} mm" when b >= 4
}
```

[Reference](docs/reference.md) · [Card for agents](docs/cheatsheet.md) ·
[Specification](SPEC.md) · [Open questions](docs/open-questions.md)

## Why

- **Text CAD stops before the drawing.** Languages such as Partdown describe a
  solid in text that people and AI agents can read, compare and change. The
  shop still asks for a dimensioned 2D drawing, and that is usually drawn by
  hand or by code written for one part.
- **You say what matters, not where it goes.** `dim l: A to B below` names two
  points and a side. Rows, spacing and text positions are the job of the
  program that draws.
- **A wrong drawing is an error.** A dimension named like a value has to
  measure that value. Point it at the wrong corner and the text is refused with
  its line number, instead of printing a plausible wrong number.
- **Every dimension has a name.** Tools, tolerances and hand edits can refer to
  `l` or `da` and still find it after the part has changed.

## Try it

```sh
git clone https://github.com/jeanole/partparam
git clone https://github.com/jeanole/partdim
pip install ./partparam && pip install --no-deps ./partdim
cd partdim
partdim examples/bush.part --set dn=25 --set l=60
```

```text
l           length            60  below
b           length             6  above
dc          diameter          54  left
d           diameter          34  right
da          diameter          44  right
note: Bush DN 25, Ø44 / Ø34 x 60 mm
note: Collar Ø54 x 6 mm
```

`--json` gives the same as data, with the measured points. In Python:

```python
import partdim

sheet = partdim.lesen(text, {"dn": 25, "l": 60})
sheet.masse       # dimensions: name, kind, points, value, side, text
sheet.linien      # lines across the axis
sheet.hinweis     # lines of the note
sheet.warnungen   # what the part's own rules warn about
```

## What it can say

| You want | You write | |
| --- | --- | --- |
| a length along the axis | `dim l: A to B below` | [Lengths](docs/reference.md#lengths) |
| a diameter | `dim d: dia A right` | [Diameters](docs/reference.md#diameters) |
| an angle | `dim w: angle A from S to K` | [Angles](docs/reference.md#angles) |
| a designation in place of the number | `dim g: dia B right "M18x1.5"` | [Text](docs/reference.md#text-in-place-of-the-number) |
| a line across the axis | `cross hidden at z (dia: d)` | [Lines](docs/reference.md#lines-across-the-axis) |
| the note under the drawing | `note "DN {dn}, {l:g} mm"` | [Note](docs/reference.md#note) |
| something only for some sizes | `… when b >= 4` | [Conditions](docs/reference.md#conditions) |
| a fit or a tolerance | in `shape`: `tolerance d = size(I, fit: "H7")` | [Tolerances](docs/reference.md#tolerances) |

## How it fits together

A part text has three blocks. Each knows only the ones before it.

| Block | Language | Turns | Into |
| --- | --- | --- | --- |
| `param` | [PartParam](https://github.com/jeanole/partparam) | inputs, tables, rules | values |
| `shape` | the shape layer | values | a solid |
| `dim` | **PartDim** | values and shape | an annotated drawing |

PartDim is not tied to one way of describing the solid: it needs named points
and values. The `shape` block used here is a small one for turned parts. How
PartDim should sit beside a real Partdown part is an
[open question](docs/open-questions.md#1-beside-partdown-or-inside-it).

## Where it stands

Early draft, version 0.1. The language may still change.

- **Works:** turned parts, one view along the axis; everything in the table
  above. `conformance/` holds 21 cases an interpreter has to meet.
- **Specified, not built:** radii, chamfers, hole patterns, reference
  dimensions, number of decimals, surface finish, further views, and the check
  that every size is given exactly once. `SPEC.md` marks each of them
  **[proposed]**.
- **Not in this repository:** a program that draws. This one reads the text,
  measures and checks. The pictures here come from the CAD application PartDim
  was made for; hatching and visible edges were added for these pages.
- Function names and messages are still German. The language itself is English.

## Take part

The most useful thing right now is a drawing PartDim cannot describe: a photo or
sketch of a real one, and what is missing. Then the
[open questions](docs/open-questions.md), where the language could still go
either way.

```sh
python -m pytest              # every example in these pages is run, too
python conformance/run.py
```

Partdown is a language by Anthropic; [PartUp](https://github.com/pzfreo/partup)
is an independent implementation of it. PartDim borrows their style and is not
affiliated with either.

## Licence

Apache-2.0, see [`LICENSE`](LICENSE).
