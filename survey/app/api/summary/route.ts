import {env} from "cloudflare:workers";
export const dynamic = "force-dynamic";

// Only release popular options. Small counts remain private, even to other voters.
export async function GET() {
  if (!env.DB) return Response.json({error:"offline"},{status:503});
  const rows = await env.DB.prepare("SELECT bucket, votes FROM tally WHERE votes >= 5 ORDER BY votes DESC, bucket ASC").all();
  return Response.json({version:1,minimum:5,options:rows.results},{headers:{"cache-control":"public, max-age=600","access-control-allow-origin":"*"}});
}
