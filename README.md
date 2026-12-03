# look-here-first: stop shipping the same video mistake twice

Before you publish, say "look here first" to Claude Code. It goes through your checklist against the finished
video (or Short, or post), reading the exported frames and text itself, and gives you a short dark HTML page of the
places that need a human look, each with its timestamp, a frame, and a note on what's wrong.

When something slips past it anyway, tell Claude. It gets added to your checklist, and every later run checks for it.

- **Useful on day one:** 14 starter checks drawn from common publishing advice: a strong opening, audio levels,
  caption spelling and readability, personal info on screen, leftover template text, glitch frames, vertical crops,
  title and thumbnail, end screen, links, chapters and music rights.
- **Learns your mistakes:** each one you report is logged with what happened, and checks that have failed you before
  move up the list.
- **Yours to keep:** the checklist lives in `~/.config/look-here-first/misses.json`, outside the skill, so updates and
  reinstalls never touch it.
- **Local:** Python standard library only, no network, no API keys. ffmpeg is optional (for saving frames).

It points you at the risky spots. It doesn't replace watching the final cut.

Built by Jason Cumbers.

## Install

Requires [Claude Code](https://claude.com/claude-code) and Python 3. macOS or Linux.

```bash
git clone https://github.com/jasoncumbers/claude-video-look-here-first.git
cd claude-video-look-here-first
./install.sh
```

This copies one folder: `~/.claude/skills/look-here-first/` (or into `$CLAUDE_CONFIG_DIR` if you set it). Your
checklist is made from the starter list the first time the skill runs. Optional: `brew install ffmpeg` (or your
package manager) so Claude can pull frames from the video.

## Use

In a new Claude Code session:

```
look here first on ~/Videos/final-export.mp4, description is in description.txt
run my checklist on this Short before I post it
a typo in the lower third at 3:12 got through, remember it for next time
```

Or run the helper yourself:

```bash
python3 ~/.claude/skills/look-here-first/lookhere.py check --kind long --plan script.md
python3 ~/.claude/skills/look-here-first/lookhere.py learn typo-in-lower-third --name "Typo in a lower third" \
  --look-for "every name and title spelled right" --where "every lower third" --missed "guest's name misspelled at 3:12"
python3 ~/.claude/skills/look-here-first/lookhere.py --help
```

To keep your list somewhere else (a synced folder, a repo), set `LOOK_HERE_FIRST_FILE` to its path.

## Uninstall

```bash
./uninstall.sh
```

Your checklist stays in `~/.config/look-here-first/`; delete that folder too if you don't want it.

## License

MIT. See [LICENSE](LICENSE).
