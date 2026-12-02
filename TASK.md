# Daily run (Claude scheduled task). Keep it lean: no browser, no screenshots, no previews, short outputs.

Studio artifact slug: 491c5fe5-6fdc-44b2-a0aa-c56a7931f16c (db: videos/<id>, status pending|approved|rejected|posted).
Composio session id: cold. Rule: never post the same video to two IG accounts or two YT channels.

1. Clone: `git clone --depth 1 https://github.com/lsever13524-design/orbiont-videos /home/claude/ov` (add_repo first if needed, push access).
2. LEARN: `python3 brain.py due` → if not empty, send stats_wb.py to COMPOSIO_REMOTE_WORKBENCH with __DUE__ replaced; save the printed JSON to s.json; `python3 brain.py learn s.json`.
3. POST: db_query Studio videos where status == approved. Niche = doc.niche or "main". Take the 2 oldest (by decidedAt) per niche.
   For each, title = doc.title, caption = doc.caption, format = doc.format with spaces→_ (fallback vs_rating).
   Send post_wb.py with __JOBS__ replaced (one cell, ≤6 jobs). Then db_write update each doc: status "posted", posted {yt, ig}.
   Save the result list to p.json; `python3 brain.py record p.json`.
4. RENDER: `./daily.sh` (renders 6 new videos + previews, pushes). It prints tonight's list.
5. STUDIO: publish_files (mode patch) the new previews/<id>.mp4 as v/<id>.mp4 to the Studio artifact (get_artifact for base_version),
   then db_write set videos/<id> with {batch: YYYYMMDD as number, file: "<id>.mp4", title, caption, niche, format, seconds: 30,
   status: "pending", targets (main: "YouTube Orbiont + Instagram @orbiontapp", gym: "YouTube Glow-Up Grid + Instagram @orbiont.gym",
   winterarc: "Instagram @orbiont.winterarc")}.
6. `git add -A; git commit -m "daily"; git push`. Finish with one line: posted N, rendered M, learned K.
