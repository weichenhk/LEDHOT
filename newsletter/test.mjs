import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {test} from "node:test";
import {Miniflare, Response, convertV4MiniflareOptions} from "miniflare";

const file = name => readFileSync(new URL(name, import.meta.url), "utf8");
const origin = "https://led.example";
const email = "owner+test@example.org";
const segment = "78261eea-8f8b-4381-83c6-79fa7120f1cf";
const topic = "a6d24b8e-af0b-4c3c-be0c-359bbd97381e";
const subscriber = {email, consent:"field-notes-v1"};
const bindings = {NOTICE:subscriber.consent, ORIGIN:origin, OPERATOR:"LEDHOT", ADDRESS:"Test address", PRIVACY_URL:origin+"/privacy",
  FROM:"letters@led.example", REPLY_TO:"hello@led.example", SEGMENT:segment, TOPIC:topic, MODE:"open",
  DIGEST_KEY:"x".repeat(32), SEND_KEY:"send-test", CONTACT_KEY:"contacts-test"};

async function setup(t, options = {}) {
  const calls = [];
  const mf = new Miniflare(convertV4MiniflareOptions({
    cf:false,
    modules:true, script:file("worker.js"), compatibilityDate:"2026-12-17",
    bindings:{...bindings, ...options.vars}, d1Databases:["DB"],
    outboundService:async request => {
      const url = new URL(request.url);
      const path = url.pathname;
      const data = JSON.parse((await request.text()) || "null");
      const key = request.headers.get("authorization");
      calls.push({method:request.method, path, data});
      if (url.origin !== "https://api.resend.com" || key !== "Bearer " + (path === "/emails" ? "send-test":"contacts-test"))
        return new Response("forbidden", {status:403});
      if (options.fail === path) return new Response("unavailable", {status:429});
      if (path === "/contacts/person/segments") {
        assert.equal(url.search,"?limit=100");
        return Response.json({has_more:false, data:[{id:"other"}, ...(options.existing==="member"?[{id:segment}]:[])]});
      }
      if (request.method === "GET") return options.existing
        ? Response.json({id:"person", email, unsubscribed:options.existing === "blocked"})
        : new Response("missing", {status:404});
      return Response.json({id:"sent"});
    }
  }));
  t.after(()=>mf.dispose());
  const db = await mf.getD1Database("DB");
  for (const sql of file("schema.sql").split(";").filter(s=>s.trim())) await db.prepare(sql).run();
  const get = (path="") => mf.dispatchFetch(origin+"/field-notes/"+path);
  const post = (data, path="", source=origin) => mf.dispatchFetch(origin+"/field-notes/"+path, {
    method:"POST", headers:{Origin:source, "CF-Connecting-IP":"192.0.2.3",
      "Content-Type":"application/x-www-form-urlencoded"}, body:new URLSearchParams(data).toString()
  });
  const code = () => calls.filter(c=>c.path==="/emails").at(-1).data.text.match(/code is (\w+)/)[1];
  const confirm = (pin=code(), who=email) => post({email:who,code:pin},"confirm");
  return {db, calls, get, post, code, confirm};
}

