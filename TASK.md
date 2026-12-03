# Orbiont run (Claude scheduled task). Two runs a day: DAY and NIGHT (the prompt says which). Keep it lean: no browser, no screenshots, short outputs.

Studio artifact slug: 491c5fe5-6fdc-44b2-a0aa-c56a7931f16c (db: videos/<id>, replies/<cid>, status/stats).
Composio session id: cold. Rule: never post the same video to two IG accounts or two YT channels. Never like/comment on other people's videos.

1. Clone: `git clone --depth 1 https://github.com/lsever13524-design/orbiont-videos /home/claude/ov` (add_repo first if needed, push access).
2. POST: db_query Studio videos where status == approved; niche = doc.niche or "main"; oldest decidedAt first.
   Per niche take: main 2, gym 2, winterarc 1. Jobs: {id, niche, title, caption, format (spaces→_, fallback vs_rating), n: 0/1 index within niche,
   yt: true (main/gym), ig: true only for the FIRST job of each niche}. So per run: YT 2 main + 2 gym, IG 1 per account.
   Send post_wb.py to COMPOSIO_REMOTE_WORKBENCH with __JOBS__ replaced (one cell). db_write update each doc: status "posted", posted {yt, ig}.
   Save the result list to p.json; `python3 brain.py record p.json`.
3. REPLIES: db_query replies where status == approved → send reply_wb.py with __REPLIES__ = [{rid: doc id, platform, account, cid, draft}];
   db_write status "posted" for ok ones.
4. DAY RUN ONLY:
   a. LEARN: `python3 brain.py due` → if not empty, send stats_wb.py with __DUE__ replaced; save JSON to s.json; `python3 brain.py learn s.json`.
   b. ENGAGE: `python3 brain.py recent` → POSTS; SEEN = ids of all replies docs (db_list replies). Send engage_wb.py with both replaced; save to e.json.
      `python3 brain.py update e.json` → db_write set status/stats with the contents of stats.json.
      For each new comment: write a short friendly reply in the account's voice (max 1 sentence, no links, no hashtags, no "check my app";
      skip spam/hate with draft ""). db_write set replies/<cid> {platform, account, cid, post, where, author, text, draft, status: "pending"}
      (comments with empty draft: status "rejected").
   c. RENDER: `./daily.sh` (renders 10: main 4, gym 4, winterarc 2 + previews, pushes). It prints the list.
   d. STUDIO: publish_files (mode patch) previews/<id>.mp4 as v/<id>.mp4 to the Studio (get_artifact for base_version),
      then db_write set videos/<id> {batch: YYYYMMDD number, file: "<id>.mp4", title, caption, niche, format, seconds: 30, status: "pending",
      targets (main: "YouTube Orbiont (+ Instagram @orbiontapp if picked first)", gym: "YouTube Glow-Up Grid (+ Instagram @orbiont.gym if picked first)",
      winterarc: "Instagram @orbiont.winterarc")}.
5. `git add -A; git commit -m "run"; git push`.
6. RANDOM TIME: update_trigger on THIS scheduled task with a new random time for tomorrow:
   DAY → `CRON_TZ=Europe/Ljubljana M H * * *` with H random 10–15, M random 1–58; NIGHT → H random 20–23.
   (Day task id trig_01SVaaVUKTvAGxa2tpjfjcXJ; night task id in the prompt.)
Finish with one line: posted N, replies R, rendered M, total views V.
