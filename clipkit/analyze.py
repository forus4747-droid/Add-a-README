#!/usr/bin/env python3
"""Turn the CSV from clip_research.py (and any transcripts from transcribe.py)
into a plain-language report on clipping as a business.

    python analyze.py
    python analyze.py --in data/clips.csv --out data/report.md

Standard library only.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

STOPWORDS = set("""
a an and are as at be but by for from has have he her his how i if in is it its me my not of on or
our she so that the their them they this to up was we what when which who why will with you your
shorts short clip clips video full ep episode vs amp
""".split())
EMOJI_RE = re.compile("[\U0001F300-\U0001FAFF\u2600-\u27BF]")
WORD_RE = re.compile(r"[a-z][a-z']{2,}")


def num(value: str):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def fmt(n) -> str:
    if n is None:
        return "-"
    n = float(n)
    for limit, suffix in ((1e9, "B"), (1e6, "M"), (1e3, "K")):
        if abs(n) >= limit:
            return f"{n / limit:.1f}{suffix}"
    return f"{n:.0f}"


def median(values) -> float | None:
    values = [v for v in values if v is not None]
    return statistics.median(values) if values else None


def percentile(values, p: float):
    values = sorted(v for v in values if v is not None)
    if not values:
        return None
    return values[min(len(values) - 1, int(round(p * (len(values) - 1))))]


def table(headers, rows) -> str:
    lines = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
    lines += ["| " + " | ".join(str(c) for c in row) + " |" for row in rows]
    return "\n".join(lines)


def group_table(rows, key, label, min_n: int = 3, order=None) -> str:
    groups = defaultdict(list)
    for row in rows:
        k = key(row)
        if k is not None:
            groups[k].append(row)
    items = [(k, g) for k, g in groups.items() if len(g) >= min_n]
    if order:
        items.sort(key=lambda kv: order.index(kv[0]) if kv[0] in order else len(order))
    else:
        items.sort(key=lambda kv: -(median(r["views"] for r in kv[1]) or 0))
    body = [
        (k, len(g), fmt(median(r["views"] for r in g)), fmt(percentile([r["views"] for r in g], 0.9)),
         fmt(median(r["vpd"] for r in g)))
        for k, g in items
    ]
    if not body:
        return "_Not enough clips to compare._"
    return table([label, "Clips", "Median views", "Top-10% views", "Median views/day"], body)


def age_bucket(row):
    d = row["age_days"]
    if d is None:
        return None
    if d <= 7:
        return "0-7 days"
    if d <= 30:
        return "8-30 days"
    if d <= 180:
        return "1-6 months"
    if d <= 365:
        return "6-12 months"
    return "over 1 year"


def duration_bucket(row):
    d = row["duration_s"]
    if d is None:
        return None
    if d <= 60:
        return "up to 1 min"
    if d <= 180:
        return "1-3 min"
    if d <= 600:
        return "3-10 min"
    return "over 10 min"


def title_len_bucket(row):
    n = len(row["title"])
    if n <= 30:
        return "30 chars or fewer"
    if n <= 50:
        return "31-50 chars"
    if n <= 70:
        return "51-70 chars"
    return "over 70 chars"


TITLE_TRAITS = [
    ("has a question mark", lambda t: "?" in t),
    ("has a number", lambda t: bool(re.search(r"\d", t))),
    ("has an emoji", lambda t: bool(EMOJI_RE.search(t))),
    ("has a hashtag", lambda t: "#" in t),
    ("has an ALL-CAPS word", lambda t: bool(re.search(r"\b[A-Z]{4,}\b", t))),
    ("has an exclamation mark", lambda t: "!" in t),
    ("has quotation marks", lambda t: bool(re.search(r"[\"\u201c\u201d]", t))),
    ("names a person (two capitalised words)", lambda t: bool(re.search(r"\b[A-Z][a-z]+ [A-Z][a-z]+\b", t))),
]


# What to look for in titles and transcripts. Each entry: label -> regex.
PAY_PLATFORMS = {
    "Whop": r"\bwhop\b", "Content Rewards": r"content\s*rewards?", "Vyro": r"\bvyro\b",
    "Prime Oracles": r"prime\s*oracles?", "Discord servers": r"\bdiscord\b",
    "Kick / streamer programs": r"\bkick\b|clipping program", "Fiverr / Upwork": r"\bfiverr\b|\bupwork\b",
}
POST_PLATFORMS = {
    "TikTok": r"tik\s*tok", "Instagram / Reels": r"instagram|\breels?\b|\binsta\b", "YouTube Shorts": r"youtube shorts?|\bshorts\b",
    "Facebook": r"facebook", "X / Twitter": r"\btwitter\b|\bon x\b", "Snapchat": r"snapchat",
}
TOOLS = {
    "OpusClip": r"opus\s*clips?", "CapCut": r"cap\s*cut", "Premiere Pro": r"premiere", "DaVinci Resolve": r"davinci",
    "Vizard": r"\bvizard", "Klap": r"\bklap\b", "Submagic": r"submagic", "Descript": r"descript\b", "VEED": r"\bveed\b",
    "ChatGPT": r"chat\s*gpt", "Claude": r"\bclaude\b", "Gemini": r"\bgemini\b", "n8n / Make / Zapier": r"\bn8n\b|make\.com|zapier",
    "ElevenLabs": r"eleven\s*labs", "yt-dlp / downloaders": r"yt-?dlp|video downloader", "Schedulers (Metricool, Buffer, Later)": r"metricool|\bbuffer\b|later\.com|repurpose\.io",
    "Captions / subtitles": r"\bcaptions?\b|subtitles?",
}
RISKS = {
    "Copyright": r"copyright", "Strikes / takedowns": r"\bstrikes?\b|take\s*down", "Bans / suspensions": r"\bbann?ed\b|suspended|\bban\b",
    "Shadowban / low reach": r"shadow\s*bann?", "Views rejected / not counted": r"rejected|not count|didn'?t count|disqualif",
    "Botted or fake views": r"\bbott?ed\b|fake views|view bots?", "Scam": r"\bscams?\b|scammed", "Not paid / late payout": r"didn'?t (get )?pa(y|id)|never paid|not paid|payout delay",
    "Saturation / competition": r"saturat|too many clippers|oversaturat", "Budget ran out": r"budget (ran|runs|run) out|out of budget|campaign ended",
    "Fair use": r"fair use", "Terms of service": r"terms of service|\btos\b",
}
MONEY = r"\$\s?(\d[\d,]*(?:\.\d+)?)\s*(k|thousand|million|m)?"
RATE_RE = re.compile(MONEY + r"\s*(?:per|a|for every|for each|/|every)\s*(1k|1,000|1000|a thousand|thousand|1m|1 million|a million|million)\s*views", re.I)
INCOME_RE = re.compile(MONEY + r"\s*(?:per|a|an|/|every|in a|in one|this|last)\s*(day|week|month|year)\b", re.I)
MULT = {"k": 1e3, "thousand": 1e3, "m": 1e6, "million": 1e6}


def money(number: str, unit: str | None) -> float:
    return float(number.replace(",", "")) * MULT.get((unit or "").lower(), 1)


def snippet(text: str, start: int, end: int, pad: int = 70) -> str:
    piece = text[max(0, start - pad): end + pad].replace("\n", " ").replace("|", "/")
    return "..." + re.sub(r"\s+", " ", piece).strip() + "..."


def mention_table(docs, terms: dict, label: str) -> str:
    body = []
    for name, pattern in terms.items():
        regex = re.compile(pattern, re.I)
        hits = [d for d in docs if regex.search(d["text"])]
        if not hits:
            continue
        views = median(d["views"] for d in hits)
        best = max(hits, key=lambda d: d["views"] or 0)
        m = regex.search(best["text"])
        body.append((name, len(hits), f"{len(hits) / len(docs):.0%}", fmt(views), snippet(best["text"], m.start(), m.end(), 50)))
    body.sort(key=lambda r: -r[1])
    if not body:
        return "_No mentions found._"
    return table([label, "Videos mentioning", "Share", "Median views of those", "Example (from the most-viewed one)"], body)


def load_transcripts(folder: Path) -> dict:
    """url -> transcript text, from transcribe.py's output folder."""
    index = folder / "index.jsonl"
    found = {}
    if not index.exists():
        return found
    for line in index.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        record = json.loads(line)
        path = folder / f"{record['id']}.txt"
        if path.exists():
            record["text"] = path.read_text(encoding="utf-8")
            found[record["url"]] = record
    return found


