// TikTok for the Orbiont video machine (own TikTok developer app, no Composio).
//  GET  ?code=...   TikTok login callback: swaps the code for tokens (client secret = Edge Function secret TIKTOK_CLIENT_SECRET),
//                   stores them in tiktok_tokens (service role only) and sends the user back to the Studio.
//  POST + x-cron-token   called by pg_cron: sends the next approved main video to every connected TikTok account's inbox
//                   (drafts: open TikTok, add a sound, post). Unaudited apps can only send drafts / private posts.
import { createClient } from "npm:@supabase/supabase-js@2";

const CLIENT_KEY = "sbaw702s79wiy486gk";                       // public app id (sandbox "posting")
const SELF = "https://guhydijrpxkyclkpbkfr.supabase.co/functions/v1/tiktok";
const STUDIO = "https://orbiont-videos.pages.dev/";
const RAW = "https://raw.githubusercontent.com/lsever13524-design/orbiont-videos/main/v/";
const db = createClient(Deno.env.get("SUPABASE_URL")!, Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!);

async function token(body: Record<string, string>) {
  const r = await fetch("https://open.tiktokapis.com/v2/oauth/token/", {
    method: "POST", headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams({ client_key: CLIENT_KEY, client_secret: (Deno.env.get("TIKTOK_CLIENT_SECRET") ?? "").trim(), ...body }),
  });
  return await r.json();
}

async function fresh(row: { account: string; tokens: any }) {
  const t = row.tokens;
  if (t.expires_at && Date.now() < t.expires_at - 120_000) return t.access_token;
  const n = await token({ grant_type: "refresh_token", refresh_token: t.refresh_token });
  if (!n.access_token) throw new Error("refresh failed: " + JSON.stringify(n).slice(0, 200));
  const tokens = { ...t, ...n, expires_at: Date.now() + n.expires_in * 1000 };
  await db.from("tiktok_tokens").update({ tokens, updated_at: new Date().toISOString() }).eq("account", row.account);
  return tokens.access_token;
}

async function sendDraft(access: string, id: string) {
  let vid = new Uint8Array(await (await fetch(RAW + id + ".mp4")).arrayBuffer());
  if (vid.length < 10000) vid = new Uint8Array(await (await fetch(RAW + id.replace(/^n1_/, "") + ".mp4")).arrayBuffer());   // batch 1 files have no n1_ prefix
  if (vid.length < 10000) throw new Error("video not found: " + id);
  const init = await (await fetch("https://open.tiktokapis.com/v2/post/publish/inbox/video/init/", {
    method: "POST", headers: { Authorization: "Bearer " + access, "Content-Type": "application/json; charset=UTF-8" },
    body: JSON.stringify({ source_info: { source: "FILE_UPLOAD", video_size: vid.length, chunk_size: vid.length, total_chunk_count: 1 } }),
  })).json();
  const up = init?.data?.upload_url;
  if (!up) throw new Error("init failed: " + JSON.stringify(init).slice(0, 200));
  const put = await fetch(up, { method: "PUT", headers: { "Content-Type": "video/mp4", "Content-Range": `bytes 0-${vid.length - 1}/${vid.length}` }, body: vid });
  if (!put.ok) throw new Error("upload failed " + put.status);
  return init.data.publish_id as string;
}

Deno.serve(async (req) => {
  const url = new URL(req.url);
  if (req.method === "GET") {
    if (url.searchParams.get("check") === "1") {   // diagnostics without revealing anything: secret length + whitespace check
      const sec = Deno.env.get("TIKTOK_CLIENT_SECRET") ?? "";
      return new Response(JSON.stringify({ secret_len: sec.length, has_space: sec !== sec.trim(), key_len: CLIENT_KEY.length }), { headers: { "Content-Type": "application/json" } });
    }
    const code = url.searchParams.get("code");
    if (!code) return Response.redirect(STUDIO + "?tiktok=error&why=" + encodeURIComponent(url.searchParams.get("error") ?? "no code"), 302);
    const t = await token({ code, grant_type: "authorization_code", redirect_uri: SELF });
    if (!t.access_token) return Response.redirect(STUDIO + "?tiktok=error&why=" + encodeURIComponent(JSON.stringify(t).slice(0, 120)), 302);
    let name = t.open_id;
    try {
      const u = await (await fetch("https://open.tiktokapis.com/v2/user/info/?fields=display_name", { headers: { Authorization: "Bearer " + t.access_token } })).json();
      name = u?.data?.user?.display_name || name;
    } catch (_) { /* name stays open_id */ }
    await db.from("tiktok_tokens").upsert({ account: name, tokens: { ...t, expires_at: Date.now() + t.expires_in * 1000, niche: "main" }, updated_at: new Date().toISOString() });
    return Response.redirect(STUDIO + "?tiktok=connected&name=" + encodeURIComponent(name), 302);
  }
  // POST: cron only
  const { data: cron } = await db.from("tiktok_tokens").select("tokens").eq("account", "__cron").single();
  if (!cron || req.headers.get("x-cron-token") !== cron.tokens.token) return new Response("no", { status: 401 });
  const { data: accts } = await db.from("tiktok_tokens").select("account,tokens").neq("account", "__cron");
  const out: Record<string, string> = {};
  for (const a of accts ?? []) {
    try {
      const niche = a.tokens.niche ?? "main";
      const { data: v } = await db.from("studio_videos").select("id,data").in("status", ["approved", "posted"])
        .eq("data->>niche", niche).is("data->posted->>tt", null).or("data->>kind.is.null,data->>kind.neq.carousel").order("decided_at").limit(1);
      if (!v?.length) { out[a.account] = "nothing approved"; continue; }
      const access = await fresh(a); const pid = await sendDraft(access, v[0].id);
      const posted = { ...(v[0].data.posted ?? {}), tt: pid, tt_at: new Date().toISOString() };
      await db.from("studio_videos").update({ data: { ...v[0].data, posted } }).eq("id", v[0].id);
      out[a.account] = "draft sent: " + v[0].id;
    } catch (e) { out[a.account] = "ERR " + String(e).slice(0, 160); }
  }
  return new Response(JSON.stringify(out), { headers: { "Content-Type": "application/json" } });
});
