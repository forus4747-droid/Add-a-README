#!/usr/bin/env python3
"""Turn videos into transcripts (spoken words, not the post caption).

Works on anything yt-dlp can open: YouTube, Shorts, Instagram Reels, Facebook
Reels, TikTok. For each video it tries the platform's own subtitles first
(YouTube only), then downloads the audio and transcribes it locally with
faster-whisper. Optionally saves still frames so the video can be "watched".

    python transcribe.py --limit 20                       # first 20 rows of data/clips.csv
    python transcribe.py                                  # everything in data/clips.csv
    python transcribe.py --urls reels.txt --cookies-from-browser chrome
    python transcribe.py --urls reels.txt --frames 6      # also save 6 stills per video

Needs:  pip install -U yt-dlp faster-whisper     (and ffmpeg on PATH for --frames)
Run it on your own computer. Cloud servers are usually bot-blocked by YouTube
and Instagram.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

TAG_RE = re.compile(r"<[^>]+>")
TIME_RE = re.compile(r"^\d{1,2}:\d{2}(:\d{2})?[.,]\d{3}\s+-->")


def vtt_to_text(vtt: str) -> str:
    """Flatten a WebVTT subtitle file to plain text.

    YouTube's auto-captions repeat each line as it scrolls, so consecutive
    duplicates are dropped.
    """
    lines: list[str] = []
    for raw in vtt.splitlines():
        line = raw.strip()
        if not line or line == "WEBVTT" or TIME_RE.match(line) or line.isdigit():
            continue
        if line.startswith(("Kind:", "Language:", "NOTE", "STYLE")):
            continue
        line = TAG_RE.sub("", line).replace("&nbsp;", " ").replace("&amp;", "&").strip()
        if line and (not lines or lines[-1] != line):
            lines.append(line)
    return re.sub(r"\s+", " ", " ".join(lines)).strip()


def safe_name(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]+", "_", text)[:80].strip("_") or "video"


def load_jobs(args) -> list[dict]:
    jobs: list[dict] = []
    if args.urls:
        for line in Path(args.urls).read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#"):
                jobs.append({"url": line})
    else:
        src = Path(args.src)
        if not src.exists():
            sys.exit(f"{src} not found. Run clip_research.py first, or pass --urls FILE.")
        with src.open(newline="", encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle))
        if args.kind != "both":
            rows = [r for r in rows if r.get("kind") == args.kind]
        rows.sort(key=lambda r: -float(r.get("views") or 0))
        jobs = [{"url": r["url"], "id": r["id"], "title": r.get("title")} for r in rows]
    return jobs


def ydl_options(args, tmp: Path, extra: dict) -> dict:
    options = {
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
        "outtmpl": str(tmp / "%(id)s.%(ext)s"),
        "retries": 2,
    }
    if args.cookies_from_browser:
        options["cookiesfrombrowser"] = (args.cookies_from_browser,)
    if args.cookies:
        options["cookiefile"] = args.cookies
    options.update(extra)
    return options


def fetch_captions(yt_dlp, url: str, args, tmp: Path):
    """Return (info, text or None) using the platform's own subtitles."""
    options = ydl_options(args, tmp, {
        "skip_download": True,
        "writesubtitles": True,
        "writeautomaticsub": True,
        "subtitleslangs": [f"{args.language}.*", args.language],
        "subtitlesformat": "vtt",
    })
    with yt_dlp.YoutubeDL(options) as ydl:
        info = ydl.extract_info(url, download=True)
    files = sorted(tmp.glob(f"{info['id']}*.vtt"), key=lambda p: ("orig" not in p.name, len(p.name)))
    text = vtt_to_text(files[0].read_text(encoding="utf-8", errors="replace")) if files else None
    return info, text or None


def youtube_id(url: str) -> str | None:
    m = re.search(r"(?:v=|youtu\.be/|shorts/)([A-Za-z0-9_-]{11})", url)
    return m.group(1) if m else None


def quick_transcript(video_id: str, language: str):
    """Free fast path: youtube-transcript-api (no audio download). Returns (text, lang) or (None, None)."""
    try:
        from youtube_transcript_api import YouTubeTranscriptApi
    except ImportError:
        return None, None
    try:
        listing = YouTubeTranscriptApi().list(video_id)
        langs = [t.language_code for t in listing]
        if not langs:
            return None, None
        wanted = [language] + [l for l in langs if l.startswith(language)] + langs
        fetched = listing.find_transcript(wanted).fetch()
        text = " ".join(s.text.replace("\n", " ") for s in fetched.snippets).strip()
        return (text or None), fetched.language_code
    except Exception:
        return None, None


def download_media(yt_dlp, url: str, args, tmp: Path, want_video: bool):
    fmt = "worstvideo[height>=360]+bestaudio/best[height<=720]/best" if want_video else "bestaudio/best"
    with yt_dlp.YoutubeDL(ydl_options(args, tmp, {"format": fmt})) as ydl:
        info = ydl.extract_info(url, download=True)
        path = Path(ydl.prepare_filename(info))
    if not path.exists():  # merged files can change extension
        matches = [p for p in tmp.glob(f"{info['id']}.*") if p.suffix != ".vtt"]
        if not matches:
            raise RuntimeError("download finished but no media file was found")
        path = matches[0]
    return info, path


_model = None


