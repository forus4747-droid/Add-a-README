# Clipping research: findings so far

Snapshot date: 2026-12-19. Everything here is from public pages and public
YouTube search results. Nothing is from behind a login or a paywall.

## 1. What clipping actually pays

Content Rewards posts its new campaigns publicly on its Whop page
(https://whop.com/contentrewards/), with the rate and budget. The ten newest on
the snapshot date are in `data/campaigns_snapshot.csv`.

| Measure | Value |
|---|---|
| Campaigns in snapshot | 10 |
| Pay per 1,000 views | $0.50 to $2.00, median $1.38 (3 of the 10 are "up to" rates) |
| Budget per campaign | $1,000 to $20,000, median $2,000 |
| Platforms accepted | TikTok 10 of 10, Instagram 7, YouTube 5, Facebook 2 |

Content Rewards' own comparison article puts its median campaign at $1.25 per
1,000 views (25 Nov 2026) and Vyro at $0.70 to $2.00.

What that means in money:

- 1,000,000 views at $1.25 per 1,000 is **$1,250** before fees.
- A $1,000 campaign at $2.00 per 1,000 is used up after 500,000 views **across
  every clipper combined**. Half the campaigns in the snapshot are this size.
- One Short in the data claims campaigns advertised at $1 per 1,000 pay 66 cents
  on average after rejections. That is one creator's claim, not checked.
- Search results also mention a 10% platform fee. I did not confirm it on a
  Content Rewards page.

So the lever is volume of approved views, and the ceiling per campaign is the
budget. An "agency" makes money by running many accounts and campaigns at once,
or by selling clipping to creators and brands for a retainer.

## 2. What 1,569 YouTube videos about clipping show

`data/clips.csv` holds 1,569 videos and Shorts from 52 searches, and
`data/report.md` is the full analysis. The counts below are from titles; `PLAYBOOK.md` covers what the 182
transcribed videos actually say.

- **Whop is the default.** It is named in 154 titles, Content Rewards in 93,
  Vyro in 58. Nothing else comes close.
- **Rates in titles cluster at $1 to $3 per 1,000 views**, median $1.18 over 18
  titles. That matches the live campaign rates above.
- **Income in titles does not match the rates.** 57 titles claim an income, with
  a median of about $20,000 a month. At $1.25 per 1,000 views that would take
  16 million approved views every month. Treat these as marketing.
- **Tools named most:** OpusClip (81), Claude (75), n8n/Make/Zapier (52),
  CapCut (37).
- **Risks named most:** copyright (37), bans (27), strikes (19), rejected
  views (17), scams (13).
- Some search results are off-topic (general Shorts editing), so counts are
  rough.

## 3. Free tools that "watch" videos or turn them into transcripts

None of these were run by me. Stars are as GitHub showed them on the snapshot date.

| Repo | What it does | Notes |
|---|---|---|
| [bradautomates/claude-video](https://github.com/bradautomates/claude-video) | `/watch` skill: yt-dlp download, ffmpeg frames, captions or Whisper, then Claude reads frames and transcript | Works in Claude Code on your own computer. One video per call. Its own issue tracker confirms it does not work in Claude on the web |
| [yt-dlp](https://github.com/yt-dlp/yt-dlp) | Downloads from YouTube, Instagram, Facebook, TikTok | Instagram and Facebook need your browser's login cookies |
| [faster-whisper](https://github.com/SYSTRAN/faster-whisper) | Speech to text, local and free | What `transcribe.py` in this kit uses |
| [temretiras/instagram-video-transcription](https://github.com/temretiras/instagram-video-transcription) | Reels downloader plus Whisper transcriber | 0 stars, no licence file; read before running |
| [instaloader](https://github.com/instaloader/instaloader) | Lists and downloads an Instagram profile's posts when logged in | A way to build the list of Reel URLs; not checked here |

`transcribe.py` in this folder does the same job in bulk: give it a list of
URLs, it saves a transcript per video and optional still frames.

## 4. Free tools that make the clips (the production side)

All found by a GitHub search for OpusClip alternatives. Not run by me.

| Repo | Stars | Licence | Pitch |
|---|---|---|---|
| [sherlock-dev-ai/Clipify-AI-Video-Clipper-FREE](https://github.com/sherlock-dev-ai/Clipify-AI-Video-Clipper-FREE) | 234 | custom, read it | Clipper, captions, auto-posting, live-stream clipping; Windows and Android |
| [AbdulSamad94/clipsmith](https://github.com/AbdulSamad94/clipsmith) | 54 | MIT | Long YouTube video to captioned Shorts, offline, no API key, no GPU |
| [PriyeshPandey2000/ai-video-clipper](https://github.com/PriyeshPandey2000/ai-video-clipper) | 22 | MIT | Desktop app; needs your own API key |
| [T3-Venture-Labs-Limited/clipyyy](https://github.com/T3-Venture-Labs-Limited/clipyyy) | 13 | MIT | Self-hosted clipper with captions |
| [janmm97/oneclip](https://github.com/janmm97/oneclip) | 10 | MIT | Ranks clips by hook strength |
| [vivekpanchal/Clipper](https://github.com/vivekpanchal/Clipper) | 2 | MIT | faster-whisper plus a local model through Ollama |
| OpenShorts (mutonby/openshorts, hosted at openshorts.io) | not checked | MIT per its fork | Face tracking and word-level captions, runs in Docker |

clipsmith is the first to try: MIT, offline, no key, and built for a laptop.

## 5. Courses and communities to learn from

Free and public:

- **Content Rewards Academy**, inside the Content Rewards Whop (free to join).
- **Skool "Business Ideas" community** has public lessons on clipping:
  [How much can you earn clipping videos?](https://www.skool.com/business-ideas/classroom/40a2405c?md=a6d69852c314446582534ff58ec870f0)
  and [Clipping & Content Rewards](https://www.skool.com/business-ideas/clipping-content-rewards-steal-content-legally-and-get-paid-for-it).
- **YouTube full courses**: [Full Clipping Course For Beginners (Whop/Prime Oracles) 2026](https://www.youtube.com/watch?v=TBJOfAhWUQo),
  [How to Start Clipping From ZERO on Content Rewards](https://www.youtube.com/watch?v=6o6_OmvAfQU),
  [How I'd Start Whop Clipping On Easy Mode Using AI](https://www.youtube.com/watch?v=3akla--A8Ik),
  [I Tried Every Clipping Platform So You Don't Have To](https://www.youtube.com/watch?v=eaYPT1Remus).
- **Channels that show up most in the data**: Ethan's Hustle, Skai Generated,
  Alex Paul | Clipping, Caleb Ortega, Nathan Johnson, Jay Brainard.

Paid: ClipCash Course and "Reward Millionaire" on Whop. Paid course material is
the seller's copyrighted content; this kit does not pull it, and the free
sources above cover the same ground.

## 6. Instagram: watching 2,000 Reels

- **Free route:** `transcribe.py --urls reels.txt --cookies-from-browser chrome`
  on your own PC. It needs a list of Reel URLs first, and it uses your logged-in
  Instagram session. Instagram limits and sometimes locks accounts that fetch
  hundreds of videos quickly, and automated collection is against Meta's terms.
  Use a spare account, keep the default delay, and do a few hundred a day.
- **Paid route:** scraping services reachable from this workspace can list a
  user's Reels and return transcripts per call. You chose free, so I did not use them.
- **Cheaper in effort:** the same creators post the same advice on YouTube
  Shorts, and 928 of those are already in `data/clips.csv` with no login needed.

## 7. Not done yet

- **Transcripts cover 182 of 1,569 videos** (the 182 most-viewed long videos
  about clipping, minus one with no captions). They came through the connected
  Firecrawl service at 5 credits each (915 credits) until the credits ran out.
  `PLAYBOOK.md` is built from them. The remaining 153 long clipping videos are
  listed in `data/todo_urls.txt` for the free route:
  `python transcribe.py --urls data\todo_urls.txt` on your own PC (YouTube
  blocks free transcript requests from cloud servers).
- **`transcribe.py` is still untested on live video** for the same reason.
- **No Instagram or Facebook data.**
- **Content Rewards sign-up** is still unfinished (no code arrived by email).
- **No clip has been produced or posted.** Nothing here has earned money.
