// Serves outputs/site/ and counts copies. It stores the day, page, item and country, nothing about the person.
const ITEMS = {
  "high-school-video-scoreboard-cost": ["note", "scope", "questions"],
  "free-school-scoreboards": ["sheet", "questions"],
  "video-board-tariffs": ["email"],
};

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.hostname === "www.videowallscout.com") {
      url.hostname = "videowallscout.com";
      return Response.redirect(url.href, 301);
    }
    if (url.pathname !== "/api/copied") return env.ASSETS.fetch(request);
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
