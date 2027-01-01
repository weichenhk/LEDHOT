// Takes a reader's message, keeps it, then mails it to the maintainer.
// A message is never lost to a mail failure: the row stays with mailed = 0.
const SITE = "https://weichenhk.github.io", HOME = `${SITE}/LEDHOT/`;
const reply = status => new Response(null, { status, headers: { "Access-Control-Allow-Origin": SITE, "Cache-Control": "no-store", Vary: "Origin" } });
const email = text => /^[\w.!#$%&'*+/=?^`{|}~-]+@[a-z0-9.-]+\.[a-z]{2,}$/i.test(text);

export default {
  async fetch(request, env) {
    if (request.method !== "POST" || request.headers.get("Origin") !== SITE) return reply(403);
    // The address is only a counter key. It is never stored or mailed.
    if (!(await env.LIMIT.limit({ key: request.headers.get("CF-Connecting-IP") ?? "" })).success) return reply(429);
    const text = await request.text();
    let hit;
    try { hit = text.length < 20000 && JSON.parse(text); } catch {}
    const { page, message, contact, website } = hit || {};
    if (![page, message, contact].every(v => typeof v === "string") || website !== "") return reply(400); // people can't see the website box
    if (!page.startsWith(HOME) || page.length > 300 || !message.trim() || message.length > 2000 || contact.length > 200) return reply(400);
    const country = request.headers.get("CF-IPCountry") ?? "";
    const row = await env.DB.prepare("INSERT INTO messages (page, country, message, contact) SELECT ?, ?, ?, ? WHERE (SELECT count(*) FROM messages WHERE time >= date('now')) < 100 RETURNING id")
      .bind(page, country, message.trim(), contact.trim()).first();
    if (!row) return reply(429);
    try {
      const subject = `LEDHOT 留言 ${row.id}：${message.trim().replace(/\s+/g, " ").slice(0, 40)}`;
      const how = !contact.trim() ? "没留联系方式，回不了。"
        : `${contact.trim()}\n${email(contact.trim()) ? "要回就点上面的邮箱新写一封，别直接按“回复”，直接按对方收不到。" : ""}`;
      await env.MAIL.send({ from: { email: env.MAIL_FROM, name: "LEDHOT 留言" }, to: env.MAIL_TO, subject,
        text: `${message.trim()}\n\n--\n联系方式：${how}\n页面：${page}\n国家或地区：${country || "不知道"}\n` });
      await env.DB.prepare("UPDATE messages SET mailed = 1 WHERE id = ?").bind(row.id).run();
    } catch (error) {
      console.error("Message kept but not mailed", row.id, error.code ?? error.message);
    }
    return reply(204);
  },
};
