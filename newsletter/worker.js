// A separate Worker handles /field-notes/* only. No bindings on the Pages mirror.
const root = "/field-notes/";
const notice = "field-notes-v1";
const escape = value => String(value).replaceAll("&", "&amp;").replaceAll("<", "&lt;")
  .replaceAll(">", "&gt;").replaceAll('"', "&quot;");
const hex = bytes => Array.from(bytes, b => b.toString(16).padStart(2, "0")).join("");
const codePattern = /^[0-9a-f]{20}$/;
const emailPattern = /^[a-z0-9_+.%'-]+@[a-z0-9-]+(?:\.[a-z0-9-]+)+$/;

function page(title, content = "", status = 200) {
  return new Response(`<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>${title} | LEDHOT</title>
<style>body{font:17px/1.65 system-ui;color:#162d52;background:#f5f7fb;margin:6vh auto;padding:0 18px;max-width:580px}
main{padding:clamp(18px,5vw,42px);background:white;border-radius:18px}a{color:#254fd7}h1{line-height:1.15}
input,button{padding:12px;font:inherit;border:1px solid #748299;border-radius:8px}
input[type=email],input[type=text]{width:100%;box-sizing:border-box}label{display:block;margin:18px 0}
button{background:#254fd7;color:white;cursor:pointer}small{display:block;margin-top:24px}</style>
<main><a href="/en/#updates">← LEDHOT Field Notes</a><h1>${title}</h1>${content}</main></html>`, {
    status, headers: {
      "Content-Type": "text/html;charset=utf-8", "Cache-Control": "no-store",
      "Referrer-Policy": "no-referrer", "X-Robots-Tag": "noindex, nofollow",
      "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
    }
  });
}

function signup(env) {
  return page("Get Field Notes by email", `<p>One LED wall question at a time. Up to two emails per month. All tools stay free to use without subscribing.</p>
<form method="post" action="${root}"><label>Email address<input type="email" name="email" autocomplete="email" maxlength="254" required></label>
<label><input type="checkbox" name="consent" value="${notice}" required> I want LEDHOT Field Notes. I can unsubscribe in any issue.</label>
<button>Send confirmation code</button></form>
<small>${escape(env.OPERATOR)} · ${escape(env.ADDRESS)}<br>Cloudflare processes this form. Resend sends the code and manages the confirmed list.
We use keyed email and network identifiers for abuse prevention and keep a record of consent. No calculator data is included.
<a href="${escape(env.PRIVACY_URL)}">Privacy and deletion</a> · <a href="mailto:${escape(env.REPLY_TO)}">Contact</a></small>`);
}

function challenge(email = "") {
  return page("Confirm your email", `<p>Enter the code from LEDHOT within 20 minutes. Allow a few minutes for delivery. If you requested several codes, use the newest one.</p>
<form method="post" action="${root}confirm"><label>Email address<input type="email" name="email" value="${escape(email)}" required autocomplete="email"></label>
<label>Confirmation code<input type="text" name="code" required autocomplete="one-time-code" maxlength="36" spellcheck="false"></label>
<button>Confirm subscription</button></form><p><a href="${root}">Request another code</a></p>`);
}

async function form(request) {
  if (request.headers.get("Content-Type")?.split(";")[0] !== "application/x-www-form-urlencoded" || !request.body) return;
  const decoder = new TextDecoder();
  let content = "", size = 0;
  for await (const chunk of request.body) {
    size += chunk.length;
    if (size > 2048) return;
    content += decoder.decode(chunk, {stream:true});
  }
  return new URLSearchParams(content + decoder.decode());
}

async function digest(env, text) {
  const enc = new TextEncoder();
  const key = await crypto.subtle.importKey("raw", enc.encode(env.DIGEST_KEY),
    {name:"HMAC", hash:"SHA-256"}, false, ["sign"]);
  return hex(new Uint8Array(await crypto.subtle.sign("HMAC", key, enc.encode(text))));
}

async function resend(env, path, method, body, idempotency) {
  const key = path === "/emails" ? env.SEND_KEY : env.CONTACT_KEY;
  const headers = {Authorization:"Bearer " + key, "Content-Type":"application/json"};
  if (idempotency) headers["Idempotency-Key"] = idempotency;
  const response = await fetch("https://api.resend.com" + path, {
    method, headers, body:JSON.stringify(body), redirect:"manual", signal:AbortSignal.timeout(8000)
  });
  if (method === "GET" && response.status === 404) return null;
  if (!response.ok) throw new Error("Provider request failed");
  return response.json();
}

async function subscribe(env, email) {
  const contact = await resend(env, "/contacts/" + encodeURIComponent(email), "GET");
  const topics = [{id:env.TOPIC, subscription:"opt_in"}];
  if (!contact) {
    const created = await resend(env, "/contacts", "POST", {email, segments:[{id:env.SEGMENT}], topics});
    if (!created.id) throw new Error("Missing contact");
  } else {
    // Keep global suppressions and every other product's preferences intact.
    if (contact.unsubscribed !== false || !contact.id || contact.email?.toLowerCase() !== email) return false;
    const path = "/contacts/" + encodeURIComponent(contact.id);
    const memberships = await resend(env, path + "/segments?limit=100", "GET");
    if (!memberships.data.some(item => item.id === env.SEGMENT)) {
      // Never guess when a large shared list needs manual verification.
      if (memberships.has_more) throw new Error("Check segment membership");
      await resend(env, path + "/segments/" + env.SEGMENT, "POST");
    }
    await resend(env, path + "/topics", "PATCH", topics);
  }
  return true;
}

async function requestCode(env, email, recipient, ip, now) {
  const network = await digest(env, "ip:" + ip);
  const code = hex(crypto.getRandomValues(new Uint8Array(10)));
  const proof = await digest(env, email + ":" + code);
  // One atomic reservation. Count even failed requests toward the shared budget.
  const db = env.DB;
  const [, reserved] = await db.batch([
    db.prepare("DELETE FROM requests WHERE created <= ?").bind(now - 86400),
    db.prepare(`INSERT INTO requests SELECT ?,?,?,?,'pending'
      WHERE (SELECT count(*) FROM requests) < 40
        AND (SELECT count(*) FROM requests WHERE network=? AND created>?) < 5
        AND (SELECT count(*) FROM requests WHERE recipient=?) < 3
        AND NOT EXISTS (SELECT 1 FROM requests WHERE recipient=? AND created>?)`)
      .bind(proof, recipient, network, now, network, now - 3600, recipient, recipient, now - 300)
  ]);
  if (reserved.meta.changes !== 1) return page("Please wait", "<p>Use the most recent code or try again later.</p>", 429);
  try {
    const result = await resend(env, "/emails", "POST", {
      from:"LEDHOT Field Notes <" + env.FROM + ">", reply_to:env.REPLY_TO, to:[email],
      subject:"Confirm your LEDHOT Field Notes subscription",
      text:`Your code is ${code}\n\nEnter it within 20 minutes at ${env.ORIGIN}${root}confirm to receive up to two issues a month.\nIf you did not request this, ignore this message. You will not be subscribed.\n\n${env.OPERATOR}\n${env.ADDRESS}\n${env.PRIVACY_URL}`
    }, "field-notes/" + proof);
    if (!result.id) throw new Error("Missing delivery ID");
  } catch (error) {
    await db.prepare("UPDATE requests SET state='failed' WHERE proof=?").bind(proof).run();
    throw error;
  }
  return challenge(email);
}

async function confirm(env, email, recipient, code, now) {
  const db = env.DB;
  const proof = await digest(env, email + ":" + code);
  const claimed = await db.prepare(`UPDATE requests SET state='in_progress'
    WHERE proof=? AND recipient=? AND state='pending' AND created>?
      AND created=(SELECT max(created) FROM requests WHERE recipient=?)`)
    .bind(proof, recipient, now - 1200, recipient).run();
  if (claimed.meta.changes !== 1) return page("Invalid or expired code", `<a href="${root}confirm">Try again</a>`, 400);
  let subscribed = false;
  try {
    subscribed = await subscribe(env, email);
  } catch (error) {
    await db.prepare("UPDATE requests SET state='failed' WHERE proof=?").bind(proof).run();
    throw error;
  }
  if (!subscribed) {
    await db.prepare("UPDATE requests SET state='failed' WHERE proof=?").bind(proof).run();
    return page("Subscription unchanged", "<p>Existing email preferences prevent this signup. Contact the editor for help.</p>", 409);
  }
  await db.batch([
    db.prepare("UPDATE requests SET state='done' WHERE proof=?").bind(proof),
    db.prepare("INSERT OR REPLACE INTO consents VALUES (?,?,?)").bind(recipient, notice, now)
  ]);
  return page("Subscription confirmed", "<p>You can unsubscribe using the link in any issue.</p>");
}

async function handle(request, env) {
  const url = new URL(request.url);
  if (url.origin !== env.ORIGIN || url.protocol !== "https:" || !["pilot","open"].includes(env.MODE)
      || ![root, root+"confirm"].includes(url.pathname)) return page("Not found", "", 404);
  if (env.NOTICE !== notice || !env.DB || !env.SEND_KEY || !env.CONTACT_KEY || !(env.DIGEST_KEY?.length >= 32)
      || !env.OPERATOR || !env.ADDRESS || !env.PRIVACY_URL?.startsWith(url.origin + "/")
      || ![env.FROM, env.REPLY_TO].every(v => v && emailPattern.test(v))
      || ![env.TOPIC, env.SEGMENT].every(v => v && /^[a-f0-9-]{36}$/i.test(v))) {
    return page("Subscriptions unavailable", "", 503);
  }
  const initial = url.pathname === root;
  if (request.method === "GET") return initial ? signup(env) : challenge();
  if (request.method !== "POST") return page("Method not allowed", "", 405);
  if (request.headers.get("Origin") !== url.origin) return page("Invalid origin", "", 403);
  const fields = await form(request);
  const email = fields?.get("email")?.trim().toLowerCase();
  if (!email || email.length > 254 || !emailPattern.test(email) || email.includes("..") ||
      fields.getAll("email").length !== 1 || (initial && fields.get("consent") !== notice)) {
    return page("Check your details", "<p>Enter a valid email and confirm your choice.</p>", 400);
  }
  if (env.MODE === "pilot" && !env.PILOT_EMAILS?.split(",").includes(email)) return page("Closed pilot", "", 403);
  const now = Math.floor(Date.now()/1000);
  const recipient = await digest(env, "email:" + email);
  if (initial) {
    const ip = request.headers.get("CF-Connecting-IP");
    if (!ip) return page("Unavailable", "", 503);
    return requestCode(env, email, recipient, ip, now);
  }
  const code = fields.get("code")?.trim().toLowerCase();
  if (!code || !codePattern.test(code)) return page("Check your code", "", 400);
  return confirm(env, email, recipient, code, now);
}

export default {
  async fetch(request, env) {
    try {
      return await handle(request, env);
    } catch {
      // No email, request data, provider URLs, or response bodies in logs.
      console.error(JSON.stringify({event:"field_notes_unavailable"}));
      return page("Unable to confirm", "<p>Please request a new code later.</p>", 503);
    }
  }
};
