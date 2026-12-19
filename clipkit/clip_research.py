#!/usr/bin/env python3
"""Collect public YouTube videos and Shorts ABOUT clipping as a business into a CSV.

The built-in searches cover how-tos, platforms and payouts, tools and automation,
and agencies. Pass --query to research anything else.

Uses YouTube's own search endpoint, the same one the website calls. Needs only
Python 3.9+ and network access to www.youtube.com. No API key, no login, no
video downloads.

    python clip_research.py --target 20
    python clip_research.py --target 1000
    python clip_research.py --target 300 --query "podcast clips" --query "streamer clips"
"""
from __future__ import annotations

import argparse
import csv
import json
import random
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

SEARCH_URL = "https://www.youtube.com/youtubei/v1/search?prettyPrint=false"
CLIENT = {"clientName": "WEB", "clientVersion": "2.20261201.00.00", "hl": "en", "gl": "US"}
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"
)

DEFAULT_QUERIES = [
    # how-to
    "how to start clipping",
    "clipping tutorial for beginners",
    "full clipping course free",
    "how to make money clipping videos",
    "clipping side hustle",
    "how to become a clipper",
    "how to clip podcasts for money",
    "how to clip streamers for money",
    "how to edit clips for tiktok",
    "how to find viral moments to clip",
    "how to go viral with clips",
    "clipping mistakes beginners make",
    "clipping with no followers",
    "faceless clip channel",
    "clip page growth strategy",
    # platforms and payouts
    "whop clipping",
    "content rewards clipping",
    "content rewards tutorial",
    "whop content rewards payout",
    "vyro clipping",
    "clipping platforms compared",
    "best clipping campaigns",
    "clipping pay per 1000 views",
    "how much do clippers make",
    "clipping payout proof",
    "clipping income report",
    "i tried clipping for 30 days",
    "clipping results after 1 month",
    "is clipping worth it",
    "is clipping a scam",
    "clipping views rejected",
    "clipping account banned",
    "clipping copyright strike",
    # tools and automation
    "ai clipping tools",
    "opus clip tutorial",
    "free opus clip alternative",
    "capcut clipping tutorial",
    "automate clipping with ai",
    "clipping automation n8n",
    "auto post clips tiktok instagram youtube",
    "ai shorts generator from long video",
    "claude code clipping automation",
    # agency and scaling
    "clipping agency",
    "how to start a clipping agency",
    "clip operator",
    "clipping agency clients",
    "hire clippers for my content",
    "clipping for brands",
    "streamer clipping program",
    "ugc vs clipping",
    "scaling clipping pages",
    "multiple clip accounts strategy",
]

FIELDS = [
    "id", "url", "kind", "title", "views", "age_text", "age_days",
    "views_per_day", "duration_s", "channel", "channel_handle", "verified",
    "query", "collected_at",
]

UNIT_MULT = {
    "k": 1e3, "thousand": 1e3,
    "m": 1e6, "million": 1e6,
    "b": 1e9, "billion": 1e9,
}
AGE_DAYS = {
    "second": 1 / 86400, "minute": 1 / 1440, "hour": 1 / 24, "day": 1,
    "week": 7, "month": 30.44, "year": 365.25,
    "s": 1 / 86400, "min": 1 / 1440, "h": 1 / 24, "d": 1, "w": 7, "mo": 30.44, "y": 365.25,
}
VIEWS_RE = re.compile(r"([\d][\d.,]*)\s*(thousand|million|billion|[kmb])?\s+views?", re.I)
AGE_RE = re.compile(r"(\d+)\s*(second|minute|hour|day|week|month|year|mo|min|[smhdwy])s?\b(?:\s+ago)?", re.I)


def parse_views(text: str | None) -> int | None:
    """'522,305 views' / '26 million views' / '1.2K views' / 'No views' -> int."""
    if not text:
        return None
    if re.search(r"\bno views\b", text, re.I):
        return 0
    m = VIEWS_RE.search(text)
    if not m:
        return None
    number = float(m.group(1).replace(",", ""))
    unit = (m.group(2) or "").lower()
    return int(round(number * UNIT_MULT.get(unit, 1)))


