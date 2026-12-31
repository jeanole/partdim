# Open questions

Where the language could still go either way. Each says how it is today, so that there is something to
disagree with.

## 1. Must every size be given?

- *Today:* sizes nothing determines are listed as `open`; `extra auto` adds them.
- *The gap:* on real parts some sizes stand in the note or in a standard, and are listed all the same.
- *Proposed:* a statement `given dia A by "note"` that says where a size stands. Helpful, or a chore that
  everyone switches off?

## 2. May a text hide the number?

- *Today:* yes, and nothing compares the two.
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

- *Today:* as data, a half section and its holes. A program with a solid has to read them off its faces.
- *Alternative:* a common tool that does that for a STEP file.

## 6. Are two sheets enough?

- *Today:* `workshop` and `customer`, fixed.
- *Alternative:* names of one's own. Then a program cannot know what a sheet is for.

## 7. Parts that are not turned

A point `[r, z]` has no meaning there. What would take its place: a view and a point in it, or only faces
and frames?
