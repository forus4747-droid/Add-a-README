# clipkit

Research clipping as a business: collect public videos about clipping, turn them
into transcripts, and summarise what they say about platforms, payouts, tools
and risks. Start with [PLAYBOOK.md](PLAYBOOK.md) (what 40 transcribed videos
actually say) and [FINDINGS.md](FINDINGS.md) (rates, tools, courses).

| File | What it does | Where it runs |
|---|---|---|
| `clip_research.py` | Runs about 50 YouTube searches about clipping and saves videos and Shorts to `data/clips.csv` | Anywhere that can reach `www.youtube.com` |
| `transcribe.py` | Turns videos into transcripts (youtube-transcript-api, then yt-dlp subtitles, then local Whisper; all free); optional still frames. Takes the CSV or any list of URLs, including Instagram and Facebook Reels | Your own computer |
| `analyze.py` | Writes `data/report.md` from the CSV and any transcripts | Anywhere |
| `setup.ps1` | Windows check: Python, the two packages, ffmpeg, then a 20-video test | Windows |
| `import_fc.py` | Imports a Firecrawl job export of YouTube transcripts into `data/transcripts` (how the first 40 were added) | Anywhere |
| `data/transcripts/` | 40 full transcripts plus `index.jsonl` | |
| `data/notes/` | Fact sheets extracted from the transcripts, with source ids | |
| `data/clips.csv` | 1,569 videos and Shorts already collected | |
| `data/report.md` | Report on those: titles for all, transcripts for 40 | |
| `data/campaigns_snapshot.csv` | Ten live Content Rewards campaigns with rates and budgets, 2026-12-19 | |

## Run it (Windows PowerShell, from this folder)

```powershell
powershell -ExecutionPolicy Bypass -File .\setup.ps1
```

```powershell
python transcribe.py --limit 20
```

```powershell
python transcribe.py
```

```powershell
python analyze.py
```

To finish the long clipping videos that are not transcribed yet (the list is in
`data/todo_urls.txt`), free, on your own PC:

```powershell
python transcribe.py --urls data\todo_urls.txt
```

It tries `youtube-transcript-api` first (fast, no download), then yt-dlp
subtitles, then local Whisper. YouTube blocks these free routes from cloud
servers but not from a home connection.

`transcribe.py` skips anything it has already done, so it can be stopped and
restarted. On an ordinary laptop, expect YouTube subtitles to take a few seconds
per video and Whisper about as long as the video itself.

To refresh or widen the video list:

```powershell
python clip_research.py --target 2000
```

## Instagram and Facebook Reels

Put one Reel URL per line in a text file, then:

```powershell
python transcribe.py --urls reels.txt --cookies-from-browser chrome --frames 6
```

`--cookies-from-browser` reuses the login of that browser (chrome, edge or
firefox); close the browser first if it complains the cookie file is locked.
`--frames 6` saves six stills per video in `data/frames/` so a Claude Code
session can look at them alongside the transcript. Read the Instagram section of
FINDINGS.md before doing this in bulk.

## Options

`clip_research.py`

| Option | Default | Meaning |
|---|---|---|
| `--target N` | 20 | Videos to have in the CSV when done |
| `--query "text"` | about 50 built-in searches | Search phrase; repeat for several |
| `--queries-file FILE` | none | One search phrase per line |
| `--kind both\|short\|video` | both | Keep Shorts, regular videos, or both |
| `--max-duration S` | 0 | Skip regular videos longer than S seconds (0 = no limit) |
| `--min-views N` | 0 | Skip videos with fewer views |
| `--pages N` | 4 | Most result pages read per search phrase |
| `--delay S` | 1.0 | Seconds between requests |
| `--out FILE` | `import_fc.py` | Imports a Firecrawl job export of YouTube transcripts into `data/transcripts` (how the first 40 were added) | Anywhere |
| `data/transcripts/` | 40 full transcripts plus `index.jsonl` | |
| `data/notes/` | Fact sheets extracted from the transcripts, with source ids | |
| `data/clips.csv` | Output CSV; an existing file is added to |

`transcribe.py`

| Option | Default | Meaning |
|---|---|---|
| `--in FILE` | `import_fc.py` | Imports a Firecrawl job export of YouTube transcripts into `data/transcripts` (how the first 40 were added) | Anywhere |
| `data/transcripts/` | 40 full transcripts plus `index.jsonl` | |
| `data/notes/` | Fact sheets extracted from the transcripts, with source ids | |
| `data/clips.csv` | CSV to work through, most-viewed first |
| `--urls FILE` | none | Use a list of URLs instead of the CSV |
| `--limit N` | 0 (all) | Stop after N new transcripts |
| `--whisper-model NAME` | small | tiny, base, small, medium or large-v3 |
| `--no-whisper` | off | Subtitles only; never download audio |
| `--no-captions` | off | Always use Whisper |
| `--frames N` | 0 | Save N still frames per video (needs ffmpeg) |
| `--cookies-from-browser NAME` | none | Reuse a browser login |
| `--delay S` | 2.0 | Seconds between videos |

## Limits to know about

- **Transcripts are untested on live video.** The cloud server this was built on
  is bot-blocked by YouTube for per-video requests, so `transcribe.py` has only
  been checked on sample subtitle text. Expect to fix something on first run.
- **Shorts have no channel or length in `clips.csv`.** YouTube search results do
  not include them.
- **Ages are rounded** ("3 weeks ago"), so views per day is approximate.
- **Search results are not a random sample**, and some are off-topic.
- **Payout and income figures are claims** made in titles and videos, often by
  people selling courses. Nothing is verified.
- `clip_research.py` reads the same search endpoint the YouTube website uses.
  If a run suddenly returns nothing, YouTube has probably changed it.
