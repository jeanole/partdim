# Open questions

Where the language could still go either way. Each question says how it is
today, so that there is something to disagree with.

## 1. What can a dimension start from?

*Decided:* PartDim is a file of its own beside the part, not a block inside it. A
Partdown part stays an ordinary Partdown file.

PartDim measures **named points** with a radius and a position. A Partdown part has
named frames and faces instead.

- *Today:* the drawing states its points itself, from the values of the part. A
  point can therefore miss the solid, and nothing notices unless the dimension is
  named after a value.
- *For more:* a dimension that starts at a frame or a face of the part. It would
  follow the solid by itself.
- *What we need to know:* are frames enough to place dimensions, or does a drawing
  need points a solid has no reason to name? And who computes where a face lies,
  since the interpreter does not build the solid?

## 2. How much should the text say about the place?

- *Today:* only the side, `above`, `below`, `left`, `right`.
- *For more:* on a crowded drawing somebody wants to choose the row.
- *Against:* every position written down is wrong for the next size.

## 3. Must every size be given?

A complete drawing gives each size once. That can be computed
([how](../SPEC.md#61-deciding-d08-and-d09)). On real parts it complains, because
part of the sizes stands in the note or in a standard.

- *Proposed:* a statement `given dia A by "note"` that says where a size stands.
- *Question:* helpful, or a chore that everyone switches off?

## 4. May a text replace the measured number?

- *Today:* yes, and nothing compares the two.
- *Proposed:* `<>` stands for the number (`"SW <>"`), and a text without it is
  only allowed for a thread.

## 5. Where do tolerances belong?

- *Today:* to the part. The dimension of the same name prints the tolerance, so
  drawing and STEP AP242 can come from one statement.
- *The gap:* a Partdown part cannot say all of them. PartUp 0.2.31 takes a fit on the
  wall of a hole and on the sides of an extruded circle. It refuses a fit on a
  revolved face, and does not build a part with deviations (`plus:`, `minus:`) yet.
  PartDim reads both. Lengths have no tolerance in Partdown so far; theirs come with
  JSON values.
- *Alternative:* a fit or deviations written at the dimension. Then a size has two
  places that can contradict each other.
- *Also:* a drawing for the customer and one for the workshop may want to show
  different ones.

## 6. More than one view, and parts that are not turned

`view` is only sketched. How does a dimension say which view it stands in, and
what does a part look like that is not turned? A point `[r, z]` has no meaning there.

## 7. How does a drawing find its part?

- *Today:* by the file name, `bush.dim` and `bush.part`, or with `--part`.
- *Alternative:* the drawing names its part in the text. One part could then have
  several drawings, for the customer and for the workshop, without an option.
