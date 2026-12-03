# Orbiont run (Claude scheduled task). Two runs a day: DAY and NIGHT (the prompt says which). Keep it lean: no browser, no screenshots, short outputs.

DATA = Supabase project guhydijrpxkyclkpbkfr, via the Supabase execute_sql tool (the workspace itself can't reach Supabase).
  studio_videos(id, data jsonb, status pending|approved|rejected|posted, batch, decided_at)   studio_replies(id, data jsonb, status, draft)   studio_kv(key, value jsonb)
The phone site (site/ in this repo, Cloudflare Pages) shows it. The old claude.ai Studio artifact is retired: don't write to it.
Composio session id: cold. Rule: never post the same video to two IG accounts or two YT channels. Never like/comment on other people's videos.
Workbench cells have a hard 180 s limit: max 6 post jobs per cell.

1. Clone: `git clone --depth 1 https://github.com/lsever13524-design/orbiont-videos /home/claude/ov` (add_repo first if needed, push access).
2. POST: `select id,data,status from studio_videos where status='approved' order by decided_at`. niche = data.niche or "main".
   Per niche take: main 2, gym 2, winterarc 1. Job {id, niche, title, caption, format (spaces→_, fallback vs_rating), n: 0/1 index within niche,
   yt: (main/gym) and not data.posted.yt, ig: only for the FIRST job of each niche and not data.posted.ig}.
   Send post_wb.py to COMPOSIO_REMOTE_WORKBENCH with __JOBS__ replaced. For each result: merge successful ids into data.posted.
   status='posted' only if nothing failed; if YT failed (e.g. quotaExceeded) keep status 'approved' (retries next run, IG won't repeat).
   If any YT result says quotaExceeded, skip YT for the rest of this run. Save successful results to p.json; `python3 brain.py record p.json`.
3. REPLIES: `select * from studio_replies where status='approved'` → reply_wb.py with __REPLIES__ = [{rid: id, platform, account, cid, draft}] from data;
   set status 'posted' for ok ones.
4. DAY RUN ONLY:
   a. LEARN: `python3 brain.py due` → if not empty, send stats_wb.py with __DUE__ replaced; save JSON to s.json; `python3 brain.py learn s.json`.
   b. ENGAGE: `python3 brain.py recent` → POSTS; SEEN = `select id from studio_replies`. Send engage_wb.py with both replaced; save output to e.json.
      `python3 brain.py update e.json` → upsert studio_kv key 'stats' = contents of stats.json.
      For each new comment: write a short friendly reply in the account's voice (max 1 sentence, no links, no hashtags, no "check my app";
      spam/hate → draft ""). Insert studio_replies(id=cid, data={platform, account, cid, post, where, author, text}, draft, status 'pending' or 'rejected' if draft "").
   c. RENDER: `./daily.sh` (renders 10: main 4, gym 4, winterarc 2; 540p previews into site/p/; pushes → Cloudflare redeploys). It prints the list.
   d. Insert each into studio_videos (id, batch YYYYMMDD, status 'pending', data {batch, file: "<id>.mp4", title, caption, niche, format, seconds: 30,
      targets (main: "YouTube Orbiont (+ Instagram @orbiontapp if first)", gym: "YouTube Glow-Up Grid (+ Instagram @orbiont.gym if first)", winterarc: "Instagram @orbiont.winterarc")}).
5. `git add -A; git commit -m "run"; git push`.
6. RANDOM TIME: update_trigger on THIS scheduled task with a new random time for tomorrow:
   DAY → `CRON_TZ=Europe/Ljubljana M H * * *` with H random 10–15, M random 1–58; NIGHT → H random 20–23.
Finish with one line: posted N (YT a, IG b), replies R, rendered M, total views V.
