# PartDim

**Draft 0.1.** PartDim is a small text language that says *what* a drawing of a part
shows: which sizes are dimensioned, from which points, on which side, and what the
note says. It does not say where a dimension line goes; the renderer decides that.

Marks used below: **[today]** is implemented in the current interpreter and covered by
a case in `conformance/`. **[proposed]** is not implemented; its syntax may change.

## 1. Scope

A PartDim text is a file of its own. It stands beside the file of the part, which is
written in another language, for example Partdown.

| File | Holds |
|---|---|
| the part, e.g. `bush.part` | values and the solid |
| **the drawing, `bush.dim`** | what an annotated 2D drawing of it shows |

- PartDim never computes a new value and never changes the shape. A size or an edge
  that is missing belongs in the part.
- PartDim does not say how the values came about. It takes names with values (§2).
- Partdown describes solids and has no drawing. PartDim adds nothing to a Partdown
  file: the part stays as any Partdown program accepts it.
- Out of scope: title block, sheet size, scale selection, parts list, hand edits.
  They belong to the sheet around the drawing.
- Version 0.1 covers turned parts: one longitudinal view, axis horizontal.

### 1.1 What Partdown says already

PartDim extends Partdown 2 and 3. What a part can say has no statement here, so that no
fact stands in two places:

| Fact | Stands in the part as | In PartDim |
|---|---|---|
| inputs, their range and unit, computed sizes | `param`, `let` | used by name |
| tolerance of a size | `tolerance n = size(…, fit:)` or `size(…, plus:, minus:)` | printed by the dimension `n` |
| datum, position tolerance | `datum`, `tolerance n = position(…)` | not shown yet; a warning for the tolerance |
| material, designation, process | `material`, `designation`, `made by` | not read |
| limits of the part | `check` | not read |
| the solid | `sketch`, `extrude`, `hole`, … | not read |
| points, dimensions, lines and notes of a drawing | – | `point`, `dim`, `cross`, `note` |

## 2. Interface

What PartDim receives. Lengths in mm, angles in degrees.

| Input | Form | Status |
|---|---|---|
| `values` | name → number, text, boolean or `none` | today |
| `points` | name → `(r, z)`, already named by the part | today |
| `tolerances` | name → a fit class, or upper and lower deviation | today |
| `profile` | closed half section, list of `(r, z)`, `r ≥ 0`, `z` along the axis | today, drawing program |
| `threads` | per end: inside/outside, `z`, direction, `depth`, `crest`, `root`, `taper`, `limit`, designation | today, drawing program |
| `profile` arcs | `(r, z, bulge)`, bulge = tan(sweep / 4) | proposed |
| `patterns` | id → count, pitch diameter, hole diameter, start angle, `z` from/to | proposed |

The interpreter in this repository takes the first three. The profile and the threads
matter to a program that draws or checks against the shape. Such a program also knows
which faces a tolerance holds for, whether it is a diameter or a length, and its size.

### 2.1 Values from a Partdown part

The command `partdim` reads a Partdown 2 or Partdown 3 part to this extent:

- `param` with its default and range; another value may be given from outside, inside
  the range. In Partdown 3 the kind may be left out where the default is one number with
  a unit (`param d = 8 mm in 4..12 mm`). A bare lower bound has the unit of the upper;
- `let`, where it is a number: arithmetic, parentheses, the units mm, cm, m, deg, rad,
  g, kg, in Partdown 3 also inch, `pi` and the functions `sin cos tan asin acos atan atan2 sqrt abs min max
  round floor`;
- `tolerance NAME = size(FEATURE.ROLE, fit: "CLASS")` and
  `tolerance NAME = size(FEATURE.ROLE, plus: LENGTH, minus: LENGTH)`.

Everything else is passed over. A `let` that is no such number is unread: a statement
that uses its name is an error, and a dimension of its name is a warning, because it
could not be compared. Other tolerances are a warning. The part is not checked.