def parse_age_days(text: str | None) -> float | None:
    """'3 years ago' / 'Streamed 2 weeks ago' / '3y ago' -> approximate days."""
    if not text:
        return None
    m = AGE_RE.search(text)
    if not m:
        return None
    return round(int(m.group(1)) * AGE_DAYS[m.group(2).lower()], 2)


def parse_duration(text: str | None) -> int | None:
    """'15:28' / '1:02:03' -> seconds."""
    if not text or not re.fullmatch(r"\d+(:\d{1,2}){1,2}", text.strip()):
        return None
    seconds = 0
    for part in text.strip().split(":"):
        seconds = seconds * 60 + int(part)
    return seconds


def _text(node) -> str | None:
    if not isinstance(node, dict):
        return None
    if "simpleText" in node:
        return node["simpleText"]
    if "content" in node:
        return node["content"]
    if "runs" in node:
        return "".join(r.get("text", "") for r in node["runs"])
    return None


def video_row(v: dict) -> dict | None:
    vid = v.get("videoId")
    if not vid:
        return None
    age_text = _text(v.get("publishedTimeText"))
    owner = v.get("ownerText") or v.get("longBylineText") or {}
    handle = None
    for run in owner.get("runs", []):
        url = (((run.get("navigationEndpoint") or {}).get("commandMetadata") or {})
               .get("webCommandMetadata") or {}).get("url")
        if url:
            handle = url.lstrip("/")
    verified = any(
        "VERIFIED" in ((b.get("metadataBadgeRenderer") or {}).get("style") or "")
        for b in v.get("ownerBadges") or []
    )
    return {
        "id": vid,
        "url": f"https://www.youtube.com/watch?v={vid}",
        "kind": "video",
        "title": _text(v.get("title")),
        "views": parse_views(_text(v.get("viewCountText")) or _text(v.get("shortViewCountText"))),
        "age_text": age_text,
        "age_days": parse_age_days(age_text),
        "duration_s": parse_duration(_text(v.get("lengthText"))),
        "channel": _text(owner),
        "channel_handle": handle,
        "verified": verified,
    }


def short_row(s: dict) -> dict | None:
    try:
        vid = s["onTap"]["innertubeCommand"]["reelWatchEndpoint"]["videoId"]
    except (KeyError, TypeError):
        return None
    meta = s.get("overlayMetadata") or {}
    title = _text(meta.get("primaryText"))
    a11y = s.get("accessibilityText") or ""
    # a11y looks like: "<title>, 26 million views, 3 years ago - play Short"
    tail = a11y[len(title):] if title and a11y.startswith(title) else a11y
    views = parse_views(tail)
    if views is None:
        views = parse_views(_text(meta.get("secondaryText")))
    age_text = None
    m = re.search(r"(\d+\s+\w+\s+ago)\s*-\s*play Short", tail)
    if m:
        age_text = m.group(1)
    return {
        "id": vid,
        "url": f"https://www.youtube.com/shorts/{vid}",
        "kind": "short",
        "title": title or (a11y.split(",")[0] if a11y else None),
        "views": views,
        "age_text": age_text,
        "age_days": parse_age_days(age_text),
        "duration_s": None,  # search results do not report a Short's length
        "channel": None,     # nor its channel
        "channel_handle": None,
        "verified": None,
    }


def walk(node, rows: list, tokens: list) -> None:
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "videoRenderer":
                rows.append(video_row(value))
            elif key == "shortsLockupViewModel":
                rows.append(short_row(value))
            elif key == "continuationCommand" and isinstance(value, dict) and value.get("token"):
                tokens.append(value["token"])
            else:
                walk(value, rows, tokens)
    elif isinstance(node, list):
        for item in node:
            walk(item, rows, tokens)


def fetch_page(query: str | None = None, token: str | None = None, retries: int = 3) -> dict:
    body: dict = {"context": {"client": CLIENT}}
    if token:
        body["continuation"] = token
    else:
        body["query"] = query
    data = json.dumps(body).encode()
    last_error: Exception | None = None
    for attempt in range(retries):
        request = urllib.request.Request(
            SEARCH_URL, data=data,
            headers={"Content-Type": "application/json", "User-Agent": USER_AGENT},
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as error:
            last_error = error
            if error.code in (401, 403, 407):
                raise RuntimeError(
                    f"www.youtube.com refused the request (HTTP {error.code}). "
                    "The network you are on is probably blocking YouTube."
                ) from error
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as error:
            last_error = error
        time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"Could not reach YouTube search after {retries} tries: {last_error}")


