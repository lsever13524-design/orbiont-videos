# Hook Lab

Finds hooks that went viral, checks that they worked for several different channels, then tests them on your own videos. No AI: only search, rules and counting.

## What it does every day (`python hooklab.py daily`)
1. **Check**: for each of your posted videos that has a test hook and is at least 48 hours old, it reads views and likes (and watch % if set up). Every video is measured at the same age, so the comparison is fair.
2. **Hunt**: it searches YouTube Shorts from the last 30 days for each search term in `config.json`. It keeps a video as "viral" when it has at least 100,000 views and at least 5 times as many views as its channel has subscribers.
3. **Prove**: it turns each viral title into a hook pattern ("2 types of people at the gym" becomes `2 types of people [X]`). A pattern is **proven** only when viral videos from at least 3 different channels use it. Proof builds up day by day, and videos older than 120 days are dropped.
4. **Assign**: each video in Studio that is still waiting for review gets a hook. 80% of the time it gets the best pattern so far, and 20% of the time a proven pattern that hasn't been tested enough yet. The hook goes at the top of the caption, and you can still edit it before you approve.
5. **Score**: once a pattern has 3 measured videos, it is compared with your usual views for that format. At 20% or more above usual it becomes a **winner** and gets picked most often. At 30% or more below usual it becomes a **loser** and is no longer used.

Results show in Studio under **Hooks → Proven hooks**, with links to the viral videos that prove each pattern. From there you can **Block** a pattern, or use one that only has 1–2 channels of proof anyway.

## Setup (about 15 minutes, once)
1. **Python 3.9+** on the PC. This script needs no extra packages.
2. **YouTube API key**: open console.cloud.google.com and use the project your uploader already uses (or create one). Enable **YouTube Data API v3**, then go to Credentials → Create credentials → API key. The key is free; the daily run uses about 1,500 of the 10,000 free units a day.
3. **Supabase service key**: in Supabase go to Project settings → API → `service_role` key. It can write to your tables, so keep it on the PC only and never put it in the website.
4. Paste both keys into `run_daily.bat` (or set them as Windows environment variables named `YOUTUBE_API_KEY` and `SUPABASE_SERVICE_KEY`).
5. In `config.json`, put your channel IDs in `my_youtube_channel_ids`, e.g. `["UCxxxx..."]`. You find them at youtube.com/account_advanced. This lets the Lab find your posted videos when the posting step doesn't save the YouTube ID.
6. **Schedule it**: open Task Scheduler → Create Basic Task → Daily, 07:00 → Start a program → choose `run_daily.bat`.
7. Optional, for watch %: follow the steps at the top of `make_token.py`.

The first run takes a minute or two. Run `python hooklab.py status` any time to see the patterns in the window. Everything that happens is written to `hooklab.log`.

## Connecting it to the generator (so the hook is ON the video, not just in the caption)
Right now the hook goes into the caption (and into the title if you set `"hook_as_title": true`). To also draw it as the opening text, add this to `gen.py` where it picks the opening text:

```python
from hooklab import pick_hook
h = pick_hook(fmt, topic)          # fmt like "two_types", topic "main" / "gym" / "winterarc"
if h:
    opening_text = h["hook"]       # draw this instead of the usual title card
    video_data["hook"] = h["hook"]               # save both into the Studio row,
    video_data["hook_pattern"] = h["pattern"]    # so the Lab knows what it is testing
```
`pick_hook` works offline (it reads `hooklab_data.json`). When there aren't any proven hooks for a format yet, it returns `None` and the generator keeps its own text. Once gen.py sets `hook`, the daily assign step leaves that video alone.

**Posting step:** if the uploader saves the YouTube video ID into the Studio row as `yt_id`, the Lab matches results exactly. If not, it matches by title on your channel.

## Tuning (all in config.json)
| Setting | Default | Meaning |
|---|---|---|
| `queries` | per topic | what to search on YouTube |
| `viral_min_views` | 100000 | minimum views to count as viral |
| `viral_views_per_sub` | 5 | views must be this many times the channel's subscribers |
| `proof_min_channels` | 3 | different channels needed to call a hook proven |
| `explore_share` | 0.2 | share of videos that test new hooks |
| `min_tests` | 3 | your videos needed before a winner/loser verdict |
| `winner_lift` / `loser_lift` | 1.2 / 0.7 | thresholds vs your usual views |
| `topic_words` | lists | the words used to write your version of each hook |

## Limits
- It reads YouTube Shorts **titles**, because on Shorts the title is usually the hook. It doesn't download other people's videos to read the text on screen, since YouTube's terms forbid that.
- TikTok and Instagram don't let ordinary accounts search viral videos automatically, so YouTube is the only source.
- Openers it doesn't have a rule for (shown as "Spotted opener" in Studio) are tracked but not used automatically, because writing a new version needs a template. To add one, add a line to `RULES` in `hooklab.py`.
