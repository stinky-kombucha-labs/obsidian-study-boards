---
name: study-board-canvas
description: Turns a study note (markdown: course notes, lab write-ups, docs) into one big Obsidian Canvas board that the reader uses instead of the note. Builds from big to small entities, one frame per topic, every command taken apart line by line with the parts to change for other cases marked in pink, and the reader's own questions answered next to the element they ask about. Use when someone asks for a board, canvas, map, flowchart or «схема» from a note, or wants their own question cards on an existing board answered.
---

# Study board canvas

You write a JSON spec from the note; `boardkit` does the layout, sizes, arrows and checks.
Spec reference: `docs/spec.md` in the boardkit repo. Full example: `examples/ntfs/board.json`.

## 0. Setup (once)

```bash
pip install git+https://github.com/stinky-kombucha-labs/obsidian-study-boards
python -m boardkit.build --help
```

If the repo is already cloned, skip the install and run the commands from the clone's folder.

## 1. Read the note

List, before writing anything:
- every entity, from the biggest to the smallest (for NTFS: disk → volume → system files → $MFT → one record →
  attributes and streams). The board explains each one before any later card uses it;
- every command, script or query, line by line;
- every question the person wrote into the note, in any language («I don't get this», «why a special tool?»).
  Each one becomes a red card next to the element it is about, with the answer under the quote;
- every screenshot and the fact it shows. Check the note's text against them. When a screenshot contradicts
  the text, the screenshot wins, and the board states what it shows;
- every value that exists only on the machine the note was written on (an Id, a count, a flag, a timestamp
  from a lab). Don't guess it. Give the reader a card with the command or the output folder that shows it.

## 2. Plan the board

- **Part 1 · structure**, top to bottom, from big to small. One frame per level or per group of levels.
- **Part 2 · the practical topics** as columns when they are parallel (three kinds of evidence, three tools…).
  Every topic is its own frame, so the reader can stop at one frame and understand it without the rest.
- **Part 3** for comparisons and «why do I need this» questions.
- Add as many parts as the note needs. A note about one tool can go: the problem it solves → how the tool is
  built → its config files, including writing your own → running it locally → running it remotely → where
  each answer sits in its output.
- Frame labels say what the frame is about («⏱️ Timestamps · which files changed during the attack»),
  because labels stay readable when the board is zoomed out.
- Use the width. Inside a frame the reader goes left to right: concept → command → its lines → pieces → result.
  Never stack the concept card above the command.

## 3. Write the cards

- Headings carry the fact itself: «FTK Imager shows what Explorer hides: $Boot, $LogFile, $MFT», not
  «Screenshot: FTK Imager», «Result» or «Line 1».
- Full sentences under the heading. Explain each term where it first appears.
- Describe things in general terms: no references to a course, a lab or its specific story. Examples stay
  generic (`tool.exe`, «a Temp folder»).
- Every command is a `command` block. Each line gets its pieces explained in order, and **a piece the reader
  changes for their own case gets `edit`** (pink, bold). After the result add `cases`:
  - `change` (pink): «nothing printed → the file isn't in Downloads, change line 1», with the edited line;
  - `check` (neutral): «still nothing → run as administrator», «too many results → most are normal files».
  Ask yourself what the reader will see when they run the command on a real host, and what they change then.
- Repeat a piece's explanation in every command that uses it: each frame must stand on its own.
- Colors carry meaning, keep them consistent: cyan / orange / purple for the note's main kinds of things,
  yellow for commands, green for results, red for questions, pink for what to change.
- Write `$` as is; the builder escapes it (Obsidian turns `$…$` pairs into math).
- Screenshots from the note may stay on a board that lives only in the reader's own vault. Put each one in a
  card whose heading states the fact it proves, and add the picture's ratio to `images` (`docs/spec.md`).
  Never publish screenshots from paid courses or other people's material (a public repo, a shared page).
- Leave the note's credentials and lab addresses off the board. Write `<password>` and show the safe way to
  enter it.

## 4. Build and check

```bash
python -m boardkit.build board.json "<vault>/<folder>/_maps/<Name>.canvas"
python -m boardkit.preview "<vault>/<folder>/_maps/<Name>.canvas" /tmp/board.html --check
```

- `problems: none` is required: no overlapping cards, nothing sticking out of a frame.
- `text doesn't fit: none` is required. If a card is listed, widen it (`w`) or split it. A table with long
  cells wraps in ways the estimate misses, and widening may not help. Then set `h`, and lower it again if the
  screenshot shows a lot of empty space.
- Take a look: `--png /tmp/board.png --zoom 0.12` for the whole board, `--zoom 0.45 --at X,Y` for one frame.
  Fix arrows that cut through cards with `sides`.
- Link the board from the folder's index note.

## 5. The reader's own questions

The reader may add red cards with arrows to any element in Obsidian and ask you to answer them. Read the
`.canvas`, find cards with 16-character hex ids, write the answer into the same card under the question,
in the reader's language if the question is not in English. Rebuilding the board keeps these cards.