def load_existing(path: Path) -> dict:
    if not path.exists():
        return {}
    with path.open(newline="", encoding="utf-8") as handle:
        return {row["id"]: row for row in csv.DictReader(handle)}


def save(path: Path, rows: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows.values())
    tmp.replace(path)


def keep(row: dict, args) -> bool:
    if row["views"] is None or row["views"] < args.min_views:
        return False
    if args.kind != "both" and row["kind"] != args.kind:
        return False
    if row["kind"] == "video" and args.max_duration and (row["duration_s"] or 0) > args.max_duration:
        return False
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--target", type=int, default=20, help="clips to have in the CSV when done (default 20)")
    parser.add_argument("--query", action="append", help="search phrase; repeat for several (default: about 50 built-in searches about clipping)")
    parser.add_argument("--queries-file", help="text file with one search phrase per line")
    parser.add_argument("--kind", choices=["both", "short", "video"], default="both", help="keep Shorts, regular videos, or both")
    parser.add_argument("--max-duration", type=int, default=0, help="skip regular videos longer than this many seconds; 0 = no limit (default 0)")
    parser.add_argument("--min-views", type=int, default=0, help="skip clips with fewer views")
    parser.add_argument("--pages", type=int, default=4, help="most result pages to read per search phrase (default 4)")
    parser.add_argument("--delay", type=float, default=1.0, help="seconds to wait between requests (default 1.0)")
    parser.add_argument("--out", default="data/clips.csv", help="output CSV (default data/clips.csv); an existing file is added to")
    args = parser.parse_args()

    queries = list(args.query or [])
    if args.queries_file:
        lines = Path(args.queries_file).read_text(encoding="utf-8").splitlines()
        queries += [line.strip() for line in lines if line.strip() and not line.startswith("#")]
    if not queries:
        queries = DEFAULT_QUERIES

    out = Path(args.out)
    rows = load_existing(out)
    if rows:
        print(f"Resuming: {len(rows)} clips already in {out}")

    # Round-robin over the phrases so every niche is represented at any target size.
    state = {q: {"token": None, "pages": 0, "done": False} for q in queries}
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    requests_made = 0
    try:
        while len(rows) < args.target and not all(s["done"] for s in state.values()):
            for query, s in state.items():
                if len(rows) >= args.target:
                    break
                if s["done"]:
                    continue
                page = fetch_page(query=query, token=s["token"])
                requests_made += 1
                found: list = []
                tokens: list = []
                walk(page, found, tokens)
                added = 0
                for row in found:
                    if not row or row["id"] in rows or not keep(row, args):
                        continue
                    age = row["age_days"]
                    row["views_per_day"] = round(row["views"] / max(age, 1), 1) if age else None
                    row["query"] = query
                    row["collected_at"] = now
                    rows[row["id"]] = row
                    added += 1
                    if len(rows) >= args.target:
                        break
                s["pages"] += 1
                s["token"] = tokens[-1] if tokens else None
                if not s["token"] or s["pages"] >= args.pages:
                    s["done"] = True
                print(f"[{len(rows):>5}/{args.target}] +{added:<3} {query!r} page {s['pages']}")
                save(out, rows)
                time.sleep(args.delay + random.uniform(0, args.delay / 2))
    except KeyboardInterrupt:
        print("\nStopped early; progress is saved.")
    except RuntimeError as error:
        save(out, rows)
        print(f"\nERROR: {error}", file=sys.stderr)
        return 1

    save(out, rows)
    shorts = sum(1 for r in rows.values() if r["kind"] == "short")
    print(f"\nDone: {len(rows)} clips in {out} ({shorts} Shorts, {len(rows) - shorts} videos), {requests_made} requests.")
    if len(rows) < args.target:
        print("Fewer than the target: the search phrases ran out of results. Add more with --query or raise --pages.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