test("production template is closed", async t=>{
  const config = JSON.parse(file("wrangler.example.jsonc"));
  assert.equal(config.vars.MODE,"off");
  const {post,get,calls} = await setup(t,{vars:config.vars});
  assert.equal((await get()).status,404);
  assert.equal((await post(subscriber)).status,404);
  assert.equal(calls.length,0);
});
test("pilot, consent, origin, body size and duplicate protection", async t=>{
  const {post,get,calls} = await setup(t,{vars:{MODE:"pilot",PILOT_EMAILS:email}});
  assert.match(await (await get()).text(),/Privacy and deletion/);
  assert.equal((await post({email})).status,400);
  assert.equal((await post({...subscriber,email:"invalid"})).status,400);
  assert.equal((await post({...subscriber,extra:"a".repeat(2049)})).status,400);
  assert.equal((await post(subscriber,"","https://elsewhere.example")).status,403);
  assert.equal((await post({...subscriber,email:"someone@example.org"})).status,403);
  const responses = await Promise.all([post(subscriber),post(subscriber)]);
  assert.deepEqual(responses.map(r=>r.status).sort(),[200,429]);
  assert.equal(calls.length,1);
  assert.deepEqual(calls[0].data.to,[email]);
});
test("no opt-in until one valid POST, even with competing requests", async t=>{
  const {post,get,calls,confirm,db,code} = await setup(t);
  assert.equal((await post(subscriber)).status,200);
  const page = await get("confirm");
  assert.equal(page.headers.get("cache-control"),"no-store");
  assert.equal((await confirm("abc")).status,400);
  assert.equal((await confirm(code(),"someone@example.org")).status,400);
  assert.equal(calls.length,1);
  const results = await Promise.all([confirm(),confirm()]);
  assert.deepEqual(results.map(r=>r.status).sort(),[200,400]);
  assert.equal(calls[1].path,"/contacts/"+encodeURIComponent(email));
  assert.deepEqual(calls[2],{method:"POST",path:"/contacts",data:{email,segments:[{id:segment}],topics:[{id:topic,subscription:"opt_in"}]}});
  assert.equal(calls.length,3);
  const row = await db.prepare("SELECT * FROM consents").first();
  assert.equal(row.notice,subscriber.consent);
  const stored = JSON.stringify([row,await db.prepare("SELECT * FROM requests").all()]);
  for(const value of [code(),email,"192.0.2.3"]) assert(!stored.includes(value));
});
test("expired or superseded codes never change a contact",async t=>{
  const {post,db,code,confirm,calls} = await setup(t);
  await post(subscriber);
  const first=code();
  await db.prepare("UPDATE requests SET created=created-305").run();
  await post(subscriber);
  assert.equal((await confirm(first)).status,400);
  await db.prepare("UPDATE requests SET created=created-1201").run();
  assert.equal((await confirm()).status,400);
  assert.equal(calls.length,2);
});
for(const existing of ["blocked","active"]) test("existing contact: "+existing,async t=>{
  const {post,confirm,calls} = await setup(t,{existing});
  await post(subscriber);
  const reply = await confirm();
  if(existing==="blocked"){
    assert.equal(reply.status,409);
    assert.equal(calls.length,2);
  } else {
    assert.equal(reply.status,200);
    assert.equal(calls[2].path,"/contacts/person/segments");
    assert.deepEqual(calls.slice(3),[
      {method:"POST",path:"/contacts/person/segments/"+segment,data:null},
      {method:"PATCH",path:"/contacts/person/topics",data:[{id:topic,subscription:"opt_in"}]}
    ]);
  }
});
for (const fail of ["/emails","/contacts"]) test("no success on provider failure: "+fail,async t=>{
  const {post,confirm,db} = await setup(t,{fail});
  const response = await post(subscriber);
  assert.equal((fail==="/emails" ? response : await confirm()).status,503);
  assert.equal(await db.prepare("SELECT * FROM consents").first(),null);
  assert.equal((await confirm()).status,400);
});

test("existing member only opts into the one requested topic",async t=>{
  const {post,confirm,calls}=await setup(t,{existing:"member"});
  await post(subscriber);
  assert.equal((await confirm()).status,200);
  assert.deepEqual(calls.slice(3),[
    {method:"PATCH",path:"/contacts/person/topics",data:[{id:topic,subscription:"opt_in"}]}
  ]);
});
test("partial membership failure never reports success",async t=>{
  const {post,confirm,db}=await setup(t,{existing:"active",fail:"/contacts/person/topics"});
  await post(subscriber);
  assert.equal((await confirm()).status,503);
  assert.equal(await db.prepare("SELECT * FROM consents").first(),null);
  assert.equal((await db.prepare("SELECT state FROM requests").first()).state,"failed");
});
test("rate limit applies across recipients",async t=>{
  const {post,calls}=await setup(t);
  for(let i=0;i<6;i++){
    const res = await post({...subscriber,email:"person"+i+"@example.org"});
    assert.equal(res.status,i<5 ? 200 : 429);
  }
  assert.equal(calls.length,5);
});
