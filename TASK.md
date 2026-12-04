# Orbiont run (Claude scheduled task). DAY and NIGHT (the prompt says which). Be lean: no browser, no screenshots, no reading other files, short outputs.
Learning, Hook Lab and rendering run for free in GitHub Actions (.github/workflows/daily.yml, ml.py). Claude only posts, replies and reads Instagram.

DATA = Supabase project guhydijrpxkyclkpbkfr via execute_sql. studio_videos(id, data jsonb, status pending|approved|rejected|posted, batch, decided_at), studio_replies(id, data, status, draft), studio_kv(key, value).
Composio session id: cold. Never post one video to two IG accounts or two YT channels. Never like/comment on other people's videos. Workbench cell limit 180 s.

1. `git clone --depth 1 https://github.com/lsever13524-design/orbiont-videos /home/claude/ov` (add_repo push access first if needed).
2. POST: `select id,data from studio_videos where status='approved' order by decided_at`. Per niche (data.niche or main) take main 2, gym 2, winterarc 1.
   Job {id, niche, title, caption, format, n: index within niche (0/1), yt: niche in (main,gym) and not data.posted.yt, ig: first job of niche and not data.posted.ig}.
   Send post_wb.py with __JOBS__ replaced. Per result: data.posted = old posted + successful {yt, ig, fb} + at (fb = Facebook Page Reel, main niche only, posted with the IG slot) (keep the first at).
   status='posted' unless something failed (then keep 'approved'; quotaExceeded on YT → skip YT for the rest of the run).
2b. DAY RUN ONLY — CAROUSELS: `select id,data from studio_videos where status='approved' and data->>'kind'='carousel' order by decided_at`, max 1 per niche.
   Jobs {id, niche, title, caption, kind:"carousel", slides: data.slides, n: 0, yt:false, ig:true} → same post_wb.py cell (can share the cell with step 2 jobs).
   Note: step 2 must EXCLUDE carousels (add `and coalesce(data->>'kind','video')<>'carousel'`).
3. REPLIES: `select id,data,draft from studio_replies where status='approved'` → reply_wb.py (__REPLIES__=[{rid,platform,account,cid,draft}]) → status 'posted' for ok.
4. DAY RUN ONLY — ENGAGE: SINCE = `select coalesce(max(updated_at), now()-interval '2 days') from studio_replies` (ISO).
   Send engage_wb.py with __SINCE__ replaced; copy its printed JSON into /home/claude/ov/e.json; `python3 brain.py ingest e.json` → run ingest.sql with execute_sql.
   For each new comment write a 1-sentence friendly reply (no links/hashtags/app plugs; spam/hate → skip). Insert into studio_replies
   (id=cid, data={platform,account,cid,where,author,text}, draft, status 'pending') on conflict do nothing.
5. `git add brain.json; git commit -m run; git push`.
6. update_trigger THIS task to a new random time tomorrow: DAY `CRON_TZ=Europe/Ljubljana M H * * *` H 10–15, NIGHT H 20–23, M 1–58.
Finish with one line: posted N (YT a, IG b), replies R, total views V.