Two things are refused all the same: a word in the place of a unit that is none in
the version of the part (`1 inch` in Partdown 2), which would otherwise be read as a bare number, and a part of
more than 500 000 characters. Masses are in grams.

### 2.2 Values as JSON

An object with `values`, and optionally `points` and `tolerances`, each an object by
name. A point is `[r, z]`. A tolerance is `{"fit": "H7"}` or
`{"plus": 0.2, "minus": 0.1}` for +0.2 and −0.1. `NaN`, an infinite number, a value
that is itself a list or an object, and a file nested too deeply to read are refused.

### 2.3 Result

What PartDim returns: the list of measures (name, kind, points, value, printed text,
tolerance), the lines across the axis, the note, and from them a drawing in which every
annotation carries its name. Other tools refer to annotations by that name, so a name
is a contract: renaming a dimension is a breaking change of the text.

## 3. Grammar

The first line is the header. After it stands one statement per line. A line continues
while a bracket is open or if it ends in `=` or `,`. `//` outside a string starts a
comment. Productions marked `(* P *)` are proposed.

```ebnf
file       = "partdim" version { statement [ "when" expr ] } ;
version    = "0.1" ;
statement  = point | dim | cross | note
           | given | finish | view ;                           (* P *)

point      = "point" name "=" "[" expr "," expr "]" ;          (* [r, z] *)
dim        = "dim" name ":" measure { qualifier } [ string ] ;
measure    = length | diameter | angle
           | radius | chamfer | pitch ;                        (* P *)
length     = name "to" name ( "above" | "below" ) ;
diameter   = "dia" name ( "left" | "right" ) ;
angle      = "angle" name "from" name "to" name ;
cross      = "cross" ( "hidden" | "center" ) "at" expr "(" "dia" ":" expr ")" ;
note       = "note" string ;

qualifier  = "ref" | "digits" digit | "times" expr ;           (* P *)
radius     = "radius" name ;                                   (* P *)
chamfer    = "chamfer" name "from" name "to" name ;            (* P *)
pitch      = "pitch" name ;                                    (* P: of a pattern *)
given      = "given" ( "dia" name | name "to" name
           | "angle" name "from" name "to" name ) "by" string ; (* P *)
finish     = "finish" name "to" name "ra" expr ;               (* P *)
view       = "view" name ":" ( "section" | "end" ( "up" | "down" ) )
           | "view" name ":" "detail" name "radius" expr "scale" expr ; (* P *)

name       = letter { letter | digit | "_" } ;
string     = '"' { character | "{" name [ ":" format ] "}" | "%%c" } '"' ;
format     = [ "." ] [ digit ] ( "f" | "g" ) ;
expr       = either [ "if" either "else" expr ] ;
either     = both { "or" both } ;
both       = negation { "and" negation } ;
negation   = "not" negation | comparison ;
comparison = sum { ( "<" | "<=" | ">" | ">=" | "==" | "!=" | "in" | "not" "in" ) sum } ;
sum        = product { ( "+" | "-" ) product } ;
product    = factor { ( "*" | "/" ) factor } ;
factor     = "-" factor | number | text | "true" | "false" | "none" | name
           | function "(" [ expr { "," expr } ] ")"
           | "[" [ expr { "," expr } ] "]" | "(" expr ")" ;
function   = "sin" | "cos" | "tan" | "atan" | "sqrt" | "abs" | "min" | "max"
           | "round" | "first" ;
text       = '"' { character } '"' ;
```

`letter` is `a`–`z`, `A`–`Z`. Angles are in degrees. `a < b < c` compares both pairs.
`round(x, n)` keeps n decimals. `first(…)` is the first argument that is not `none`.
A `name` in an expression is a value of the part. A point must be declared above the
statement that uses it. The order of statements has no other meaning.

## 4. Statements

**`point A = [r, z]`** [today] names a position in the half section.

**`dim n: A to B below|above`** [today] is the axial distance |z(A) − z(B)|. The radii
only decide where the extension lines start. The order of A and B does not matter.

