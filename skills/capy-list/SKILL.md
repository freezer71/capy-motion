---
name: capy-list
description: Capy List — shows what Capy Motion already has on this machine — the videos taken apart (analyses), their export packages (export/, export.zip, selections, transposition packages) and the videos made from them (reproductions, transpositions), each with its absolute path, size and format. Use it whenever the user asks what has been analyzed or exported, where an export is, which videos were made, says "/capy-list", "list my exports", "where are my analyses?", "quels films j'ai exportés ?", "liste les exports", "où est l'export de …", even if they do not name the skill. Requires the capy-motion skill installed next to it.
---

# Capy List — what is already there

```
/capy-list [analyses | exports | videos] [part of a name]
```

Examples:

```
/capy-list                  # everything
/capy-list exports          # only the analyses that have an export package
/capy-list videos launch    # the videos made, whose name contains "launch"
```

## The toolbox

The `capy` toolbox lives in the `capy-motion` skill, installed next to this one:

```bash
CAPY="<folder of this skill>/../capy-motion/scripts/capy.sh"
[ -x "$CAPY" ] || CAPY="$HOME/.claude/skills/capy-motion/scripts/capy.sh"
```

If neither exists, say that `capy-motion` must be installed (`npx skills add freezer71/capy-motion`) and stop.

## Workflow

1. Run it, passing the user's words through (`analyses`, `exports`, `videos`, a name):

   ```bash
   $CAPY list [analyses|exports|videos] [name]
   ```

   It looks in the global folder `~/capy-motion/` (or `$CAPY_HOME`), where every analysis and video goes, wherever it was made; then in `./capy-motion/` of the current folder and the older `./analyses/`, `./reproductions/`, `./transpositions/`. If it finds nothing, ask once whether the user kept some work in a project folder and run it again with `--root <that folder>`. Add `--all` when the user wants every video file of a production, not only the 3 most recent.

2. Show what it printed, without summarizing the paths away: every path stays **absolute and whole**, ready to copy. Group by analysis; for each one, its export packages; then the videos made. Say plainly when there is no export yet, and the command that would make one (`capy export <analysis> --zip`).

3. End with what can be done next, in one or two lines, only if it helps: `/capy-remake <name> [prompt]` to make a video from one of them, `capy review <analysis> <video>` to judge a video against its reference.

Do not open, move or delete anything: this skill only reads.
