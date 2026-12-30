# Open questions

Where the language could still go either way. Each question says how it is
today, so that there is something to disagree with.

## 1. Beside Partdown, or inside it?

PartDim measures **named points** with a radius and a position. A Partdown part
has named frames and faces instead.

- *Today:* a `dim` block in a part text whose `shape` block is a small language
  of its own for turned parts.
- *Alternative:* a file beside a real Partdown part that refers to its frames and
  faces, so that any Partdown part can get a drawing.
- *What we need to know:* are frames enough to place dimensions, or does a
  drawing need points a solid has no reason to name?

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

- *Today:* to the part. The drawing, the 3D view and STEP AP242 read the same
  statement, and the dimension of the same name prints it.
- *Against:* a drawing for the customer and one for the workshop may want to show
  different ones.

## 6. More than one view

`view` is only sketched. How does a dimension say which view it stands in, and
what does a part look like that is not turned?
