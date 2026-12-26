import { env } from "cloudflare:workers";
import { validate } from "../../../lib/choices";

export const dynamic = "force-dynamic";

export async function POST(request: Request) {
  const respond = (ok:boolean,status:number) => Response.json({ok},{status,headers:{"cache-control":"no-store"}});
  const length = Number(request.headers.get("content-length"));
  if (!Number.isInteger(length) || length < 1 || length > 1024) {
    await request.body?.cancel();
    return respond(false,413);
  }
  // Consume bounded request bodies before returning. Otherwise the local
  // worker proxy can forward residual bytes on the next keep-alive request.
  const raw = await request.text();
  const site = request.headers.get("sec-fetch-site");
  if (site && site!=="same-origin") return respond(false,403);
  if (!request.headers.get("content-type")?.startsWith("application/json")) return respond(false,415);
  let input: unknown;
  try {input = JSON.parse(raw);} catch {return respond(false,400);}
  const answers = validate(input);
  if (!answers) return respond(false,400);
  const db = env.DB;
  if (!db) return respond(false,503);
  if (new URL(request.url).searchParams.get("check")==="1") {
    await db.prepare("SELECT COUNT(*) AS n FROM tally").first();
    return respond(true,200);
  }
  const sql="INSERT INTO tally (bucket, votes) VALUES (?1, 1) ON CONFLICT(bucket) DO UPDATE SET votes = votes + 1";
  await db.batch(answers.map(key=>db.prepare(sql).bind(key)));
  return respond(true,200);
}