def business_section(rows, transcripts: dict) -> list[str]:
    docs = []
    for r in rows:
        t = transcripts.get(r["url"])
        docs.append({"url": r["url"], "title": r["title"], "views": r["views"],
                     "text": r["title"] + ("\n" + t["text"] if t else ""), "has_transcript": bool(t)})
    known = {d["url"] for d in docs}
    for url, t in transcripts.items():  # videos transcribed from a --urls list (Reels and so on)
        if url not in known:
            docs.append({"url": url, "title": t.get("title") or url, "views": t.get("views"),
                         "text": (t.get("title") or "") + "\n" + t["text"], "has_transcript": True})
    with_t = sum(1 for d in docs if d["has_transcript"])
    out = ["\n## What the videos say about the business\n"]
    if with_t:
        out.append(f"Based on titles plus {with_t} full transcripts (of {len(docs)} videos).\n")
    else:
        out.append(f"**Based on titles only ({len(docs)} videos). No transcripts yet: run `transcribe.py` on your own "
                   "computer and re-run this report for what is actually said in the videos.**\n")
    out.append("### Where the money comes from (paying platforms)\n")
    out.append(mention_table(docs, PAY_PLATFORMS, "Platform"))
    out.append("\n### Where clips get posted\n")
    out.append(mention_table(docs, POST_PLATFORMS, "Platform"))
    out.append("\n### Tools mentioned\n")
    out.append(mention_table(docs, TOOLS, "Tool"))
    out.append("\n### Risks and complaints mentioned\n")
    out.append(mention_table(docs, RISKS, "Risk"))

    rates, incomes = [], []
    for d in docs:
        for m in RATE_RE.finditer(d["text"]):
            amount = money(m.group(1), m.group(2))
            per = m.group(3).lower()
            per_1k = amount / 1000 if "m" in per else amount
            if 0.01 <= per_1k <= 100:
                rates.append((per_1k, d, snippet(d["text"], m.start(), m.end())))
        for m in INCOME_RE.finditer(d["text"]):
            amount = money(m.group(1), m.group(2))
            per_month = amount * {"day": 30, "week": 4.33, "month": 1, "year": 1 / 12}[m.group(3).lower()]
            if 10 <= per_month <= 5_000_000:
                incomes.append((per_month, d, snippet(d["text"], m.start(), m.end())))

    out.append("\n### Pay-per-view rates claimed\n")
    if rates:
        values = [r[0] for r in rates]
        out.append(f"{len(rates)} mentions in {len({r[1]['url'] for r in rates})} videos. "
                   f"Per 1,000 views: lowest ${min(values):.2f}, median ${median(values):.2f}, highest ${max(values):.2f}.\n")
        rates.sort(key=lambda r: -(r[1]["views"] or 0))
        out.append(table(["Per 1K views", "Video views", "What was said", "Link"],
                         [(f"${v:.2f}", fmt(d["views"]), s, d["url"]) for v, d, s in rates[:20]]))
    else:
        out.append("_None found in the text available._")

    out.append("\n### Income claimed\n")
    out.append("**These are claims made by people who often sell courses or earn referral fees. None are verified.**\n")
    if incomes:
        values = [i[0] for i in incomes]
        out.append(f"{len(incomes)} mentions in {len({i[1]['url'] for i in incomes})} videos. "
                   f"Converted to a month: lowest ${fmt(min(values))}, median ${fmt(median(values))}, highest ${fmt(max(values))}.\n")
        incomes.sort(key=lambda i: -(i[1]["views"] or 0))
        out.append(table(["Per month (converted)", "Video views", "What was said", "Link"],
                         [(f"${fmt(v)}", fmt(d["views"]), s, d["url"]) for v, d, s in incomes[:25]]))
    else:
        out.append("_None found in the text available._")
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--in", dest="src", default="data/clips.csv")
    parser.add_argument("--out", default="data/report.md")
    parser.add_argument("--transcripts", default="data/transcripts", help="folder written by transcribe.py")
    parser.add_argument("--top", type=int, default=25, help="rows in the top-clips tables")
    args = parser.parse_args()

    src = Path(args.src)
    if not src.exists():
        print(f"{src} not found. Run clip_research.py first.", file=sys.stderr)
        return 1
    with src.open(newline="", encoding="utf-8") as handle:
        raw = list(csv.DictReader(handle))
    rows = []
    for r in raw:
        views = num(r.get("views"))
        if views is None:
            continue
        r["views"] = views
        r["age_days"] = num(r.get("age_days"))
        r["vpd"] = num(r.get("views_per_day"))
        r["duration_s"] = num(r.get("duration_s"))
        r["title"] = r.get("title") or ""
        rows.append(r)
    if not rows:
        print("No usable rows in the CSV.", file=sys.stderr)
        return 1

    shorts = [r for r in rows if r["kind"] == "short"]
    videos = [r for r in rows if r["kind"] == "video"]
    out = [f"# Clipping research report\n\n{len(rows)} clips from `{src}`: {len(shorts)} Shorts, {len(videos)} regular videos.\n"]
    out.append(
        "Views and ages come from YouTube search results. Ages are rounded by YouTube "
        "(\"3 weeks ago\", \"2 years ago\"), so views/day is approximate, most of all for old clips. "
        "Search results favour videos that already did well, so these numbers describe "
        "what popular videos about clipping look like, not what an average upload gets.\n"
    )
    if len(rows) < 100:
        out.append(f"**Small sample ({len(rows)} clips): treat every comparison below as a rough hint only.**\n")

    out.append("## Overall\n")
    out.append(table(
        ["Kind", "Clips", "Median views", "Top-10% views", "Max views", "Median views/day"],
        [(name, len(g), fmt(median(r["views"] for r in g)), fmt(percentile([r["views"] for r in g], 0.9)),
          fmt(max((r["views"] for r in g), default=None)), fmt(median(r["vpd"] for r in g)))
         for name, g in (("Shorts", shorts), ("Videos", videos), ("All", rows)) if g],
    ))

    out += business_section(rows, load_transcripts(Path(args.transcripts)))

    out.append("\n## By search phrase\n")
    out.append(group_table(rows, lambda r: r.get("query") or None, "Search phrase"))

    out.append("\n## By age\n")
    out.append(group_table(rows, age_bucket, "Age", order=["0-7 days", "8-30 days", "1-6 months", "6-12 months", "over 1 year"]))

    out.append("\n## By length (regular videos only; search results do not give a Short's length)\n")
    out.append(group_table(videos, duration_bucket, "Length", order=["up to 1 min", "1-3 min", "3-10 min", "over 10 min"]))

    out.append("\n## Title length\n")
    out.append(group_table(rows, title_len_bucket, "Title length",
                           order=["30 chars or fewer", "31-50 chars", "51-70 chars", "over 70 chars"]))

    out.append("\n## Title traits\n")
    overall = median(r["views"] for r in rows) or 0
    trait_rows = []
    for label, test in TITLE_TRAITS:
        yes = [r["views"] for r in rows if test(r["title"])]
        no = [r["views"] for r in rows if not test(r["title"])]
        if len(yes) < 3 or len(no) < 3:
            continue
        my, mn = median(yes), median(no)
        ratio = f"{my / mn:.2f}x" if mn else "-"
        trait_rows.append((label, len(yes), fmt(my), fmt(mn), ratio))
    out.append(table(["Trait", "Clips with it", "Median views with", "Median views without", "With / without"], trait_rows)
               if trait_rows else "_Not enough clips to compare._")
    out.append(f"\nMedian views across all clips: {fmt(overall)}. These are associations, not proof that a trait causes views.\n")

    out.append("## Words that show up more in the top quarter of titles\n")
    cutoff = percentile([r["views"] for r in rows], 0.75)
    top = [r for r in rows if r["views"] >= cutoff]
    rest = [r for r in rows if r["views"] < cutoff]
    def doc_freq(group):
        counter = Counter()
        for r in group:
            counter.update(set(WORD_RE.findall(r["title"].lower())) - STOPWORDS)
        return counter
    top_df, rest_df = doc_freq(top), doc_freq(rest)
    min_count = max(3, len(top) // 50)
    word_rows = []
    for word, count in top_df.items():
        if count < min_count:
            continue
        share_top = count / len(top)
        share_rest = (rest_df.get(word, 0) + 0.5) / (len(rest) + 1)
        word_rows.append((word, count, f"{share_top:.0%}", f"{rest_df.get(word, 0) / max(len(rest), 1):.0%}", share_top / share_rest))
    word_rows.sort(key=lambda w: -w[4])
    out.append(table(["Word", "Top-quarter titles", "Share of top quarter", "Share of the rest", "Lift"],
                     [(w, c, a, b, f"{lift:.1f}x") for w, c, a, b, lift in word_rows[:25]])
               if word_rows else "_Not enough clips to compare._")

    out.append("\n## Channels that appear most (regular videos only)\n")
    out.append(group_table(videos, lambda r: r.get("channel") or None, "Channel", min_n=2))

    def top_table(group, key):
        ranked = sorted((r for r in group if r[key] is not None), key=lambda r: -r[key])[: args.top]
        return table(["Views", "Views/day", "Age", "Kind", "Title", "Link"],
                     [(fmt(r["views"]), fmt(r["vpd"]), r.get("age_text") or "-", r["kind"],
                       r["title"].replace("|", "/")[:80], r["url"]) for r in ranked])

    out.append(f"\n## Top {args.top} by views\n")
    out.append(top_table(rows, "views"))
    out.append(f"\n## Top {args.top} by views per day (fastest growing)\n")
    out.append(top_table(rows, "vpd"))

    dest = Path(args.out)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text("\n".join(out) + "\n", encoding="utf-8")
    print(f"Wrote {dest} ({len(rows)} clips analysed).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
