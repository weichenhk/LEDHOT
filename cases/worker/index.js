// Serves the public build and counts copies. It stores the day, page, item and country, nothing about the person.
import files from "./files.js"; // written by `python -m cases.site --public`

const ITEMS = {
  "high-school-video-scoreboard-cost": ["note", "scope", "questions"],
  "free-school-scoreboards": ["sheet", "questions"],
  "video-board-tariffs": ["email"],
};

function serve(request, url) {
  if (!["GET", "HEAD"].includes(request.method)) return new Response(null, { status: 405, headers: { Allow: "GET, HEAD" } });
  const clean = url.pathname.replace(/\/+$/, "").replace(/\.html$/, "").replace(/^\/index$/, "") || "/";
  if (clean !== url.pathname && Object.hasOwn(files, clean)) {
    url.pathname = clean;
    return Response.redirect(url.href, 301);
  }
  const found = url.pathname.startsWith("/") && Object.hasOwn(files, url.pathname);
  const { type, tag, body } = files[found ? url.pathname : "404"];
  const headers = {
    "Content-Type": type,
    "Cache-Control": type === "font/woff2" ? "public, max-age=604800" : "public, max-age=0, must-revalidate",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
  };
  if (found) {
    headers.ETag = `"${tag}"`;
    if (request.headers.get("If-None-Match")?.includes(tag)) return new Response(null, { status: 304, headers });
  }
  const bytes = request.method === "HEAD" ? null : Uint8Array.from(atob(body), c => c.charCodeAt(0));
  return new Response(bytes, { status: found ? 200 : 404, headers });
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.hostname === "www.videowallscout.com") {
      url.hostname = "videowallscout.com";
      return Response.redirect(url.href, 301);
    }
    if (url.pathname !== "/api/copied") return serve(request, url);
    if (request.method !== "POST") return new Response(null, { status: 405, headers: { Allow: "POST" } });
    if (request.headers.get("Sec-Fetch-Site") !== "same-origin") return new Response(null, { status: 403 });
    const { success } = await env.LIMIT.limit({ key: request.headers.get("CF-Connecting-IP") ?? "" });
    if (!success) return new Response(null, { status: 429 });
    const text = await request.text();
    let hit;
    try { hit = text.length < 200 && JSON.parse(text); } catch {}
    if (!hit || !Object.hasOwn(ITEMS, hit.page) || !ITEMS[hit.page].includes(hit.item)) return new Response(null, { status: 400 });
    await env.DB.prepare("INSERT INTO copied (day, page, item, country) VALUES (date('now'), ?, ?, ?)")
      .bind(hit.page, hit.item, request.cf?.country ?? "").run();
    return new Response(null, { status: 204 });
  },
};
