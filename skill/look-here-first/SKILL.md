---
name: look-here-first
description: A pre-publish checklist for videos, Shorts and posts that learns from every mistake the user catches. Ranks the user's checks for this piece (opening hook, audio, caption spelling, personal info on screen, placeholder text, glitch frames, title and thumbnail, links, end screen, chapters, music rights, plus anything they've added), works through them against the final files, and builds a dark HTML page of the places that need a human look. When the user reports something that got past it, records it so future runs check for it. Use when the user says "look here first", "pre-publish check", "check my video before I post", "run my checklist", "what should I double-check", or reports a mistake to remember ("we missed this", "remember this for next time", "put that on my checklist"). NOT a substitute for the user watching the finished piece, and NOT for fixing what it finds (that's normal editing).
---

# look-here-first

Mistakes that reach an audience tend to repeat. This skill keeps the user's own checklist, applies it before each
release, and adds to it whenever something gets through.

```bash
H="python3 ${CLAUDE_CONFIG_DIR:-$HOME/.claude}/skills/look-here-first/lookhere.py"
$H --help
```

## The checklist file

It's at `$LOOK_HERE_FIRST_FILE`, or `~/.config/look-here-first/misses.json` by default (`$H where` prints it). The first
run copies `starter-misses.json` there; after that the file is the user's and the skill never replaces it, including
on reinstall. Each save leaves the prior copy as `misses.json.bak`. Change it with `$H learn`, or by hand if the user
asks.

## Running a check

1. **Gather the finals.** Ask what's being released (long video, Short, post) and where the exported files and text
   are: video, thumbnail, title, description or caption, plus any script or notes.
2. **Rank the checks.** `$H check --kind <kind> --plan <notes file>` (or `--plan -` with text on stdin). Kinds are
   plain words; checks marked `any` always apply. Checks the plan mentions, and checks that have let things through
   before, come first.
3. **Work each check** on the exported files, not the project file or a preview:
   - For a moment in the video, save a frame with `$H still <video> <time> <file.jpg>` (needs ffmpeg) and open it
     yourself.
   - For text, read the title, description, captions and post copy in full.
   - For links, open them if you can; otherwise list them for the user.
   - For sound, you can't listen: give the user the times to listen at.
4. **Record a result per check:** OK, PROBLEM (time or place, and what you saw), DOESN'T APPLY, or COULDN'T CHECK
   (with the reason). Only call something OK if you looked at it. A problem that fits no check is still a PROBLEM.

## The review page

If there are problems, write `spots.json` (format in `$H --help`): each spot gets a time or a label such as
"Thumbnail", the check id, a short note that says exactly what's wrong and where on screen, and any frames. Keep it to
the handful that matter; the page refuses more than 10 unless `--max` is raised.

```bash
$H page <folder>/spots.json <folder>/before-you-publish.html
```

The page won't overwrite an existing file, so use a new name for a second run. Open it for the user and give the
path. If nothing came up, tell them that in a sentence instead of building a page. The page embeds frames of their
content, so it stays on their machine unless they choose otherwise.

## When something got through

The user tells you about a problem after release, or one the page didn't show. In that turn:

- Check whether an existing check covers it. If so, record it:
  `$H learn <id> --missed "what happened and where"`
- If not, write a new check broad enough to catch the whole family of that mistake, not only this instance:
  `$H learn <new-id> --name "..." --look-for "..." --where "..." --missed "..." [--kinds ...] [--keywords ...] [--weight N]`
- If the page flagged something the user says was fine, lower that check's `--weight`; 0 turns it off but keeps its
  history.
- Tell the user in one line what changed on their checklist.

`--missed` notes get today's date in front unless they already start with one.

## Ground rules

- Look at frames and text directly; a helper's summary is a lead to follow up, not a result.
- Say what you didn't check. A page being built doesn't mean the video is fine.
- Don't delete the user's checks or their history, and don't overwrite their file with the starter.
- Keep it light: save single frames, never re-export the video.