**`dim n: dia A left|right`** [today] is the diameter 2·r(A), its dimension line
standing beyond that end of the part.

**`dim n: angle P from Q to R`** [today] is the angle at P between PQ and PR, at most
180°, in either order of Q and R.

**String after a measure** [today] replaces the printed number. [proposed] `<>` in
the string stands for the measured value (`"SW <>"`), and a string without `<>` is
only allowed for a thread designation (D11).

**`cross hidden|center at z (dia: d)`** [today] draws a line across the axis of length
d, dashed or dash-dotted: a shoulder inside a bore, a boundary between two zones.

**`note "…"`** [today] adds one line to the note under the drawing. `{name:g}` inserts
a value, `%%c` is ⌀.

**`… when condition`** [today] makes any statement conditional. An inactive statement
is read but its names are not looked up.

**Tolerances** [today] are not written here. They belong to the part, not to one of its
drawings. They come with the values (§2) and the dimension of the same name prints
them: `Ø20 H7`, `30 ±0.2`, `40` with upper and lower deviation. A tolerance no dimension
shows is a warning. A dimension without one prints none; which general tolerance
applies is for the sheet to say. Dimension and tolerance of one name must measure the
same; only a program that knows the shape can check that (case `28`).

**`ref`** [proposed] marks an auxiliary dimension. It prints in parentheses, carries
no tolerance and does not count in D08 and D09.

**`digits n`** [proposed] sets the number of decimals. Without it: one decimal, as
today, and two where the size is fixed to the hundredth (1.25).

**`times n`** [proposed] prints `n x` before the value, for equal features.

**`given dia A by "table 1"`** [proposed] states that a size is fixed elsewhere: in
the note, by a standard, by symmetry. It draws nothing and satisfies D09. Real sheets
need it: a coupling whose bore stands in the note is complete, but only a reader
knows that.

**`dim n: radius A`** [proposed] is the radius of the profile arc through A.
**`chamfer P from Q to R`** prints `length x angle`. **`pitch h`** is the pitch
circle of pattern `h` in an end view.

**`finish A to B ra 3.2`** [proposed] puts a surface symbol on that edge.

**`view`** [proposed] adds an end view or an enlarged detail. Without any `view` the
drawing is the one longitudinal view of today.

## 5. Layout

The text gives the side; the renderer gives the position. [today]

1. Lengths of one side are sorted by value and each goes into the innermost row in
   which neither its line nor its text meets another. Chained lengths share a row.
2. Diameters of one side stand side by side, the smallest next to the part.
3. Angles stand outside their legs. The note stands below the lowest row.
4. Threads need no statement. They are drawn after ISO 6410-1: root line thin, limit of
   the thread thick.

Rule 2 does not look at text width yet, so a diameter with a long text can hit its
neighbour's extension line (case `14`). A conforming renderer must avoid this
**[proposed]**.

## 6. Constraints

A text is valid if, for every permitted input, it satisfies all of these. "Checked"
says whether the interpreter does so now. Messages of today are quoted as they are.