def whisper_text(path: Path, args) -> str:
    global _model
    if _model is None:
        try:
            from faster_whisper import WhisperModel
        except ImportError:
            sys.exit("faster-whisper is not installed. Run:  pip install -U faster-whisper   (or pass --no-whisper)")
        print(f"Loading Whisper model '{args.whisper_model}' (first run downloads it)...")
        _model = WhisperModel(args.whisper_model, device="auto", compute_type="auto")
    segments, _ = _model.transcribe(str(path), language=args.language, vad_filter=True)
    return re.sub(r"\s+", " ", " ".join(s.text.strip() for s in segments)).strip()


def save_frames(path: Path, duration: float | None, count: int, dest: Path) -> int:
    if not shutil.which("ffmpeg"):
        print("  ffmpeg not found on PATH; skipping frames")
        return 0
    dest.mkdir(parents=True, exist_ok=True)
    rate = count / duration if duration and duration > 0 else 0.2
    subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-y", "-i", str(path), "-vf", f"fps={rate:.5f},scale=-2:480",
         "-frames:v", str(count), str(dest / "frame_%02d.jpg")],
        check=False,
    )
    return len(list(dest.glob("frame_*.jpg")))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--in", dest="src", default="data/clips.csv", help="CSV from clip_research.py (default data/clips.csv)")
    parser.add_argument("--urls", help="instead of the CSV: text file with one video URL per line (Reels, TikToks, anything yt-dlp opens)")
    parser.add_argument("--kind", choices=["both", "short", "video"], default="both", help="CSV rows to use")
    parser.add_argument("--limit", type=int, default=0, help="stop after this many new transcripts (0 = all)")
    parser.add_argument("--out-dir", default="data/transcripts")
    parser.add_argument("--language", default="en")
    parser.add_argument("--whisper-model", default="small", help="tiny, base, small, medium, large-v3 (default small)")
    parser.add_argument("--no-captions", action="store_true", help="skip platform subtitles and always use Whisper")
    parser.add_argument("--no-whisper", action="store_true", help="platform subtitles only; never download audio")
    parser.add_argument("--frames", type=int, default=0, help="also save this many still frames per video (needs ffmpeg)")
    parser.add_argument("--cookies-from-browser", help="chrome, edge, firefox...: reuse that browser's login (needed for Instagram and Facebook)")
    parser.add_argument("--cookies", help="cookies.txt file, as an alternative to --cookies-from-browser")
    parser.add_argument("--delay", type=float, default=2.0, help="seconds between videos (default 2)")
    parser.add_argument("--max-fails", type=int, default=8, help="stop after this many failures in a row")
    args = parser.parse_args()

    try:
        import yt_dlp
    except ImportError:
        sys.exit("yt-dlp is not installed. Run:  pip install -U yt-dlp")

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    tmp = out_dir / "_tmp"
    index_path = out_dir / "index.jsonl"
    done: set[str] = set()
    if index_path.exists():
        for line in index_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                rec = json.loads(line)
                done.add(rec["url"])
                if rec.get("id"):
                    done.add(rec["id"])

    jobs = [j for j in load_jobs(args)
            if j["url"] not in done and (j.get("id") or youtube_id(j["url"]) or "") not in done]
    print(f"{len(done)} already transcribed, {len(jobs)} to do.")
    made = fails = 0
    for job in jobs:
        if args.limit and made >= args.limit:
            break
        url = job["url"]
        tmp.mkdir(parents=True, exist_ok=True)
        try:
            info, text, source = None, None, None
            is_youtube = "youtube.com" in url or "youtu.be" in url
            yid = youtube_id(url) if is_youtube else None
            if yid and not args.no_captions:
                text, lang = quick_transcript(yid, args.language)
                source = f"captions-{lang}" if text else None
            if is_youtube and not text and not args.no_captions:
                info, text = fetch_captions(yt_dlp, url, args, tmp)
                source = "captions" if text else None
            media = None
            if (not text and not args.no_whisper) or args.frames:
                info, media = download_media(yt_dlp, url, args, tmp, want_video=bool(args.frames))
            if not text and media and not args.no_whisper:
                text = whisper_text(media, args)
                source = "whisper"
            vid = safe_name(str(job.get("id") or (info or {}).get("id") or (yid if is_youtube else None) or url))
            frames = 0
            if args.frames and media:
                frames = save_frames(media, (info or {}).get("duration"), args.frames, out_dir.parent / "frames" / vid)
            if not text:
                raise RuntimeError("no subtitles and no speech found")
            (out_dir / f"{vid}.txt").write_text(text + "\n", encoding="utf-8")
            info = info or {}
            record = {
                "url": url, "id": vid, "source": source, "words": len(text.split()), "frames": frames,
                "title": info.get("title") or job.get("title"),
                "uploader": info.get("uploader") or info.get("channel"),
                "duration_s": info.get("duration"), "views": info.get("view_count"),
                "likes": info.get("like_count"), "comments": info.get("comment_count"),
                "upload_date": info.get("upload_date"),
                "post_caption": (info.get("description") or "")[:2000],
            }
            with index_path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(record, ensure_ascii=False) + "\n")
            made += 1
            fails = 0
            print(f"[{made}] {source:<8} {record['words']:>5} words  {(record['title'] or url)[:70]}")
        except KeyboardInterrupt:
            print("\nStopped; progress is saved.")
            break
        except Exception as error:  # one bad video must not end the run
            fails += 1
            message = str(error).splitlines()[0][:200]
            print(f"  FAILED {url}: {message}")
            if fails >= args.max_fails:
                print(
                    f"\n{fails} failures in a row, stopping. If the message says 'Sign in' or 'login required', "
                    "the site is asking for a logged-in browser: add --cookies-from-browser chrome (or edge/firefox)."
                )
                break
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        time.sleep(args.delay)

    print(f"\n{made} new transcripts in {out_dir}. Run  python analyze.py  for the report.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
