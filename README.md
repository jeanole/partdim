# PartDim

**The dimensioned drawing of a parametric part, as text.** PartDim says which
sizes a drawing shows, from which points, on which side, and what the note
says. Change an input of the part and the drawing follows, for every size of a
family, without anyone touching a drawing.

| as written | `l = 60`, `b = 3` |
| --- | --- |
| ![Bush with a collar, five dimensions](docs/img/bush.svg) | ![The same text for a bush 60 mm long with a collar of 3 mm](docs/img/bush-60.svg) |

Both drawings come from this one file ([`examples/bush.dim`](examples/bush.dim)):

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

The part itself is an ordinary Partdown file beside it,
[`examples/bush.part`](examples/bush.part). PartDim uses its names: `l`, `da`,
`dc`. The fit H7 on the bore comes from there, too.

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
git clone https://github.com/jeanole/partdim
cd partdim
python3 -m venv .venv && . .venv/bin/activate
pip install .
partdim examples/bush.dim --set l=60 --set b=3
```

```text
l           length            60  below
b           length             3  above
dc          diameter          45  left
d           diameter        27.2  right  H7
da          diameter          36  right
note: Bush Ø36 / Ø27.2 x 60 mm
```

It needs Python 3.11 or newer and nothing else. `--json` gives the same as data,
with the measured points. In Python the values are a plain `dict`:

```python
import partdim

sheet = partdim.lesen(text, {"d": 27.2, "da": 36, "dc": 45, "b": 6, "l": 30})
sheet.masse       # dimensions: name, kind, points, value, side, text, tolerance
sheet.linien      # lines across the axis
sheet.hinweis     # lines of the note
sheet.warnungen   # what is not wrong, but worth a look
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
| a fit or a tolerance | in the part; the dimension of the same name prints it | [Tolerances](docs/reference.md#tolerances) |

## How it fits together

| File | Says | Written in |
| --- | --- | --- |
| `bush.part` | what the part is | Partdown |
| `bush.dim` | what its drawing shows | **PartDim** |

PartDim takes names with values and never asks how they came about. The command
reads the numbers of a simple Partdown part, or a JSON file with values from
anywhere else ([which ones](docs/reference.md#values)). It does not build the
solid.

PartDim extends Partdown 2 and 3 and repeats nothing they can say: inputs, units,
tolerances, material and datums stay in the part. PartDim adds what Partdown has
no words for, the points, dimensions, lines and notes of a drawing
([who says what](SPEC.md#11-what-partdown-says-already)).

## Where it stands

Early draft, version 0.1. The language may still change.

- **Works:** turned parts, one view along the axis; everything in the table
  above. `conformance/` holds 29 cases an interpreter has to meet.
  Two of them need a program that knows the solid or draws; `run.py` runs the
  other 27 here.
- **Specified, not built:** radii, chamfers, hole patterns, reference
  dimensions, number of decimals, surface finish, further views, and the check
  that every size is given exactly once. `SPEC.md` marks each of them
  **[proposed]**.
- **Not in this repository:** a program that draws. This one reads the text,
  measures and checks. The pictures here come from the CAD application PartDim
  was made for; hatching and visible edges were added for these pages.
- **Not decided:** how to measure from faces and frames of a part, and drawings of
  parts that are not turned ([open questions](docs/open-questions.md)).
- Function names and messages are still German. The language itself is English.

- **Next:** [draft 0.2](docs/draft-0.2.md) adds holes, an end view, details, two sheets,
  tables such as the marking of a part, and must dimensions beside automatic ones. It needs the built solid, so the
  command here refuses it and says so. Its cases are in `conformance/draft-0.2/`.

## Take part

The most useful thing right now is a drawing PartDim cannot describe: a photo or
sketch of a real one, and what is missing. Then the
[open questions](docs/open-questions.md), where the language could still go
either way.

```sh
pip install pytest
python -m pytest              # every example in these pages is run, too
python conformance/run.py
```

If `partup` is on the path, the tests also check every Partdown file here with it.

## Related

- [Partdown](https://pzfreo.github.io/partup/partdown-2/) is the text language for
  solids by Anthropic, in which the parts here are written. Versions 2 and 3 are read.
- [PartUp](https://github.com/pzfreo/partup) is an independent open-source program
  that builds Partdown parts as STEP files.
- [PartParam](https://github.com/jeanole/partparam) is a separate language for
  tables, choices and rules that feed values into a part; PartDim does not need it.

PartDim is not affiliated with Partdown, PartUp or Anthropic.

## Licence

Apache-2.0, see [`LICENSE`](LICENSE).
