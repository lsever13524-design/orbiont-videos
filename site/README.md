# Orbiont Studio (phone site)
Static site, no build step. Cloudflare Pages: connect this repo, build command empty, output directory `site`.
Login: email link (Supabase Auth). Only lseversakelsek@gmail.com can read or change data (row level security).
After deploy: Supabase → Authentication → URL Configuration → Site URL + Redirect URLs = the Pages URL.
