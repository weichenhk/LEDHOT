"use strict";
const $=s=>document.querySelector(s);
const d=JSON.parse($("#payload").textContent);
const esc=t=>String(t??"").replace(/[<>"'&]/g,c=>({"<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;","&":"&amp;"}[c]));
const norm=s=>String(s||"").normalize("NFKC").replace(/[\s_-]/g,"").toLowerCase();
const link=(url,text)=>{
  const ok=/^https:\/\/[a-z0-9.-]+\/[^\s\\]*$/i.test(url)||
    /^file:\/\/\/[^\s\\]+\.pdf(?:#page=\d+)?$/i.test(url);
  return ok?`<a target="_blank" rel="noopener noreferrer" href="${esc(url)}">${esc(text)} ↗</a>`:"";
};
const key="ledhot.research.notes.1";
let journal={};
try{
  const obj=JSON.parse(localStorage.getItem(key)||"{}");
  if(obj&&typeof obj==="object"&&!Array.isArray(obj))journal=obj;
}catch{}
let tab=d.focus?"reports":"queue", current="", rows=[];
const tag=text=>`<span class="tag">${esc(text)}</span>`;
const firmName=o=>d.firms[o.company]||"待辨认";
const label={picked:"已选题",later:"待核",done:"已查",ignore:"忽略"};
const idFor=r=>(r.passages?"doc-":"item-")+r.id;
const notes=r=>journal[idFor(r)]||{};
const showKey=r=>notes(r).mark||(r.reviewed?"ready":"later");
const save=()=>{
  try{localStorage.setItem(key,JSON.stringify(journal));$("#flash").textContent="更改已保存在当前浏览器。";}
  catch{$("#flash").textContent="浏览器不允许保存，请在关闭前导出选题。";}
};
const picked=()=>Object.entries(journal).filter(([,x])=>x?.mark==="picked"&&x.record);
function options(){
  const values=tab==="reports"?[["","全部报告"],["new","待核原件"],["miss","金额未匹配"],["ai","已跑模型"]]:
    tab==="picked"?[["","全部选题"]]:[["","所有状态"],["new","新增与变动"],["curated","站内解读"],["lead","自动线索"],["ai","已跑模型"],...Object.entries(label)];
  $("#status").innerHTML=values.map(([id,value])=>`<option value="${id}">${value}</option>`).join("");
}
function filtered(){
  const co=$("#firm").value, filter=$("#status").value, word=norm($("#filter").value);
  const all=tab==="reports"?d.reports:tab==="picked"?picked().map(([,q])=>q.record):(d.briefings||d.queue);
  return all.filter(r=>{
    if(co&&!(co==="rivals"?d.rivals.includes(r.company):co===r.company))return false;
    if(filter==="new"&&!(r.pending||["本次新增","资料变化"].includes(r.diff)))return false;
    if(filter==="curated"&&!r.reviewed||filter==="lead"&&r.reviewed)return false;
    if(filter==="miss"&&!r.checks?.some(c=>!c.exact.length))return false;
    if(filter==="ai"&&!r.suggestion&&!r.passages?.some(p=>p.suggestion))return false;
    if(Object.hasOwn(label,filter)&&showKey(r)!==filter)return false;
    return !word||norm([firmName(r),r.title,r.text,r.reading,notes(r).text,r.impact,...r.lines||[],...r.passages?.map(p=>p.text)||[]].join(" ")).includes(word);
  });
}
function candidate(s) {
  if(!s)return "";
  if(s.status!=="候选")return `<div class="warning">本机模型已退回人工 · ${esc(s.question)}</div>`;
  if(s.kind==="无法判断")return `<div class="warning">本机模型没有确定变化性质。请核对时间与原文。<p>取回的片段　${esc(s.evidence)}</p></div>`;
  return `<div class="candidate"><b>本机模型候选 · ${esc(s.kind)}${s.product?" · "+esc(s.product):""}</b>
  <p>原文片段　${esc(s.evidence)}</p><p>待核　${esc(s.question)}</p></div>`;
}
function list(){
  rows=filtered();
  if(!rows.some(r=>idFor(r)===current))current=rows[0]?idFor(rows[0]):"";
  $("#count").textContent=rows.length+" 条 · 已选题 "+picked().length;
  $("#list").innerHTML=rows.map(r=>`<button class="row" data-row="${esc(idFor(r))}" aria-pressed="${current===idFor(r)}">
    <small>${esc(firmName(r))} · ${esc(r.published||r.day||"时间待核")} · ${esc(label[showKey(r)]||"站内解读")}</small>
    <b>${esc(r.title)}</b><small>${esc(r.passages?(r.verified?"已核 PDF":"待核原件"):r.diff+" · "+r.kind)}
    ${r.suggestion?" · 本机初筛":""}${r.checks?.some(c=>!c.exact.length)||r.error?" · 有待核项":""}</small></button>`).join("")||
    '<p class="empty">当前条件下没有记录。</p>';
}
function showCase(r){
  return `<div class="flex">${tag(firmName(r))}${tag(r.kind)} <small>${esc(r.clock)} ${esc(r.day)}</small></div>
   <h2>${esc(r.title)}</h2><p class="tip">${esc(r.lines.join(" · ")||"公司层面")}</p>
   <div class="source">${link(r.read,"站内解读")} ${link(r.editor,"带到写作台")} ${link(d.site+"?view=atlas&mode=overview&company="+r.company,"公司全景")}</div>
   <section><h3>此前</h3><p>${esc(r.previous[0])}</p></section>
   <section><h3>变化</h3><p>${esc(r.text)}</p>
    ${r.facets.map(x=>`<details class="sheet"><summary>${esc(x.name)} · ${esc(x.level)}</summary><p>${esc(x.fact)}</p><small>${esc(x.verify)}</small></details>`).join("")}
   </section>
   <section><h3>编辑判断</h3><p>${esc(r.impact)}</p><p class="tip">${esc(r.question)}</p></section>
   <div class="source">${r.sources.map(s=>link(s.url,s.label)).join("")}</div>`;
}
function showLead(r){
  const warning=r.private?"手工摘录仅在本机处理，未核实发布方、日期与终端配置。":r.excerpt?"所示为一段可核对的正文，仍需回到原文检查上下文。":r.kind==="本机补查"?"本机从官网单独读到，尚未匹配到站内记录。需核对原文与发布时间。":r.kind==="目录变化"?"目录中首次观察到不代表首次发布。":"仅凭标题无法确认新品、供货或修复。";
  return `<div class="flex">${tag(firmName(r))}${tag(r.kind)}<small>${esc(r.clock)} ${esc(r.day)}</small></div>
  <h2>${esc(r.title)}</h2>
  <div class="source">${link(r.url,"查原文")}${link(r.read,r.filing?"公告出处":"站内详情")}${link(d.site+"?view=atlas&mode=overview&company="+r.company,"公司全景")}</div>
  <p>可能环节　<b>${esc(r.lines.join(" · ")||"暂未定位")}</b></p>
  <p>规则提示　${esc(r.signal||"无法判断")}</p>
  ${r.excerpt?tag(r.excerpt):""}
  ${r.excerptNote?`<small>${esc(r.excerptNote)}</small>`:""}
  ${r.text!==r.title?`<blockquote>${esc(r.text)}</blockquote>`:""}
  <div class="tip">${r.filing?"这是一条原表定位线索，请按报告日期、单位和行列核对。":warning}</div>
  ${candidate(r.suggestion)}
  ${r.previous.length?`<section><h3>同一环节的已知记录</h3>${r.previous.map(t=>`<p>${esc(t)}</p>`).join("")}
  <small>按所述事件年月排列。回顾性来源可能在事件之后才公布。</small></section>`:""}
  <section><h3>核实问题</h3><p>${esc(r.question)}</p></section>`;
}
function showReport(r) {
  const misses=r.checks.filter(c=>!c.exact.length);
  return `<div class="flex">${tag(firmName(r))}${tag(r.verified?"原件一致":"待核原件")}<small>${r.pages?r.pages+" 页":""}</small></div>
  <h2>${esc(r.title)}</h2>
  <small>${r.period?"报告期截止 "+esc(r.period):"报告期未确认"} ${r.published?" · "+esc(r.published)+" 披露":""}</small>
  <div class="source">${link(r.local,"本机 PDF")}${link(r.url,"公开 PDF")}
    ${r.verified?link(d.site+"?view=atlas&mode=reports&company="+r.company+"&report="+r.id,"公开分项表"):""}</div>
  ${r.error?`<p class="warning">${esc(r.error)}</p>`:""}
  ${r.reading?`<p>${esc(r.reading)}</p><p class="tip">${esc(r.caveat)}</p>`:""}
  ${misses.length?`<p class="warning">${misses.map(x=>esc(x.name)).join("、")}未在指定页找到完整金额。请查原始表格，留意跨行小数与错列。不会自动更改公开数据。</p>`:""}
  ${r.checks.length?`<details class="sheet" ${misses.length?"open":""}><summary>原表金额定位　${r.checks.length-misses.length} / ${r.checks.length}</summary>
    <small>总收入和单季金额以元计，分项按${esc(r.unit)}计。文本命中不代表行列已经核准。</small>
    ${r.checks.map(x=>`<div class="check"><span class="${x.exact.length?"ok":"issue"}">${esc(x.name)} · ${x.exact.length?"找到":"待核"}</span><b>${esc(x.amount)}</b>
      <span>${x.pages.map(p=>link((r.local||r.url)+"#page="+p,"第 "+p+" 页")).join(" ")}</span></div>`).join("")}</details>`:""}
  ${r.sha256?`<details class="sheet"><summary>文件校验</summary><small>SHA-256　${esc(r.sha256)}</small></details>`:""}
  ${r.passages.length?`<section><h3>候选段落</h3><p class="tip">关键词初筛，PDF 转文字可能造成错行。点击页码回看。以下只供本机核对。</p>
  ${r.passages.map((p,i)=>`<details class="sheet" ${i===0||p.suggestion?"open":""}>
    <summary>第 ${p.page} 页 · ${esc(p.label)}${p.manual?" · 请看原表":p.suggestion?" · 已初筛":""}</summary>
    ${link((r.local||r.url)+"#page="+p.page,"定位原页")}<blockquote>${esc(p.text)}</blockquote>${candidate(p.suggestion)}
  </details>`).join("")}</section>`:""}`;
}
function detail(){
  const r=rows.find(i=>idFor(i)===current);
  if(!r){$("#detail").innerHTML='<p class="empty">没有选中的材料。切换公司或处理状态，可查看其他线索。</p>';return;}
  $("#detail").innerHTML=(r.passages?showReport(r):r.reviewed?showCase(r):showLead(r))+`<section>
    <h3>我的核实记录</h3><textarea id="memo" maxlength="4000" aria-label="核实记录" placeholder="事实、反例、还需询问谁，或者文章角度…">${esc(notes(r).text||"")}</textarea>
    <div class="flex">${Object.entries(label).map(([k,name])=>`<button class="mini" data-mark="${k}" aria-pressed="${showKey(r)===k}">${name}</button>`).join("")}</div>
    <p class="bottom">标记“已选题”后可导出。记录只在本机，不改变公开网站。</p>
  </section>`;
}
function display(){
  for(const a of document.querySelectorAll("[data-tab]"))a.setAttribute("aria-pressed",String(a.dataset.tab===tab));
  $("#toolbar").hidden=tab==="help";$("#help").hidden=tab!=="help";$("#panels").hidden=tab==="help";
  if(tab!=="help"){list();detail();}
}
function mark(next) {
  const r=rows.find(a=>idFor(a)===current);
  if(!r)return;
  const record={...r};
  if(r.passages)record.passages=r.passages.slice(0,2);
  journal[current]={mark:next||showKey(r),text:$("#memo").value,record};
  save();
  if(next)display();
}
function exportNotes(){
  const entries=picked(), text=["# LEDHOT · 我的待核选题","",d.stamp,""];
  if(!entries.length){$("#flash").textContent="先把一条记录标为“已选题”。";return;}
  for(const [,n] of entries) {
    const r=n.record;
    text.push("## "+firmName(r)+" · "+r.title,"",r.published||r.day||"日期待核",r.reading||r.text||"");
    if(r.previous?.length)text.push("",...r.previous);
    if(r.impact)text.push("","编辑判断　"+r.impact);
    if(r.sources)for(const s of r.sources)text.push("- "+s.label+"　"+s.url);
    text.push("",r.question||r.caveat||"","",n.text||"待补充核实记录","",
      ...[r.url,r.read].filter(s=>/^https:\/\//.test(s||"")),"");
  }
  const a=document.createElement("a");
  a.href=URL.createObjectURL(new Blob(["\ufeff"+text.join("\n")],{type:"text/markdown;charset=utf-8"}));
  a.download="LEDHOT-本机选题-"+d.stamp.slice(0,10)+".md";a.click();
  setTimeout(()=>URL.revokeObjectURL(a.href),2000);
}
document.addEventListener("click",e=>{
  const a=e.target.closest("button");if(!a)return;
  if(a.dataset.tab){tab=a.dataset.tab;current="";options();$("#filter").value="";display();}
  else if(a.dataset.row){current=a.dataset.row;display();if(innerWidth<821)$("#detail").scrollIntoView({block:"start"});}
  else if(a.dataset.mark)mark(a.dataset.mark);
  else if(a.id==="export")exportNotes();
});
$("#detail").addEventListener("input",e=>{if(e.target.id==="memo")mark();});
$("#firm").addEventListener("change",display);
$("#filter").addEventListener("input",display);
$("#status").addEventListener("change",display);
options();display();
