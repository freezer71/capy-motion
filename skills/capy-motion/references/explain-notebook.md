# The genre "notebook": a hand draws, then the drawing comes alive

For a tutorial, a method, a "why" answered step by step, a lesson that must feel close. 25 to 60 s, no voice needed. One follows the pen: the order of the strokes **is** the explanation. The rules of `explain-flat.md` on figures, mechanisms and checks hold here too.

```bash
$CAPY explain init <folder> --genre notebook [--format 9:16]
$CAPY explain render <folder> --stills 0,1.5,3 --sheet   # look at: the tip on the line, each change of tool, the middle of each camera move
$CAPY explain check <folder> ; $CAPY explain render <folder>   # 30 frames a second, soundtrack built from the strokes
```

Read `notebook.js` (the calls) and the finished film `examples/boat-notebook`. **Take its way of staging, nothing else**: not its squared paper, its striped sleeve, its watercolour sea nor its colours.

## 1. Find the turn

A notebook film is worth it when the drawing **does something the viewer did not expect**: the block that sinks, the same steel that floats. Write one line: *what is drawn, what happens when it comes alive, what one then writes about it*. A step that only adds a caption to a drawing that never moves belongs to a slide.

Three to five steps, each with the same breath: **draw it** (1 to 2 s) → **let it live** (1 to 2 s, the hand gone) → **write what it showed** (3 to 6 words). The words come after the event, never before: they would give it away.

## 2. Choose the look from the subject

Four lines before any code:

- **whose notebook is it?** a sailor, a baker, a botanist, a child, an engineer: it gives the paper (`plain`, `grid`, `lines`, `dots`, and its colour: white, cream, kraft, slate), the sleeve (`sleeve: [colour, stripes]`), the desk, `left: true` if you like;
- **tools**: `pen`, `pencil`, `marker`, `brush`. One main tool; the second only where it means something;
- **colours**: the ink, two colours of matter at most, one accent kept for the verdicts (it sinks, it floats). Watercolours multiply over the paper: choose them lighter than you want them;
- **skin**: `skin: "#…"`, any you like. It is a drawn hand, not somebody's.

## 3. Write the score first

Every step returns `{ a, b }` (start, end) and may be given as the start of the next: `const a = ink(1.2, …); write(a, …)`. The hand travels between them; a pen changes in the hand only out of the frame.

| Call | What it draws |
|---|---|
| `ink(start, points or [points, points…], { w, col, closed, d, tool })` | smooth lines; `[x, y, true]` is a corner, `sides([…])` makes them all corners, `rectangle(x, y, w, h)` |
| `write(start, "words", x, y, size, { al, col })` | handwriting, with accents; `widthOf(words, size)` measures |
| `hatch(start, region, { gap, angle })`, `wash(start, region, colour)` | shading, watercolour laid by the brush; `hand: false`: it spreads alone; `cover: true`: hides what is under |
| `underline(start, line or word(line, "part"))`, `mark(start, over(word(line, "part")))` | underlined, highlighted |
| `ring`, `arrowTo`, `strike`, `tick`, `crossOut` | around what matters, towards, crossed out, right, wrong |

Options of every step: `d` (its length, otherwise from the length of the line), `hand: false`, `until` (gone after that second), `z` (order, negative: under), `sound: false`.

Speeds that look human: 3 to 4 short words a second at most, 0.2 s between two close steps, 0.6 s before something far. The kit refuses two steps at once, a crossing that is too fast, a tool changed without time: **start the step later, do not shorten the drawing**.

What is on the page before the film starts has a negative start (`ink(-9, …, { hand: false, d: .1 })`). **The first frame shows the subject already drawn, and the hand at work**: never a blank page.

Sounds come by themselves (`scratch` `pencil` `marker` `brush`). Add those of what lives (`splash`, `thud`, `pop`…), `page` when the camera travels, and a small tune: `tune(bpm, "C4 G4 E5 .", from, to)`, stopped while the important thing happens.

## 4. Stage it

- **One large page, a camera that travels**: `notebook(seconds, [[second, [centre x, centre y, zoom]], …], { under, over })`. One area of the page per step, about one frame wide. Close in on the part that acts. At the end, move back: the whole page is the summary. Draw its edges with `book({ page: [x, y, w, h], desk })`.
- **Come alive**: `group((t) => ({ x, y, r, sx, sy, at: [centre], a }), () => { …steps… })` moves what was drawn in it. For what changes shape (a level, a membrane, a spring), draw it in `over(t, view)` with `sketch(t, points)` and `aquarelle(points, colour)`: same ink, same life. **Every quantity comes from one state**: the water rises by what is pushed aside, not by a number chosen by eye.
- **Let go of the hand**: while the thing acts, the hand is out of the frame. It is also when one looks.
- **The arm hides** what is below and to the right of the tip. Draw from the top left to the bottom right, and nothing important under the sleeve.
- **Leave traces**: the shape before, dashed; the first figure, crossed out, the new one under it. This is what a page does better than a screen.
- The rule comes last, in one sentence, large, with its key words highlighted, held 1.2 s.
- A page is not a font: 5 to 8 lines of writing in the whole film, written at size 56 or more (with the zoom counted).

Tall frames (9:16): steps go down the page; keep words between 12% and 80% of the height.

## 5. Check

`check` reads the handwriting as words (cut, over one another) and sees the hand as part of the picture: a "flash" where the hand works usually means that it **moves too fast** or jumps. Give the step more time; do not hide the hand. A word left half in the frame while the camera rests is an error: move the camera or the word.

Look yourself, at full size: the tip on its line, the fingers on the pen at the ends of long strokes, each letter you added, the frame in the middle of every camera move, and what the arm hides at the moment one needs it. It does not hear: say that the sound was built by calculation, not listened to.