| Id | Rule | Checked | Message |
|---|---|---|---|
| D01 | A dimension named like a value, ignoring case, measures that value (a part with both `d` and `D` is matched by exact spelling; ±0.01, more at an angle with very short legs); a value that is no finite number, such as the text `"30"`, is an error | yes | `das Maß „l“ misst 29, der Wert ist 30` |
| D02 | Every point used is declared above | yes, active statements only | `kein Punkt „Q“` |
| D03 | Every statement matches the grammar | yes | `„dim l: A to B left“ ist nicht zu lesen` |
| D04 | The file holds only PartDim statements | yes | `„let“ ist keine Anweisung von PartDim` |
| D05 | No text meets another text, the outline, the axis or a foreign dimension line | separate run over all choices | `„d“ trifft „linie da“` |
| D06 | Among active statements each point and each dimension name occurs once, ignoring case | yes | `das Maß „l“ gibt es schon` |
| D07 | A measure is not degenerate: length and diameter > 0, legs of an angle not collinear | yes | `das Maß „w“ misst nichts` |
| D08 | No size is fixed twice: no closed chain without a `ref` | no | `dimension "rest" closes the chain l, b; mark one of them ref` |
| D09 | Every size of the shape is fixed by a dimension, a thread designation or `given` | no | `the shape has sizes no dimension gives: diameter 26, position z = 12` |
| D10 | Every measured point lies on the outline | no | `dimension "t" ends at Q [7, 12], which is not on the shape` |
| D11 | A replacing text does not hide the value | no | `dimension "da": the text replaces the measured value; use <> for it` |
| D12 | The printed number equals the value; rounding must be asked for with `digits` | no | `dimension "b" is 1.25 but prints as 1.2; add digits 2` |
| D13 | Names are ASCII | yes | `„dim maß: …“ ist nicht zu lesen` |
| D14 | A placeholder in a string is well formed | yes | `„{x:e}“ ist kein Platzhalter` |
| D15 | The first line names the language and a version the interpreter knows | yes | `eine PartDim-Datei beginnt mit „partdim 0.1“` |

D01 to D04, D06, D07 and D13 to D15 are errors. D08 to D12 should start as warnings,
because existing texts were written without them. D05 is a finding per choice of
inputs.

### 6.1 Deciding D08 and D09

Take as unknowns the axial positions zᵢ and radii rⱼ of the profile's corners, plus
each thread's depth. Equal coordinates are one unknown; r = 0 is known; one zᵢ is held.
Every dimension without `ref`, and every `given`, is one equation:

- length: z_B − z_A = v; diameter: 2·r_A = v;
- angle: linear in small changes of its three points (one row of the Jacobian).

Add them in the order of the text. If the rank does not grow, the dimension violates
D08. At the end, an unknown whose unit vector is not in the row space violates D09.

A trial of this method, without thread depths, gave the expected verdicts on the
conformance cases. On three real turned parts D08 never fired. D09 fired on all three,
because part of their sizes stands only in the note; hence `given`.

Limits: two sizes that are equal by coincidence for one input look like one. Run the
check over several inputs and report a violation if any of them shows it.

## 7. Relation to standards

Only the rules PartDim relies on. The standards themselves were not at hand for this
draft; verify every line against the current text before a release.

| Topic | Standard | Confidence |
|---|---|---|
| Auxiliary dimensions in parentheses, without tolerance | ISO 129-1 | high |
| Each size indicated once, no closed chain | ISO 129-1, general practice | medium: wording to be checked |
| Thread: crest thick, root thin, limit of full thread thick; end view about ¾ circle | ISO 6410-1 | high |
| General tolerances for lengths and angles, classes f, m, c, v | ISO 2768-1 | high |
| Geometrical general tolerances: ISO 2768-2 replaced by ISO 22081 | – | medium |
| Surface texture symbols: ISO 1302 replaced by ISO 21920-1 | – | medium |
| Decimal comma on drawings (today a point is printed) | ISO 129-1 | low |

A part with a bore is drawn as a full section: the cut faces hatched, behind them the
visible edges of the bore at its end faces and shoulders. A solid part is drawn from
outside, unhatched. Edges and hatching follow from the form; the text states neither.

## 8. Conformance

`conformance/*.dim` are complete PartDim files. The part each one belongs to stands in
`conformance/parts/`, as Partdown or as JSON values. The comment lines at the top say
what must happen:

```
// expect: ok | error <id> | finding <id>
// status: today | proposed
// message: …          part of the message
// today: accepted | rejected | crash <type>     (only for proposed)
// part: ring.part     the part in conformance/parts
// set: l=35           other values for its inputs
// needs: host         only a host that takes the shape or draws can tell
```

`python conformance/run.py` runs them against the interpreter of this repository,
which reads the values, the points and the statements, but neither knows the shape nor
draws. `--host MODULE` runs all of them against a host that does both. For a proposed
case it verifies that the interpreter still behaves as `today` says; when the rule is
implemented the case fails there and its header is changed to `status: today`.
