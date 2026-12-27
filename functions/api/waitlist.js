// POST /api/waitlist: one sign-up for the Housewise test list (a Cloudflare Pages Function).
//
// Storage: Cloudflare D1, binding WAITLIST, a database created with jurisdiction "eu", so the
// data is stored and processed in the EU only. Schema: db/waitlist.sql.
// What is kept: the day (no time), the email, the optional answer to "What would you build
// first?" (max 300 characters) and the page language. No IP address, no cookie, no tracking.
// Nobody's email ever goes into git: the list lives only in the database.

const EMAIL = /^[^\s@<>"',;()]{1,64}@[^\s@<>"',;()]{1,185}\.[a-z]{2,24}$/i;
const LANGS = new Set(["en", "fa", "sv"]);
const ORIGINS = /^(https:\/\/(housewise\.dev|([a-z0-9-]+\.)?housewise-5f6\.pages\.dev)|http:\/\/(localhost|127\.0\.0\.1)(:\d+)?)$/;
const DAILY_CAP = 500; // more sign-ups than this in one UTC day = someone is flooding the form

const reply = (body, status = 200) =>
  new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store" },
  });

export async function onRequest({ request, env }) {
  if (request.method !== "POST") return reply({ ok: false, error: "method" }, 405);
  if (!ORIGINS.test(request.headers.get("origin") || "")) return reply({ ok: false, error: "origin" }, 403);
  if (!(request.headers.get("content-type") || "").includes("application/json"))
    return reply({ ok: false, error: "type" }, 415);
  if (!env.WAITLIST) return reply({ ok: false, error: "not_ready" }, 503);

  const raw = await request.text();
  if (raw.length > 4000) return reply({ ok: false, error: "too_large" }, 413);
  let data;
  try {
    data = JSON.parse(raw);
  } catch {
    return reply({ ok: false, error: "bad_json" }, 400);
  }
  if (!data || typeof data !== "object") return reply({ ok: false, error: "bad_json" }, 400);
  // Honeypot: a field people never see. Bots fill it; they get "ok" and nothing is stored.
  if (data.website) return reply({ ok: true });

  const email = String(data.email || "").trim().toLowerCase();
  const idea = String(data.idea || "").replace(/\s+/g, " ").trim().slice(0, 300);
  const lang = LANGS.has(data.lang) ? data.lang : "en";
  if (email.length > 254 || !EMAIL.test(email)) return reply({ ok: false, error: "email" }, 400);
  if (data.consent !== true) return reply({ ok: false, error: "consent" }, 400);

  const day = new Date().toISOString().slice(0, 10);
  try {
    // One trip to the database (it answers one write at a time; crowd test 27 Dec): the daily cap and the
    // insert in one statement. The same email twice keeps one row; a new answer replaces an empty one.
    const res = await env.WAITLIST.prepare(
      "INSERT INTO signups (day, email, idea, lang) SELECT ?1, ?2, ?3, ?4 " +
        "WHERE (SELECT COUNT(*) FROM signups WHERE day = ?1) < ?5 " +
        "ON CONFLICT(email) DO UPDATE SET idea = CASE WHEN excluded.idea <> '' THEN excluded.idea ELSE signups.idea END"
    )
      .bind(day, email, idea, lang, DAILY_CAP)
      .run();
    if (!res.meta || !res.meta.changes) return reply({ ok: false, error: "busy" }, 429);
  } catch {
    return reply({ ok: false, error: "store" }, 503);
  }
  return reply({ ok: true });
}
