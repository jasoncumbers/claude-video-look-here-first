#!/usr/bin/env python3
"""look-here-first: a pre-publish checklist that learns from every miss you catch.

    python3 lookhere.py where                          path of your checklist (created from the starter on first use)
    python3 lookhere.py list                           all checks, highest weight first (weight 0 = off)
    python3 lookhere.py check [--kind K] [--plan FILE|-] [--json]
                                                       the checks for one piece of content, most important first.
                                                       --kind keeps checks for that kind (long, short, vertical, ...)
                                                       plus every "any" check. --plan reads a script, outline, notes or
                                                       description and ranks the checks it mentions higher.
    python3 lookhere.py learn <id> --missed "what slipped through"     record a miss on an existing check
    python3 lookhere.py learn <id> --name "..." --look-for "..." --where "..." [--missed "..."]
                         [--how "..."] [--weight N] [--kinds a,b] [--keywords a,b]
                                                       add a new check (or, for an existing id, change those fields)
    python3 lookhere.py still <video> <time> <out.jpg>  save one frame (time as 83.5, 1:23 or 1:02:03); needs ffmpeg
    python3 lookhere.py page <spots.json> <out.html> [--max 10]
                                                       build a dark HTML review page from the spots you flagged
    python3 lookhere.py --selftest

Checklist location: $LOOK_HERE_FIRST_FILE if set, else $XDG_CONFIG_HOME/look-here-first/misses.json
(default ~/.config/look-here-first/misses.json). It lives outside the skill, so reinstalls leave it alone. Each save
copies the previous file to misses.json.bak first.

spots.json, the input to `page`:
    {"title": "My video", "spots": [
        {"time": "1:23", "check": "personal-info", "note": "A chat notification pops up, bottom right.",
         "images": ["frames/0123.jpg"]},
        {"time": null, "label": "Description", "check": "links-work", "note": "The sponsor link has no tag."}]}
    Image paths are relative to spots.json. Timed spots are ordered by time; untimed ones follow as given.

Standard library only; no network access.
"""
import base64
import datetime as dt
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
STARTER = HERE / "starter-misses.json"
ID_OK = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
WEIGHT = 60
PAGE_LIMIT = 10


# --------------------------------------------------------------------------------------- checklist file
def checklist_file():
    override = os.environ.get("LOOK_HERE_FIRST_FILE")
    if override:
        return Path(override).expanduser()
    cfg = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(cfg).expanduser() / "look-here-first" / "misses.json"


def read_checklist():
    """Return the user's checklist, creating it from the starter only if it doesn't exist yet."""
    f = checklist_file()
    if not f.exists():
        f.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(STARTER, f)
        print(f"(created your checklist from the starter: {f})", file=sys.stderr)
    try:
        data = json.loads(f.read_text())
    except json.JSONDecodeError as e:
        sys.exit(f"REFUSED: {f} isn't valid JSON ({e}). Repair it, or copy {f.name}.bak back over it.")
    if not isinstance(data.get("checks"), list):
        sys.exit(f"REFUSED: {f} has no \"checks\" list")
    return data


