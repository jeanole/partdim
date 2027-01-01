# Open questions

Where the language could still go either way. Each says how it is today, so that there is something to
disagree with.

## 1. Must every size be given?

- *Today:* sizes nothing determines are listed as `open`; `extra auto` adds them.
- *The gap:* on real parts some sizes stand in the note or in a standard, and are listed all the same.
- *Proposed:* a statement `given dia A by "note"` that says where a size stands. Helpful, or a chore that
  everyone switches off?

## 2. May a text hide the number?

- *Today:* yes, and nothing compares the two. In 0.3 `nominal(w, within: 1)` prints another number and does compare.
- *Proposed:* a text without `<>` only for a thread (D11).

## 3. Should a closed chain be an error?

- *Today:* added dimensions never close one; named ones may, silently.
- *Proposed:* an error unless one of them says `ref` (D08). Two sizes that are equal by chance can look
  like a chain.

## 4. How much should the text say about the place?

- *Today:* at most the side.
- *For more:* on a crowded drawing somebody wants to choose the row.
- *Against:* every position written down is wrong for the next size.

## 5. Where does the shape come from?

- *Today:* as data, a half section and its holes. For a `.part` file the command takes them off the solid
  PartUp builds, as far as the part is turned about z, with holes along or across z. It finds
  the names of holes by building the part without them.
- *The gap:* flats, pockets, holes past the axis are only counted, not dimensioned; the length of a thread.
- *Alternative:* the same for any STEP file.

## 6. Are two sheets enough?

- *Today:* `workshop` and `customer`, fixed.
- *Alternative:* names of one's own. Then a program cannot know what a sheet is for.

## 7. Where do tolerances belong?

- *Today:* to the part. The dimension of the same name prints the tolerance, so drawing and STEP AP242
  can come from one statement.
- *The gap:* a Partdown part cannot say all of them. PartUp 0.2.31 takes a fit on the wall of a hole and
  on the sides of an extruded circle. It refuses a fit on a revolved face, and does not build a part with
  deviations (`plus:`, `minus:`) yet. PartDim reads both. Lengths have no tolerance in Partdown so far;
  theirs come with JSON.
- *Alternative:* a fit or deviations written at the dimension. Then a size has two places that can
  contradict each other.
- *Also:* the sheet for the customer and the one for the workshop may want to show different ones.

## 8. Parts that are not turned

- *Today:* the draft [0.3](../SPEC-0.3.md) names places `[x, y, z]` and says in which view each dimension
  stands. Many points have to be written down.
- *The gap:* sizes by value (`dim l`), the list of open sizes and `extra auto` are only in 0.2.
- *Alternative:* faces and edges of the part by the names Partdown gives them.

## 9. Single holes turned into a section

- *Today:* a section of 0.3 may bend once, at an axis. Each half shows what lies in it.
- *The gap:* a ring with two kinds of taps, or a vent that lies in neither half.
- *Proposed:* `fold: [tap_3, vent]` turns single holes into the picture. Right only where the body around the hole is the
  same all the way round, and where two of them do not partly cover each other; mostly only a program with the
  solid can tell.