def write_checklist(data):
    f = checklist_file()
    f.parent.mkdir(parents=True, exist_ok=True)
    if f.exists():
        shutil.copyfile(f, f.with_name(f.name + ".bak"))
    fd, tmp = tempfile.mkstemp(dir=f.parent, prefix=".misses-", suffix=".json")
    with os.fdopen(fd, "w") as out:
        out.write(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    os.replace(tmp, f)


# --------------------------------------------------------------------------------------- small helpers
def clock(seconds):
    s = int(seconds + 1e-6)
    h, m, s = s // 3600, (s % 3600) // 60, s % 60
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def to_seconds(text):
    """'83.5', '1:23' or '1:02:03' -> seconds; anything else raises ValueError."""
    t = str(text).strip()
    if not re.fullmatch(r"\d+(\.\d+)?|\d+:\d{1,2}(\.\d+)?|\d+:\d{1,2}:\d{1,2}(\.\d+)?", t):
        raise ValueError(f"not a time: {t!r} (try 83.5, 1:23 or 1:02:03)")
    total = 0.0
    for part in t.split(":"):
        total = total * 60 + float(part)
    return total


def tokens(text):
    return set(re.findall(r"[a-z0-9][a-z0-9'-]*", text.lower()))


def mentions(check, lower, toks):
    found = []
    for k in check.get("keywords", []):
        k = k.lower().strip()
        if k and ((" " in k and k in lower) or k in toks):
            found.append(k)
    return found


def rank(check, found):
    return int(check.get("weight", WEIGHT)) + 10 * min(len(check.get("misses", [])), 3) + (15 if found else 0)


def for_kind(check, kind):
    if not kind:
        return True
    kinds = [k.lower() for k in check.get("kinds") or ["any"]]
    return "any" in kinds or kind.lower() in kinds


def csv(s):
    return [x.strip() for x in s.split(",") if x.strip()]


# --------------------------------------------------------------------------------------- commands
def do_where():
    f = checklist_file()
    print(f if f.exists() else f"{f} (doesn't exist yet; created from the starter on first use)")


def do_list():
    data = read_checklist()
    rows = sorted(data["checks"], key=lambda c: -int(c.get("weight", WEIGHT)))
    print(f"{len(rows)} checks in {checklist_file()}")
    for c in rows:
        w = int(c.get("weight", WEIGHT))
        n = len(c.get("misses", []))
        print(f"  {'off' if w <= 0 else w:>4}  {c['id']:<24} {c['name']}" + (f"  (slipped through {n}x)" if n else ""))


def do_check(kind=None, plan=None, as_json=False):
    data = read_checklist()
    text = ""
    if plan == "-":
        text = sys.stdin.read()
    elif plan:
        pf = Path(plan).expanduser()
        if not pf.is_file():
            sys.exit(f"REFUSED: no plan file at {pf}")
        text = pf.read_text(errors="replace")
    lower, toks = text.lower(), tokens(text)
    items = []
    for c in data["checks"]:
        if int(c.get("weight", WEIGHT)) <= 0 or not for_kind(c, kind):
            continue
        found = mentions(c, lower, toks) if text else []
        items.append({"id": c["id"], "name": c["name"], "rank": rank(c, found), "look_for": c.get("look_for", ""),
                      "where": c.get("where", ""), "how": c.get("how", ""), "missed_before": len(c.get("misses", [])),
                      "latest_miss": (c.get("misses") or [None])[-1], "plan_mentions": found})
    items.sort(key=lambda r: -r["rank"])
    if as_json:
        print(json.dumps({"checklist": str(checklist_file()), "kind": kind, "items": items}, indent=1, ensure_ascii=False))
        return
    print(f"{len(items)} checks" + (f" for '{kind}'" if kind else "") + f", most important first ({checklist_file()})")
    for n, r in enumerate(items, 1):
        notes = []
        if r["missed_before"]:
            notes.append(f"slipped through {r['missed_before']}x")
        if r["plan_mentions"]:
            notes.append("in your plan: " + ", ".join(r["plan_mentions"]))
        print(f"\n{n:>2}. {r['name']}  [{r['id']}]" + (f"  - {'; '.join(notes)}" if notes else ""))
        print(f"    Look for: {r['look_for']}")
        print(f"    Where:    {r['where']}")
        if r["latest_miss"]:
            print(f"    Latest miss: {r['latest_miss']}")
    print("\nFor each: OK, PROBLEM (time or place + what you saw), DOESN'T APPLY, or COULDN'T CHECK (say why).")


LEARN_FLAGS = ("--missed", "--name", "--look-for", "--where", "--how", "--weight", "--kinds", "--keywords")


def do_learn(args):
    if not args or args[0].startswith("-"):
        sys.exit("usage: learn <id> --missed \"...\"  |  learn <id> --name ... --look-for ... --where ...")
    cid = args[0].strip()
    if not ID_OK.match(cid):
        sys.exit(f"REFUSED: id {cid!r}: lowercase letters, digits and dashes only (e.g. typo-in-lower-third)")
    opts, i = {}, 1
    while i < len(args):
        if args[i] not in LEARN_FLAGS or i + 1 >= len(args):
            sys.exit(f"REFUSED: unexpected {args[i]!r}; each of {' '.join(LEARN_FLAGS)} takes a value")
        opts[args[i][2:].replace("-", "_")] = args[i + 1]
        i += 2
    if "weight" in opts:
        try:
            opts["weight"] = int(opts["weight"])
        except ValueError:
            sys.exit("REFUSED: --weight must be a whole number (0 turns the check off)")
    miss = opts.get("missed")
    if miss and not re.match(r"^\d{4}-\d{2}-\d{2}", miss):
        miss = f"{dt.date.today().isoformat()}: {miss}"
    data = read_checklist()
    existing = {c["id"]: c for c in data["checks"]}
    if cid in existing:
        c = existing[cid]
        if not opts:
            sys.exit("REFUSED: nothing to record; pass --missed \"...\" or a field to change")
        if miss:
            c.setdefault("misses", []).append(miss)
        for k in ("name", "look_for", "where", "how", "weight"):
            if k in opts:
                c[k] = opts[k]
        if "kinds" in opts:
            c["kinds"] = csv(opts["kinds"]) or ["any"]
        if "keywords" in opts:
            c["keywords"] = csv(opts["keywords"])
        write_checklist(data)
        print(f"learn: {cid} saved (slipped through {len(c.get('misses', []))}x, weight {c.get('weight', WEIGHT)})")
        return
    need = [k for k in ("name", "look_for", "where") if not opts.get(k)]
    if need:
        sys.exit(f"REFUSED: {cid!r} is new and needs " + ", ".join("--" + k.replace("_", "-") for k in need))
    data["checks"].append({"id": cid, "name": opts["name"], "weight": opts.get("weight", WEIGHT),
                           "kinds": csv(opts.get("kinds", "any")) or ["any"], "keywords": csv(opts.get("keywords", "")),
                           "look_for": opts["look_for"], "where": opts["where"], "how": opts.get("how", "eye"),
                           "misses": [miss] if miss else []})
    write_checklist(data)
    print(f"learn: added {cid} ({len(data['checks'])} checks in {checklist_file()})")


def do_still(video, when, out):
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        sys.exit("REFUSED: ffmpeg isn't installed (macOS: brew install ffmpeg). Skip frames or grab them another way.")
    src, dst = Path(video).expanduser(), Path(out).expanduser()
    if not src.is_file():
        sys.exit(f"REFUSED: no video at {src}")
    if dst.exists():
        sys.exit(f"REFUSED: {dst} already exists; choose another name")
    sec = to_seconds(when)
    dst.parent.mkdir(parents=True, exist_ok=True)
    r = subprocess.run([ffmpeg, "-nostdin", "-v", "error", "-ss", f"{sec:.3f}", "-i", str(src), "-frames:v", "1",
                        "-q:v", "3", str(dst)], capture_output=True, text=True)
    if r.returncode != 0 or not dst.exists():
        sys.exit(f"no frame saved at {clock(sec)}: {r.stderr.strip()[:300] or 'is the time past the end?'}")
    print(f"still: {dst} ({clock(sec)})")


STYLE = """
body{margin:0;background:#0b0b0c;color:#f2f2f2;font:16px/1.55 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
.wrap{max-width:1040px;margin:0 auto;padding:32px 20px 72px}
header h1{font-size:24px;margin:0}header p{color:#9a9aa0;margin:6px 0 20px}
.jump{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:24px}
.jump a{color:#f2f2f2;background:#1a1a1d;border-radius:999px;padding:3px 12px;text-decoration:none;font-size:14px}
.jump a:hover{background:#2c2c31}
article{background:#141416;border-radius:12px;padding:20px;margin:0 0 16px}
.when{font:700 34px/1 ui-monospace,Menlo,monospace}
.check{display:block;margin-top:6px;color:#7cc4ff;font-size:14px}
.note{font-size:18px;margin:12px 0 6px}.history{color:#9a9aa0;font-size:14px;margin:0 0 12px}
.frames{display:grid;gap:12px;grid-template-columns:repeat(auto-fill,minmax(300px,1fr))}
.frames img{width:100%;border-radius:8px;display:block}.frames small{color:#9a9aa0}
.lost{color:#ffb86b}
.end{color:#9a9aa0;font-size:15px;margin-top:28px}
"""
MIME = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp", ".gif": "image/gif"}


def do_page(spots_path, out, limit=PAGE_LIMIT):
    sp, dst = Path(spots_path).expanduser(), Path(out).expanduser()
    if dst.exists():
        sys.exit(f"REFUSED: {dst} already exists; choose another name")
    doc = json.loads(sp.read_text())
    spots = doc.get("spots", [])
    if len(spots) > limit:
        sys.exit(f"REFUSED: {len(spots)} spots, more than {limit}. Trim to the ones that most need a look, or pass --max.")
    known = {c["id"]: c for c in read_checklist()["checks"]}
    timed = sorted((s for s in spots if s.get("time") not in (None, "")), key=lambda s: to_seconds(s["time"]))
    ordered = timed + [s for s in spots if s.get("time") in (None, "")]
    e = html.escape
    name = doc.get("title") or "untitled"
    out_html = ["<!doctype html><html lang='en'><head><meta charset='utf-8'>"
                "<meta name='viewport' content='width=device-width,initial-scale=1'><meta name='color-scheme' content='dark'>"
                f"<title>Before you publish: {e(name)}</title><style>{STYLE}</style></head><body><div class='wrap'>",
                f"<header><h1>Before you publish: {e(name)}</h1>"]
    if ordered:
        out_html.append(f"<p>{len(ordered)} place{'s' if len(ordered) != 1 else ''} to check. These are pointers; "
                        "the finished video still deserves one full watch.</p></header>")
    else:
        out_html.append(f"<p>{e(doc.get('empty_note') or 'No problems flagged.')} "
                        "The finished video still deserves one full watch.</p></header>")
    links = []
    for n, s in enumerate(ordered, 1):
        s["_id"] = f"spot-{n}"
        s["_when"] = clock(to_seconds(s["time"])) if s.get("time") not in (None, "") else (s.get("label") or "Other")
        links.append(f"<a href='#{s['_id']}'>{e(s['_when'])}</a>")
    if links:
        out_html.append("<nav class='jump'>" + "".join(links) + "</nav>")
    for s in ordered:
        c = known.get(s.get("check") or "", {})
        out_html.append(f"<article id='{s['_id']}'><span class='when'>{e(s['_when'])}</span>"
                        f"<span class='check'>{e(c.get('name') or s.get('check') or 'new problem')}</span>"
                        f"<p class='note'>{e(s.get('note') or '')}</p>")
        past = c.get("misses") or []
        if past:
            out_html.append(f"<p class='history'>This check has slipped through {len(past)}x. Latest: {e(past[-1])}</p>")
        elif not c:
            out_html.append("<p class='history'>Not on your checklist yet.</p>")
        imgs = s.get("images") or []
        if imgs:
            out_html.append("<div class='frames'>")
            for ip in imgs:
                p = Path(ip).expanduser()
                p = p if p.is_absolute() else sp.parent / p
                if p.is_file():
                    data = base64.b64encode(p.read_bytes()).decode()
                    out_html.append(f"<div><img alt='{e(p.name)}' src='data:{MIME.get(p.suffix.lower(), 'image/jpeg')};"
                                    f"base64,{data}'><small>{e(p.name)}</small></div>")
                else:
                    out_html.append(f"<div class='lost'>Missing image: {e(str(ip))}</div>")
            out_html.append("</div>")
        out_html.append("</article>")
    out_html.append("<p class='end'>Spotted something this page didn't? Tell Claude where it was and what was wrong; "
                    "it gets added to your checklist so the next run looks for it.</p></div></body></html>")
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text("".join(out_html))
    print(f"page: {dst} ({len(ordered)} spots, {max(dst.stat().st_size // 1024, 1)} KB)")


# --------------------------------------------------------------------------------------- selftest
def selftest():
    global checklist_file
    assert clock(83.9) == "1:23" and clock(3723) == "1:02:03" and clock(5) == "0:05"
    assert to_seconds("1:23") == 83 and to_seconds("1:02:03") == 3723 and to_seconds("83.5") == 83.5
    for bad in ("1:2:3:4", "abc", "", "-5"):
        try:
            to_seconds(bad)
            raise AssertionError(f"to_seconds accepted {bad!r}")
        except ValueError:
            pass
    starter = json.loads(STARTER.read_text())["checks"]
    ids = [c["id"] for c in starter]
    assert len(ids) == len(set(ids)), "starter ids repeat"
    for c in starter:
        assert ID_OK.match(c["id"]) and c["name"] and c["look_for"] and c["where"], c["id"]
        assert c["misses"] == [], f"starter check {c['id']} carries misses"
    with tempfile.TemporaryDirectory() as td:
        real = checklist_file
        tmpf = Path(td) / "cfg" / "misses.json"
        checklist_file = lambda: tmpf  # noqa: E731
        try:
            assert len(read_checklist()["checks"]) == len(ids) and tmpf.exists()
            do_learn(["links-work", "--missed", "sponsor link went to a staging page"])
            do_learn(["typo-in-guest-name", "--name", "Guest's name misspelled", "--look-for", "spelling",
                      "--where", "each name card", "--kinds", "long", "--keywords", "guest,interview"])
            by = {c["id"]: c for c in read_checklist()["checks"]}
            assert len(by["links-work"]["misses"]) == 1 and re.match(r"^\d{4}-\d{2}-\d{2}: ", by["links-work"]["misses"][0])
            assert tmpf.with_name("misses.json.bak").exists()
            do_learn(["glitch-frames", "--weight", "0"])
            new = by["typo-in-guest-name"]
            assert mentions(new, "an interview with a guest", tokens("an interview with a guest")) == ["guest", "interview"]
            assert not for_kind(new, "short") and for_kind(new, "long")
            assert len(read_checklist()["checks"]) == len(ids) + 1      # never re-created over the user's file
            sj = Path(td) / "spots.json"
            sj.write_text(json.dumps({"title": "t", "spots": [
                {"time": "2:00", "check": "links-work", "note": "b<script>"},
                {"time": "0:05", "check": "hook-early", "note": "a", "images": ["nope.jpg"]},
                {"time": None, "label": "Description", "check": "x", "note": "c"}]}))
            page = Path(td) / "page.html"
            do_page(sj, page)
            h = page.read_text()
            assert h.index(">0:05<") < h.index(">2:00<") < h.index(">Description<")
            assert "<script>" not in h and "Missing image" in h and "slipped through 1x" in h
        finally:
            checklist_file = real
    print("selftest PASS")


def main(argv):
    if not argv or argv[0] in ("-h", "--help", "help"):
        print(__doc__)
        return
    cmd, rest = argv[0], argv[1:]

    def opt(flag, default=None):
        return rest[rest.index(flag) + 1] if flag in rest and rest.index(flag) + 1 < len(rest) else default

    try:
        if cmd == "--selftest":
            selftest()
        elif cmd == "where":
            do_where()
        elif cmd == "list":
            do_list()
        elif cmd == "check":
            do_check(opt("--kind"), opt("--plan"), "--json" in rest)
        elif cmd == "learn":
            do_learn(rest)
        elif cmd == "still" and len(rest) == 3:
            do_still(*rest)
        elif cmd == "page" and len(rest) >= 2:
            do_page(rest[0], rest[1], int(opt("--max", PAGE_LIMIT)))
        else:
            sys.exit(__doc__)
    except ValueError as err:
        sys.exit(f"REFUSED: {err}")


if __name__ == "__main__":
    main(sys.argv[1:])
