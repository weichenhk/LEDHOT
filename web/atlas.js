"use strict";

// The same IDs drive deep links, the timeline, the optional local workbench and RSS.
const atlasModes = {compare:"同行对照",overview:"业务全景",timeline:"变化时间线",history:"业务沿革",links:"品牌关系",reports:"读财报"};
const atlasKinds = {product:"新品与改动",direction:"经营与财报",context:"展会与项目",lead:"待核线索"};
function atlasRoute(q,filter) {
  const token = name=>/^[a-z0-9-]{1,90}$/i.test(q.get(name)||"")?q.get(name):"";
  return {
    anchor:filter("anchor",Object.keys(data.atlas.companies)),
    vs:[...new Set((q.get("vs")||"").slice(0,160).split(",").filter(k=>Object.hasOwn(data.atlas.companies,k)))].join(","),
    mode:filter("mode",Object.keys(atlasModes)), line:filter("line",Object.keys(data.atlas.lanes)),
    kind:filter("kind",[...Object.keys(atlasKinds),...Object.values(data.atlas.kinds).flat()]),
    group:filter("group",["chain","all"]), span:filter("span",["30","90","180","365"]),
    entity:filter("entity",atlas().relationships.map(r=>r.id)),
    year:filter("year",yearsInAtlas()),pick:token("pick"),report:token("report")
  };
}
const atlas = ()=>data.atlas;
const atlasCo = k=>Object.hasOwn(atlas().companies,k)?atlas().companies[k]:null;
const branchOf = (co,line)=>atlasCo(co)?.branches.find(b=>b.id===line);
const atlasName = co=>atlasCo(co)?.name||"";
const reportOf = key=>atlas().reports.find(r=>r.id===key);
const atlasMode = ()=>state.mode||(atlasCo(state.company)?"overview":"compare");
const atlasLink = (mode,label,params={},cls="")=>actionLink({view:"atlas",mode,...params},label,cls);
function atlasFirm() {
  if(state.pick&&state.mode==="timeline"){
    const selected=atlasEvents().find(c=>c.id===state.pick);
    if(selected)return selected.company;
  }
  return atlasCo(state.company)?state.company:"";
}
const atlasTitle = ()=>[state.q?"查找「"+state.q+"」":atlasName(atlasFirm()),atlasModes[atlasMode()],"公司图谱"].filter(Boolean).join(" · ");
const primaryName = id=>atlas().lanes[id][0];
const coEntry = (co,line,label,cls="")=>atlasLink("overview",label,{company:co,line},cls);
const changeLink = (c,label,cls="")=>atlasLink("timeline",label,{company:c.company,pick:c.id},cls);
const filingLink = (r,label,cls="")=>atlasLink("reports",label,{company:r.company,report:r.id},cls);
const outLink = (url,text,cls="")=>`<a href="${safeLink(url)}" ${external} class="${cls}">${esc(text)} ${icon("external",12)}</a>`;
function proof(e) {
  if (!e.report) return e;
  const r=reportOf(e.report);
  return {url:r.url+"#page="+e.page,label:`${r.period} · 第 ${e.page} 页`};
}
function sourcesFor(items) {
  return `<div class="at-proof">${items.map(proof).map(s=>outLink(s.url,s.label)).join("")}</div>`;
}
function citedReport(c) {
  return c.clock==="报告披露日" ? reportOf(c.evidence[0].report):null;
}
function productPosition(c) {
  return [atlasName(c.company),...c.lines.map(id=>branchOf(c.company,id)?.title)].filter(Boolean).join(" / ");
}
function atlasClip(e) {
  const changes=atlas().changes.filter(c=>c.story===e.id);
  return changes.flatMap(c=>[`- 业务位置　${productPosition(c)} · ${c.kind}`,`- 原有产品或业务　${c.prior}`,
    `- 公开变化　${c.delta}`,`- 编辑判断　${c.impact}`,`- 还要核对　${c.check}`,
    ...(c.facets||[]).map(x=>`- ${x.name}（${x.level}）　${x.fact} 待核　${x.verify}`),
    ...c.evidence.map(proof).map(x=>`- ${x.label}　${x.url}`),""]);
}
function atlasContext(e) {
  const changes=atlas().changes.filter(c=>c.story===e.id);
  const filing=atlas().reports.find(r=>r.story===e.id);
  const cos=(e.control?.companies||[]).filter(atlasCo);
  if(!changes.length&&!filing&&!cos.length) return "";
  return `<section class="at-context"><h3>放回公司业务看</h3>
    ${changes.map(c=>`<b>${esc(productPosition(c))} · ${esc(c.kind)}</b>
    <p>${esc(c.prior)} ${esc(c.impact)}</p>${changeLink(c,"看前后变化与证据 "+icon("arrow",14))}`).join("")}
    ${filing?filingLink(filing,esc(filing.period)+" · 收入与原表 "+icon("arrow",14)):""}
    <div class="at-links">${cos.map(co=>coEntry(co,changes.find(c=>c.company===co)?.lines[0],esc(atlasName(co))+"业务全景")).join("")}</div>
    </section>`;
}
function atlasEntry() {
  return `<div class="at-door">${atlasLink("compare",icon("grid",17)+" 公司图谱",{},"at-map-link")}
    ${actionLink({view:"catalog"},"产品与版本","at-utility")}
    ${actionLink({view:"topics",desk:"fiber"},"10G 试算","at-utility")}
    <span>从小鸟科技看同行</span>${atlasLink("timeline","四家最新变化 "+icon("right",14))}
    ${atlasLink("reports","查分产品收入 "+icon("right",14))}</div>`;
}
function peerSet() {
  const a=atlas(),pool=Object.keys(a.companies);
  const chosen=state.vs?state.vs.split(","):[];
  const base=state.anchor||pool.find(id=>id===a.reference&&!chosen.includes(id))||pool.find(id=>!chosen.includes(id))||a.reference;
  const custom=!!(state.anchor||state.vs);
  const secondary=[...a.rivals,a.reference,...pool].filter(id=>id!==base);
  let peers=chosen.filter(id=>id!==base);
  if(!custom&&state.group==="chain")peers=pool.filter(k=>![base,...a.rivals].includes(k));
  if(!peers.length)peers=[...new Set(secondary)].slice(0,4);
  return {base,peers,custom};
}
function peerParams() {
  const {base,peers,custom}=peerSet();
  if(!custom&&state.group!=="chain")return {};
  return {anchor:base,vs:peers.join(",")};
}
function viewerCompanies() {
  return follows.filter(f=>f.type==="company"&&atlasCo(f.id)).map(f=>f.id);
}
function timeScope() {
  const co=atlasFirm();
  return co?[co]:state.group==="all"?Object.keys(atlas().companies):state.vs?state.vs.split(","):atlas().rivals;
}
function groupLabel(cos) {
  if(!state.vs)return state.group==="all"?"八家公司":"诺瓦、灰度、卡莱特、凯视达";
  return cos.length>4?"自选 "+cos.length+" 家":cos.map(atlasName).join("、");
}
function watchGroup() {
  const mode=atlasMode();
  if(mode==="compare")return peerSet().peers;
  if(atlasFirm())return [atlasFirm()];
  if(mode==="links")return Object.keys(atlas().companies);
  return timeScope();
}
function watchRivals() {
  const add=watchGroup().filter(id=>!follows.some(f=>f.type==="company"&&f.id===id));
  follows.push(...add.map(id=>({type:"company",id})));
  const ok=memory.write("follow",follows);
  render();
  toast(ok?`已把 ${add.length} 家公司加入“我的关注”`:"本机存储不可用，仅在本次访问中关注");
}
function defaultGroup(cos) {
  return cos.length===atlas().rivals.length&&cos.every(id=>atlas().rivals.includes(id));
}
function watchTools() {
  const cos=watchGroup();
  if(cos.length===1)return `<div class="at-actions">${followButton("company",cos[0])}
    <button class="soft" data-rss-file="feeds/${cos[0]}.xml">${icon("rss",15)} 复制公司 RSS</button></div>`;
  const on=cos.every(id=>follows.some(f=>f.type==="company"&&f.id===id));
  const regular=defaultGroup(cos), scope=regular?"四家":` ${cos.length} 家`;
  return `<div class="at-actions">
    ${on?actionLink({view:"saved",tab:"follow"},icon("check",15)+" 已关注"+scope,"soft"):
       `<button class="primary" data-watch-rivals>＋ 关注${scope}</button>`}
    ${regular?`<button class="soft" data-rss-file="feeds/rivals.xml">${icon("rss",15)} 复制四家 RSS</button>`:
       `<button class="soft" data-group-opml>${icon("rss",15)} 导出本组 OPML</button>`}
  </div>`;
}
function peerEditor(){
  const {base,peers,custom}=peerSet(), ids=Object.keys(atlas().companies);
  return `<details class="at-editor"><summary>${icon("filter",14)} 自选参照公司与同行</summary>
    <label class="at-owner">参照公司 <select id="at-anchor" aria-label="参照公司">
       ${ids.map(co=>`<option value="${co}" ${co===base?"selected":""}>${esc(atlasName(co))}</option>`).join("")}
    </select></label>
    <fieldset><legend>对照哪些同行</legend>${ids.map(co=>`<label><input type="checkbox" data-rival value="${co}" ${peers.includes(co)?"checked":""}
    ${co===base?"disabled":""}>${esc(atlasName(co))}</label>`).join("")}</fieldset>
    <div class="at-actions"><button class="primary" data-compare-set>应用对照</button>
    ${viewerCompanies().length?'<button class="soft" data-use-watch>选取已关注公司</button>':""}
    ${custom?atlasLink("compare","恢复默认",{},"at-more"):""}</div>
    <p class="at-tip">应用后，分享或收藏本页地址就能保留这组对照。顶部关注按钮只添加选中的同行。</p>
  </details>`;
}
function updateAnchor(){
  const base=$("#at-anchor").value;
  for(const box of all("[data-rival]")){
    if(box.disabled&&box.value!==base)box.checked=true;
    box.disabled=box.value===base;
    if(box.disabled)box.checked=false;
  }
}
function choosePeers(watch=false) {
  const anchor=$("#at-anchor").value;
  if(watch){
    const ids=viewerCompanies();
    for(const box of all("[data-rival]"))box.checked=!box.disabled&&ids.includes(box.value);
    return;
  }
  const peers=all("[data-rival]:checked").map(e=>e.value).filter(k=>k!==anchor);
  if(!peers.length){toast("请至少选择一家同行");return;}
  navigate({view:"atlas",mode:"compare",anchor,vs:peers.join(",")},{fresh:true,scroll:true});
}
function atlasPage() {
  const mode=atlasMode(), co=atlasFirm(), model=atlas();
  const activeCo=co||model.rivals[0];
  const names=watchGroup().map(id=>atlasName(id)).join("、");
  const copy=mode==="compare"?"看同行在哪些环节重叠，再点开产品线查型号和依据。":
    mode==="timeline"?"日期按来源标注。点开每条变化，可查看原有产品、影响和待核问题。":
    mode==="history"?"按证据回看业务如何延伸。看见一条记录，不表示那年首次进入。":
    mode==="links"?"追到子公司和品牌，分清产品归属、项目合作与关联交易。":
    mode==="reports"?"按原报告查看业务收入与增速。点击页码可回到 PDF 原表。":
    "从公司做什么、卖给谁，一直看到具体型号和最近的改动。";
  const selected=["timeline","history","links"].includes(mode)?co:activeCo;
  const links=Object.entries(atlasModes).map(([k,label])=>{
    const context=mode==="compare"?peerParams():co?{company:co}:state.vs?
      {anchor:state.anchor,vs:state.vs}:state.group==="all"?{group:"all"}:{};
    const target=k==="compare"?(state.vs?{anchor:state.anchor,vs:state.vs}:{}):
      ["timeline","history"].includes(k)?context:k==="links"?{company:co}:{company:activeCo};
    return atlasLink(k,label,target,!state.q&&mode===k?"selected":"");
  });
  const timelineList=mode==="timeline"&&!state.q&&!state.pick;
  const subscriptions=`<div class="at-head-tools">${watchTools()}<small>${esc(names)} · 关注保存在本机</small></div>`;
  return `<div class="atlas${timelineList?" at-timeline":""}">
    <header class="at-head"><div><h2>公司图谱</h2><p>${copy}</p></div>
    ${timelineList?`<details class="at-subscriptions"><summary>关注与订阅</summary>${subscriptions}</details>`:subscriptions}</header>
    <div class="at-tabs">${links.join("")}</div>
    ${!state.q&&mode!=="compare"?firmTabs(mode,selected):""}
    ${state.q?"":healthBox(mode==="compare"?[peerSet().base,...peerSet().peers]:
      selected?[selected]:mode==="links"?Object.keys(model.companies):timeScope())}
    ${state.q?atlasLookup(state.q):mode==="compare"?comparison():mode==="history"?historyPage():mode==="links"?relations():mode==="timeline"?timeline():mode==="reports"?financials(activeCo):overview(activeCo)}
    <footer class="at-foot">业务归类与变化解读核至 ${esc(model.asOf)}。自动线索采集于 ${stamp(data.updated)}。以厂商原文、正式报告及实际交付为准。
    ${outLink(data.site+"api/atlas.json","图谱数据")} ${outLink(data.repo+"/blob/main/docs/company-atlas.md","判断方法")}</footer>
  </div>`;
}
function firmTabs(mode,selected) {
  const allCo=Object.keys(atlas().companies);
  const timed=["timeline","history"].includes(mode);
  const mine=viewerCompanies();
  const activeMine=state.vs&&state.vs===mine.join(",");
  return `<div class="at-firms">${["timeline","history"].includes(mode)?atlasLink(mode,"四家合看",{},!selected&&!state.group&&!state.vs?"active":""):""}
    ${timed&&state.vs&&!activeMine?atlasLink(mode,"自选 "+state.vs.split(",").length+" 家",{vs:state.vs,anchor:state.anchor},"active"):""}
    ${timed&&mine.length?atlasLink(mode,"已关注",{vs:mine.join(",")},activeMine?"active":""):""}
    ${mode==="links"?atlasLink(mode,"全部关系",{},!selected?"active":""):""}
    ${allCo.map(co=>atlasLink(mode,esc(atlasName(co)),{company:co},selected===co?"active":"")).join("")}
    ${["timeline","history"].includes(mode)?atlasLink(mode,"全部八家",{group:"all"},state.group==="all"&&!selected?"active":""):""}</div>`;
}
function branchModels(b) {
  return b.groups.flatMap(g=>g.models);
}
function newest(co,line="") {
  const merged=[...atlas().changes,...atlas().leads].filter(c=>c.company===co && c.day&&(!line||c.lines.includes(line)));
  return merged.sort((a,b)=>b.day.localeCompare(a.day))[0];
}
function comparison() {
  const model=atlas(), {base:focus,peers,custom}=peerSet();
  const chain=!custom&&state.group==="chain", cols=[focus,...peers];
  const opts=`<div class="at-switch">${atlasLink("compare","四家同行",{},!chain&&!custom?"active":"")}
    ${atlasLink("compare","淳中与屏企",{group:"chain"},chain?"active":"")}</div>`;
  const rows=Object.entries(model.lanes).filter(([id])=>cols.some(co=>branchOf(co,id)));
  function cell(co,line) {
    const b=branchOf(co,line);
    if(!b) return '<span class="at-unknown">未核实</span>';
    const examples=branchModels(b).slice(0,2).join(" · ");
    return coEntry(co,line,`<b>${esc(b.title)}${b.integrated?'<em>集成</em>':""}</b><span>${esc(examples)}</span>`,"at-cell");
  }
  const recent=cols.slice(1).map(co=>{
    const c=newest(co);
    if(!c) return "";
    const short=c.title.startsWith(atlasName(co))?c.title.slice(atlasName(co).length).trim():c.title.replace(/^诺瓦 /,"");
    return `<div class="at-recent">${coEntry(co,"",esc(atlasName(co))+" "+icon("right",14))}
    <small>${esc(c.day.slice(5).replace("-","/"))} · ${esc(c.kind)}</small>
    ${changeLink(c,esc(short||c.title),"at-story")}</div>`;
  });
  return `<section class="panel at-comparison"><div class="at-row">
      <h3>以${esc(atlasName(focus))}为参照</h3>${opts}</div>
    ${peerEditor()}
    ${custom?`<p class="at-tip"><b>从${esc(atlasName(focus))}看同行</b>　${esc(data.control.perspectives[focus].product)}</p>`:comparisonGuide(chain)}
    <div class="at-recent-grid ${custom?"at-flex-grid":chain?"at-three":""}">${recent.join("")}</div>
    <div class="at-row"><h3>各家产品按业务环节对照</h3>${atlasLink("timeline",custom||chain?"看本组时间线 "+icon("arrow",15):"看四家时间线 "+icon("arrow",15),peerParams(),"at-more")}</div>
    <p class="at-tip">按功能对照，同行产品未必能互换。“集成”表示能力包含在其他产品里。“未核实”不代表没有该业务。</p>
    <div class="at-table ${cols.length>5?"at-wide":""}"><table class="at-grid"><thead><tr><th>业务环节</th>${cols.map(co=>`<th scope="col">${coEntry(co,"",esc(atlasName(co))+" "+icon("right",13))}</th>`).join("")}</tr></thead>
    <tbody>${rows.map(([line,[name,desc]])=>`<tr><th scope="row">${atlasLink("timeline",esc(name),{line,...peerParams()})}<small>${esc(desc.split("。")[0])}</small></th>${
      cols.map(co=>`<td><span class="at-mobile-name">${coEntry(co,"",esc(atlasName(co)))}</span>${cell(co,line)}</td>`).join("")}</tr>`).join("")}</tbody>
    </table></div></section>`;
}

function facts(co) {
  return atlas().reports.filter(r=>r.company===co).sort((a,b)=>b.periodEnd.localeCompare(a.periodEnd));
}
function companyBar(co) {
  const firm=atlasCo(co), reports=facts(co), latest=reports[0];
  return `<section class="panel at-profile"><div class="at-summary">
    <div class="at-row"><h3>${esc(firm.name)}</h3>
    <div class="at-links">${atlasLink("timeline","看变化",{company:co})}
    ${atlasLink("compare","以它为参照",{anchor:co})}${atlasLink("history","业务沿革",{company:co})}
    ${atlasLink("reports","财报与口径",{company:co})}
    ${actionLink({view:"catalog",company:co},"型号与版本")}
    ${actionLink({view:"sources",tab:"directory",company:co},"公众号与官网")}</div></div>
    <small>${esc(firm.legal)}${firm.code?` · ${esc(firm.market)} ${esc(firm.code)}`:""}</small>
    <p class="at-intro">${esc(firm.intro)}</p>
    <dl class="at-facts"><dt>服务对象</dt><dd>${esc(firm.customers)}</dd>
    <dt>如何交付</dt><dd>${esc(firm.delivery)}</dd></dl>
    <details><summary>业务依据</summary>${sourcesFor(firm.sources)}</details></div>
    <div class="at-disclosure">${latest?filingLink(latest,`<small>${esc(latest.period)} · ${latest.quarter?"前三季度累计":"营业收入"}</small>
      <div class="at-value">${money(latest.total)} ${yoy(latest.yoy)}</div>`):"<small>财报覆盖</small><h4>暂无已核原表</h4>"}
      <p>${latest?esc(latest.reading):esc(firm.disclosure)}</p>
      ${latest?`<details><summary>公司业务口径（跨期）</summary><p>${esc(firm.disclosure)}</p></details>`:""}</div>
  </section>`;
}
function panelFor(co,b) {
  const list=atlas().changes.filter(c=>c.company===co&&c.lines.includes(b.id))
    .sort((a,b)=>(b.day||"").localeCompare(a.day||""));
  const start=facts(co).find(r=>r.segments.some(s=>b.segments.includes(s.name)));
  const show=state.line===b.id;
  const cls=show?"at-branch at-detail panel":"at-branch panel";
  const caption=`<h3>${esc(b.title)} ${b.integrated?"<em>集成能力</em>":""}</h3>`;
  return `<section class="${cls}">
    <div class="at-row"><span class="at-label">${esc(primaryName(b.id))}</span>${show?
      coEntry(co,"","回到全部业务","at-more"):coEntry(co,b.id,"看这条线 "+icon("right",13),"at-more")}</div>
    ${show?caption:coEntry(co,b.id,caption)}
    <p>${esc(b.role)}</p>
    <div class="at-groups">${b.groups.map(g=>`<div><b>${esc(g.family)}</b><div>
      ${g.models.map(m=>`<span>${esc(m)}</span>`).join("")}</div></div>`).join("")}</div>
    ${list.length?`<div class="at-minis">${list.slice(0,show?5:2).map(c=>
      changeLink(c,`<small>${c.day?esc(c.day.slice(5).replace("-","/")):"无日期"} · ${esc(c.kind)}</small>${esc(c.title)}`)).join("")}</div>`:""}
    <p class="at-question"><b>值得核对</b> ${esc(b.check)}</p>
    <div class="at-bottom">${start?`<p>相关财报行　${filingLink(start,esc(start.period+" · "+b.segments.join("、")))}<br><small>披露范围可能更宽，不能当作这里单个产品的收入。</small></p>`:""}
      ${sourcesFor(b.evidence)}
      <div class="at-links">${atlasLink("timeline","这条线的变化 "+icon("arrow",14),{company:co,line:b.id})}
      ${atlasLink("timeline","对照八家同类动向",{group:"all",line:b.id})}
      ${atlasCo(co).history.some(h=>h.lines.includes(b.id))?atlasLink("history","追溯这条线",{company:co,line:b.id}):""}</div></div>
    </section>`;
}
function overview(co) {
  const firm=atlasCo(co), line=branchOf(co,state.line);
  const list=line?[line]:firm.branches;
  const nav=`<div class="at-lines">${coEntry(co,"","全部业务",!line?"active":"")}
   ${firm.branches.map(b=>coEntry(co,b.id,esc(primaryName(b.id)),b===line?"active":"")).join("")}</div>`;
  const side=line?`<aside class="panel at-side"><h3>同行在这一环节做什么</h3><p>${esc(atlas().lanes[line.id][1])}</p>
    ${Object.keys(atlas().companies).filter(k=>k!==co&&branchOf(k,line.id)).map(k=>{
      const b=branchOf(k,line.id);
      return coEntry(k,line.id,`<b>${esc(atlasName(k))} ${icon("right",13)}</b>${esc(b.title)}
        <small>${esc(branchModels(b).slice(0,3).join("、"))}</small>`);
    }).join("")}
    ${atlasLink("timeline","合看变化时间线 "+icon("arrow",14),{line:line.id,group:"all"},"at-more")}</aside>`:"";
  return `${line?`<div class="at-slim at-row"><h3>${coEntry(co,"",esc(firm.name))} ${icon("right",15)} ${esc(line.title)}</h3>
    <div class="at-links">${atlasLink("timeline","这条线的变化",{company:co,line:line.id})}
    ${atlasLink("reports","查财报",{company:co})}${actionLink({view:"catalog",company:co},"型号与版本")}</div></div>`:companyBar(co)}
    ${line?"":companyConnections(co)+historyStrip(co)}${nav}<div class="at-branches ${line?"at-focus":""}">${list.map(b=>panelFor(co,b)).join("")}${side}</div>
    ${!line?`<p class="at-tip">以上是已核实的代表产品与能力，未列全 SKU。${actionLink(toPro({company:co}),"查看这家公司的新闻")} · ${actionLink({view:"catalog",company:co},"打开最新目录记录")}</p>`:""}`;
}
function atlasEvents() {
  const covered = new Set(atlas().changes.map(c=>citedReport(c)?.id).filter(Boolean));
  const disclosures = atlas().reports.filter(r=>!covered.has(r.id)).map(r=>({
    id:"report-"+r.id, company:r.company, lines:[], day:r.published, kind:"定期报告", clock:"报告披露日",
    title:atlasName(r.company)+" "+r.period+" · "+(r.quarter?"前三季度累计":"营业收入")+" "+money(r.total),
    delta:r.reading, impact:r.caveat, evidence:[{report:r.id,page:r.totalPage}],story:r.story
  }));
  return [...atlas().changes,...atlas().leads,...disclosures].sort((a,b)=>(b.day||"").localeCompare(a.day||""));
}
function atOption(key,label,values,chosen) {
  return `<label><span>${label}</span><select aria-label="${label}" data-atlas-filter="${key}">
    ${values.map(([k,v])=>`<option value="${esc(k)}" ${chosen===k?"selected":""}>${esc(v)}</option>`).join("")}
    </select>${icon("down",13)}</label>`;
}
function atlasFilter(el) {
  const key=el.dataset.atlasFilter;
  if(!["line","kind","span","year"].includes(key))return;
  navigate({[key]:el.value,pick:""});
  $(`[data-atlas-filter="${key}"]`)?.focus({preventScroll:true});
}
function timelineFilter() {
  const line=Object.entries(atlas().lanes).map(([k,v])=>[k,v[0]]);
  const kinds=Object.values(atlas().kinds).flat().map(k=>[k,k]);
  return `<div class="at-filters">${atOption("line","业务环节",[["","全部环节"],...line],state.line)}
    ${atOption("kind","变化类型",[["","全部变化"],...Object.entries(atlasKinds),...kinds],state.kind)}
    ${atOption("span","时间范围",[["","全部日期"],...["30","90","180","365"].map(k=>[k,"近 "+k+" 天"])],state.span)}
    ${state.kind||state.line||state.span?atlasLink("timeline","清除筛选",{company:atlasFirm(),group:state.group,vs:state.vs,anchor:state.anchor},"at-more"):""}
  </div>`;
}
function isLead(c) {
  return atlas().kinds.lead.includes(c.kind);
}
function writeFrom(id) {
  return `<a href="${studioPath}?material=${encodeURIComponent(id)}" ${external}>带到写作台 ${icon("external",13)}</a>`;
}
function splitProducts(c) {
  if(!c.facets?.length)return "";
  return `<div class="at-parts"><h4>同场发布，逐项看变化</h4>
    ${c.facets.map(x=>`<div>${coEntry(c.company,x.line,esc(x.name)+" "+icon("right",13))}
    <span>${esc(x.level)}</span><p>${esc(x.fact)}</p><small>待核　${esc(x.verify)}</small></div>`).join("")}
  </div>`;
}
function uniqueLeads(rows) {
  // Match the scope first. Two brand mentions in the same story are one source.
  const seen=new Map(), out=[];
  for(const c of rows){
    if(!isLead(c)||!c.story){out.push(c);continue;}
    if(!seen.has(c.story)){
      const once={...c,also:[]};
      seen.set(c.story,once);out.push(once);
    } else seen.get(c.story).also.push(c);
  }
  return out;
}
function versionClues(lead){
  return (lead?.priorVersions||[]).map(x=>`<span class="at-version-twin">
    同版号早有记录 · ${esc(x.day)}　<a data-story="${esc(x.story)}" href="${esc(storyUrl(x.story))}">${esc(x.title)}</a>
    <small>同一产品线的 ${esc(x.version)} 已出现，不能断定为同一安装包或又一次发布。</small></span>`).join("");
}
function changeCard(c,expanded=false) {
  const lead=isLead(c), filing=citedReport(c);
  const story=c.story&&stories.get(c.story);
  const path=c.lines.map(id=>coEntry(c.company,id,esc(branchOf(c.company,id).title))).join("");
  const note=c.kind==="目录变化"?"与上次成功采集的目录相比，新增了这些名称。尚未核实上市时间、适配范围和变动原因。":
    c.periodEnd?"发现定期报告标题，等待核对 PDF 原文与财务口径。":"自动收录的报道。业务归属由标题匹配，尚未核对变化性质。";
  const review=lead?`<p class="at-tip">${note}</p>${versionClues(c)}${outLink(c.url,"打开来源","at-more")}`:
    `<dl class="at-facts">${c.prior?`<dt>此前</dt><dd>${esc(c.prior)}</dd>`:""}
      <dt>${c.kind==="定期报告"?"报告要点":"变化"}</dt><dd>${esc(c.delta)}</dd>
      <dt>编辑判断</dt><dd>${esc(c.impact)}</dd>
      ${c.check?`<dt>下一步</dt><dd>${esc(c.check)}</dd>`:""}
    </dl>${splitProducts(c)}${sourcesFor(c.evidence)}`;
  const evidence=`<div class="at-analysis"><div class="at-position">${coEntry(c.company,"",esc(atlasName(c.company))+"全景")}
    ${(c.also||[]).map(x=>coEntry(x.company,"",esc(atlasName(x.company))+"全景")).join("")}
    ${path||(!lead?"<span>公司层面</span>":"<span>业务待核</span>")}</div>
    ${review}<div class="at-links">
      ${filing?filingLink(filing,esc(filing.period)+" · 查原表 "+icon("arrow",14)):""}
      ${story?`<a data-story="${esc(c.story)}" href="${esc(storyUrl(c.story))}">看报道与来源</a>${clipButton(story)}`:""}
      ${["nova-taishan","bird-vwc3","yukit-v20","yukit-network","bird-kvm-hebei"].includes(c.id)?
        actionLink({view:"topics",desk:"av"},"生成项目核对单 "+icon("arrow",14)):""}
      ${!lead?writeFrom(c.id):""}
      ${!expanded?changeLink(c,"单独查看 "+icon("right",13)):""}
    </div></div>`;
  const tags=`<span class="at-badge ${lead?"waiting":""}">${esc(c.kind)}</span><strong>${esc([c,...(c.also||[])].map(x=>atlasName(x.company)).join("、"))}</strong>
    <small>${c.lines.length?esc(c.lines.map(primaryName).join(" · ")):lead?"归属待核":"公司层面"}</small>`;
  return `<article class="at-event ${expanded?"at-large":""}" data-identity="${esc(c.id)}">
    <div class="at-date">${c.day?`<time datetime="${esc(c.day)}">${esc(c.day)}</time>`:""}<small>${esc(c.clock)}</small></div>
    <div class="at-content">${expanded?`<div class="at-tags">${tags}</div><h3>${esc(c.title)}</h3>${evidence}`:
      `<details><summary><span class="at-tags">${tags}</span><span class="at-title">${esc(c.title)}${icon("down",15)}</span></summary>${evidence}</details>`}</div>
  </article>`;
}
function filteredMovements(rows,cos,span=state.span) {
  const lower=span?plusDay(today,1-Number(span)):null;
  return uniqueLeads(rows.filter(c=>cos.includes(c.company)&&(!state.line||c.lines.includes(state.line))&&
    (!lower||c.day&&c.day>=lower)&&(!state.kind||c.kind===state.kind||
      atlas().kinds[state.kind]?.includes(c.kind)||isLead(c)&&c.bucket===state.kind)));
}
function referenceFor(cos) {
  if(atlasFirm()||state.group==="all")return "";
  const reference=state.vs?state.anchor:atlas().reference;
  return reference&&!cos.includes(reference)?reference:"";
}
function timelineURL(){
  return data.site+pathFor({...state,story:"",pick:""});
}
function groupBrief(){
  const cos=timeScope(), changes=filteredMovements(atlasEvents(),cos).filter(c=>c.day);
  const range=state.span?plusDay(today,1-Number(state.span))+" 至 "+today:"已收录的全部日期";
  const business=state.line?primaryName(state.line):"全部环节";
  const kind=atlasKinds[state.kind]||state.kind||"全部变化";
  const ref=referenceFor(cos);
  const head=["# LEDHOT · 同行动向简报","",
    ...(ref?[`参照公司　${atlasName(ref)}（下文只列 ${cos.length} 家同行）`,
      "参照公司同环节　"+data.site+pathFor({view:"atlas",mode:"timeline",company:ref,line:state.line,span:state.span,kind:state.kind})]:[]),
    "简报范围　"+cos.map(atlasName).join("、"),
    range+" · "+business+" · "+kind,
    "站点采集于 "+data.updated.slice(0,16).replace("T"," ")+" 北京时间，编辑核对至 "+atlas().asOf+"。",
    "每家取所选范围内最新一条有日期的解读。没有解读时留空。自动线索与解读分列。",""];
  const broken=companySources(cos).filter(s=>s.status!=="ok");
  if(broken.length)head.push("本期来源限制",...broken.map(s=>"- "+s.name+"　"+healthText(s)),"");
  for(const co of cos){
    head.push("## "+atlasName(co));
    const c=changes.find(item=>item.company===co&&!isLead(item));
    if(!c){
      head.push("该范围暂无已解读记录，未据此判断是否有变化。","");
      continue;
    }
    head.push("",c.day+" · "+c.clock+" · "+c.kind,"",c.title,"",
      "业务位置　"+(c.lines.map(line=>branchOf(c.company,line)?.title).filter(Boolean).join(" / ")||"公司层面"),
      "公开信息　"+c.delta,"解读　"+c.impact);
    if(c.check)head.push("还要核对　"+c.check);
    const others=changes.filter(x=>x!==c&&x.company===co&&x.day===c.day&&!isLead(x));
    if(others.length)head.push(`同日另有 ${others.length} 条解读　`+data.site+pathFor({view:"atlas",mode:"timeline",company:co,line:state.line,kind:state.kind,span:state.span}));
    head.push("原始材料　"+proof(c.evidence[0]).url,
      "解读与全部依据　"+data.site+"?view=atlas&mode=timeline&company="+co+"&pick="+c.id,"");
  }
  const leads=changes.filter(isLead);
  if(leads.length){
    head.push("## 待核线索","","以下仅表示收录到报道或观察到目录变化，尚未确认发布时间与内容。");
    const used=new Set();
    for(const co of cos){
      const candidate=leads.find(c=>!used.has(c.id)&&[c,...(c.also||[])].some(v=>v.company===co));
      if(!candidate)continue;
      used.add(candidate.id);
      const name=[candidate,...(candidate.also||[])].map(x=>atlasName(x.company)).join("、");
      const title=candidate.title.replace(/[\r\n<>[\]*_]/g," ").slice(0,215);
      head.push("",name+" · "+candidate.day+" "+candidate.clock+"　"+title,candidate.url);
      for(const p of candidate.priorVersions||[])head.push("同产品线的 "+p.version+" 在 "+p.day+" 已有记录，不能推定为再次发布。",p.url);
    }
  }
  head.push("","查完整时间线　"+timelineURL());
  return head.join("\n");
}
function briefingDialog() {
  dialog(`<div class="at-brief"><h2 id="dialog-title">同行动向简报</h2>
    <p>沿用当前公司和时间筛选。每家一条最新解读，另列待核线索与来源。日期不明的材料不进入简报。</p>
    <textarea id="at-brief-text" readonly aria-label="同行动向简报内容">${esc(groupBrief())}</textarea>
    <div class="at-actions"><button class="primary" data-brief-copy>${icon("copy",15)} 复制简报</button>
      <button class="soft" data-brief-file>下载 Markdown</button></div></div>`);
}

function timeline() {
  const co=atlasFirm(), model=atlas();
  const cos=timeScope();
  const rows=atlasEvents(), selected=state.pick&&rows.find(c=>c.id===state.pick);
  if(selected) {
    const related=rows.filter(c=>c.id!==selected.id&&selected.lines.some(x=>c.lines.includes(x))&&!isLead(c));
    const near=[...related.filter(c=>c.company===selected.company).slice(0,3),...related.filter(c=>c.company!==selected.company).slice(0,3)];
    return `<div class="at-links at-back">${atlasLink("timeline","四家时间线")}${atlasLink("timeline",esc(atlasName(selected.company))+"全部动向",{company:selected.company})}
      ${coEntry(selected.company,selected.lines[0],"回到业务全景")}</div>
      <section class="panel at-stream">${changeCard(selected,true)}</section>
      ${near.length?`<section class="panel at-stream"><h3>同一环节的其他变化</h3>${near.map(c=>changeCard(c)).join("")}</section>`:""}`;
  }
  const filtered=filteredMovements(rows,cos);
  const dated=filtered.filter(c=>c.day), refs=filtered.filter(c=>!c.day), leads=dated.filter(isLead);
  const title=co?atlasName(co):groupLabel(cos);
  const ref=referenceFor(cos);
  const longer=!filtered.length&&state.span&&["90","180","365",""].find(span=>
    (!span||Number(span)>Number(state.span))&&filteredMovements(rows,cos,span).length);
  return `<section class="panel at-stream"><div class="at-row"><h3>${esc(title)}</h3>
    <div class="at-links"><button class="at-brief-btn" data-peer-brief>${icon("copy",14)} 生成简报</button>
    <button data-copy-timeline>${icon("link",14)} 复制筛选链接</button>
    ${co?coEntry(co,state.line,"看业务全景 "+icon("arrow",14),"at-more"):atlasLink("compare","横向对照 "+icon("arrow",14),{anchor:state.anchor,vs:state.vs},"at-more")}</div></div>
    ${timelineFilter()}
    ${state.pick?'<p class="at-tip">这条自动线索已不在当前索引中，可从下方列表查找。</p>':""}
    <p class="at-tip">${ref?`以${esc(atlasName(ref))}为参照，只列同行。`:""}${dated.length-leads.length} 条有日期的解读，${leads.length} 条待核线索${refs.length?"，另有 "+refs.length+" 条未核实日期的说明":""}。条数不等于发布次数。</p>
    ${refs.length?`<details class="at-undated"><summary>未核实日期的版本说明 · ${refs.length} 条</summary>${refs.map(c=>changeCard(c)).join("")}</details>`:""}
    ${dated.slice(0,count).map(c=>changeCard(c)).join("")}
    ${dated.length>count?`<button class="soft" data-more>继续查看 ${Math.min(20,dated.length-count)} 条 ${icon("down",15)}</button>`:""}
    ${!filtered.length?`<div class="at-empty">本站在此范围内未收录匹配记录，不能据此断定厂商没有变化。
      ${typeof longer==="string"?atlasLink("timeline",longer?"放宽到近 "+longer+" 天":"查看全部日期",{...state,pick:"",span:longer},"at-more"):
        atlasLink("timeline","查看全部变化",{company:co,group:state.group,vs:state.vs,anchor:state.anchor})}</div>`:""}
  </section>`;
}

const money = value=>value>=1e8?(value/1e8).toLocaleString("zh-CN",{minimumFractionDigits:2,maximumFractionDigits:2})+" 亿元":
  (value/1e4).toLocaleString("zh-CN",{maximumFractionDigits:2})+" 万元";
const amountText = n=>n.toLocaleString("zh-CN",{minimumFractionDigits:2,maximumFractionDigits:2})+" 元";
function yoy(number) {
  return typeof number==="number"?`<span class="at-yoy ${number<0?"negative":"positive"}">${number>0?"+":""}${number.toFixed(2)}%</span>`:'<span class="at-na">未摘录</span>';
}
function atShare(r,s) {
  return s.share??(s.amount*(r.segmentUnit==="亿元"?1e8:1)*100/r.total);
}
function atPage(r,page,label) {
  return outLink(r.url+"#page="+page,label||"第 "+page+" 页");
}
const previousBreakdown = r=>facts(r.company).find(other=>other.periodEnd<r.periodEnd&&other.segments.length);
function reportGuide(r) {
  const fallback=previousBreakdown(r);
  if(r.segments.length) {
    const categories=r.segments.slice(0,3).map(s=>esc(s.name)).join("、");
    return `<p>本期摘录了${categories}${r.segments.length>3?"等":""} ${r.segments.length} 项。核对分类时请看
      ${r.segmentPages.map(n=>atPage(r,n)).join("、")}。</p>`;
  }
  return `<p>本期只摘录整体营收。${r.quarter?"请分开看第三季度单季与前三季度累计数据。":""}</p>
    ${fallback?`<h4>另查分项 · ${esc(fallback.period)}</h4>
      <p>${filingLink(fallback,"查看分项表")} · ${atPage(fallback,fallback.segmentPages[0],"原文第 "+fallback.segmentPages[0]+" 页")}。该表仅对应${esc(fallback.period)}，不能用于拆分本期营收。</p>`:""}`;
}
function reportSegments(r) {
  const company=atlasCo(r.company), rounded=!!r.segmentUnit;
  if(!r.segments.length) {
    const fallback=previousBreakdown(r);
    return `<div class="at-empty">这期只摘录整体营收，不能据此推算每种产品的销售额。
      ${fallback?filingLink(fallback,"查看"+esc(fallback.period)+"分项 "+icon("arrow",14)):""}</div>`;
  }
  return `<div class="at-breakdown">
    <div class="at-row"><h3>原报告分项</h3><div class="at-links">${r.segmentPages.map(page=>atPage(r,page)).join("")}</div></div>
    <div class="at-rev-head"><span>披露名称</span><span>金额</span><span>占营业收入</span><span>同比</span></div>
    ${r.segments.map(s=>{
      const share=atShare(r,s);
      const lines=company.branches.filter(b=>b.segments.includes(s.name));
      const amount=rounded?s.amount.toLocaleString("zh-CN",{minimumFractionDigits:2,maximumFractionDigits:2})+" "+r.segmentUnit:money(s.amount);
      return `<div class="at-seg"><div class="at-seg-name"><b>${esc(s.name)}</b>
        ${s.page?atPage(r,s.page,"P"+s.page):""}</div>
        <span title="${rounded?amount:amountText(s.amount)}">${amount}</span>
        <div class="at-share"><progress aria-label="${esc(s.name)}收入占比" value="${share}" max="100"></progress>${share.toFixed(2)}%</div>
        <div>${yoy(s.yoy)}</div>
        ${s.alternative?`<div class="at-alt">两处披露　${atPage(r,s.page,"分产品表")} ${yoy(s.yoy)}　${atPage(r,s.alternative.page,"销售表")} ${yoy(s.alternative.yoy)}。下方按销售表同名基数比较。</div>`:""}
        ${lines.length?`<div class="at-seg-links">关联业务　${lines.map(b=>coEntry(r.company,b.id,esc(b.title))).join("")}</div>`:""}
      </div>`;
    }).join("")}
    <p class="at-tip">${rounded?"金额与占比按公司披露的"+r.segmentUnit+"口径展示，分项四舍五入后合计可能有差异。":"占比按分项金额除以本期营业收入计算，显示时四舍五入。"}
      同比用上年同期口径，未摘录不表示为零。同一报表行可能覆盖多条业务，不能重复相加。</p>
    <details><summary>查看原始金额与页码</summary>${r.segments.map(s=>`<div class="at-raw">${esc(s.name)}
      <span>${rounded?s.amount.toFixed(2)+" "+esc(r.segmentUnit):amountText(s.amount)}</span>${atPage(r,s.page||r.segmentPages[0])}</div>`).join("")}</details>
  </div>`;
}
function financials(co) {
  const firm=atlasCo(co), list=facts(co);
  const r=list.find(r=>r.id===state.report)||list.find(r=>r.segments.length)||list[0];
  const intro=`<h3>${esc(firm.legal)}</h3><p class="at-tip">${esc(firm.disclosure)}</p>`;
  if (!r) return `<section class="panel at-finance">${intro}
    <div class="at-empty">当前没有可核实的定期报告，不能据此判断上市状态或收入规模。</div>
    <div class="at-links">${coEntry(co,"","看产品和业务")}${atlasLink("timeline","查近期变化",{company:co})}
      ${actionLink({view:"sources",company:co,tab:"directory"},"查官方渠道")}</div>
    ${sourcesFor(firm.sources)}</section>`;
  const units=r.quarter?"前三季度累计":r.periodEnd.endsWith("-06-30")?"上半年营业收入":"全年营业收入";
  const specifics=atlas().changes.filter(c=>citedReport(c)===r);
  return `<div class="at-fin-grid"><section class="panel at-finance"><div class="at-row"><h3>${esc(firm.legal)}</h3>
      ${coEntry(co,"","回到业务全景 "+icon("arrow",14),"at-more")}</div>
    <p class="at-tip">${esc(firm.market)} · ${esc(firm.code)} · ${esc(r.provider)} · ${esc(r.published)} 披露</p>
    <div class="at-periods">${list.map(q=>filingLink(q,esc(q.period),q===r?"active":"")).join("")}</div>
    <div class="at-income"><div><small>${units} · 同比</small>
      <div class="at-value">${money(r.total)} ${yoy(r.yoy)}</div>
      <small>${amountText(r.total)} · ${atPage(r,r.totalPage)}</small></div>
      ${r.quarter?`<div><small>第三季度单季 · 同比</small><div class="at-value">${money(r.quarter.total)} ${yoy(r.quarter.yoy)}</div>
        <small>${amountText(r.quarter.total)} · ${atPage(r,r.totalPage)}</small></div>`:""}
      <p>${esc(r.reading)}</p></div>
      ${yearPair(r)}
      ${reportSegments(r)}
      <div class="at-note">${icon("info",16)}<p>${esc(r.caveat)}</p></div></section>
    <aside class="panel at-fin-aside">
      <h3>怎样读${esc(r.period)}</h3>${reportGuide(r)}
      ${outLink(r.url,"打开 "+r.period+" · PDF 共 "+r.pages+" 页","at-pdf")}
      <div class="at-links at-author">${writeFrom("report-"+r.id)}</div>
      ${r.businessPages.length?`<h4>业务与产品原文</h4><div class="at-links">${r.businessPages.map(n=>atPage(r,n)).join("")}</div>`:""}
      <p class="at-tip">采用 PDF 文件页序。若手机没有跳转，请手动定位对应页。</p>
      ${specifics.length?`<h4>从报告中发现的变化</h4>${specifics.map(c=>changeLink(c,esc(c.title)+" "+icon("right",13),"at-find")).join("")}`:""}
      <h4>各期营收同比</h4>
      ${list.map(o=>filingLink(o,`<b>${esc(o.period)}</b> ${yoy(o.yoy)}`,"at-compare-yoy")).join("")}
      <p class="at-tip">年报为全年，中报为 1 至 6 月，三季报为 1 至 9 月。不同长度的期间不能直接计算增减。</p>
      <details><summary>文档校验信息</summary><p class="at-hash">SHA-256　${esc(r.sha256)}</p></details>
    </aside></div>`;
}
// Huidu shortens the same list differently in its catalog and event facets.
// Only link members explicitly present in the video line. Keep the source label as-is.
function vpAliases(co,labels) {
  if(co!=="huidu")return [];
  const vp=s=>/^(?:HD-)?VP\d+(?:\s*\/\s*(?:VP)?\d+)*$/.test(s)?
    s.match(/\d+/g).map(n=>"VP"+n):[];
  const branch=branchOf(co,"video");
  const known=branch?branchModels(branch):[];
  const members=labels.flatMap(vp).filter(m=>known.includes(m));
  if(!members.length)return [];
  const sources=data.control.catalogs.filter(c=>c.company===co)
    .flatMap(c=>c.values.filter(s=>s.startsWith("HD-VP")&&vp(s).length));
  const listed=sources.flatMap(vp);
  const groups=sources.filter(s=>vp(s).every(m=>members.includes(m)));
  return [...groups,...members.flatMap(m=>listed.includes(m)?[m,"HD-"+m]:[m])];
}
const modelFields=(co,label)=>[label,...vpAliases(co,[label])];
function atlasMatches(match) {
  const lines=[];
  for(const [co,c] of Object.entries(atlas().companies)) {
    for(const b of c.branches) {
      const shared=[c.name,c.legal,c.code,co,b.title,primaryName(b.id),b.role];
      const direct=b.groups.flatMap(g=>{
        const models=g.models.filter(m=>match([...shared,g.family,...modelFields(co,m)]));
        if(models.length)return models;
        const group=vpAliases(co,g.models);
        return group.length&&match([...shared,g.family,...group])?g.models:[];
      });
      if(direct.length||match(shared))lines.push({co,id:b.id,title:b.title,models:direct.length?direct:branchModels(b)});
    }
  }
  const events=uniqueLeads(atlasEvents().filter(c=>{
    const shared=[atlasName(c.company),c.company,c.day,c.title,c.kind,c.delta,c.impact,c.check];
    return match(shared)||(c.facets||[]).some(f=>match([...shared,...modelFields(c.company,f.name),f.fact,f.verify]));
  }));
  // Keep time order within each group, with explicit titles ahead of incidental mentions.
  const headline=c=>match([c.title]);
  events.sort((a,b)=>Number(headline(b))-Number(headline(a)));
  const history=historyData(Object.keys(atlas().companies)).filter(h=>match([atlasName(h.company),h.company,h.period,h.title,h.note]));
  const relations=atlas().relationships.filter(r=>match([r.entity,r.scope,r.type,...r.companies.map(atlasName),...r.companies,...r.keywords]));
  return {lines,events,history,relations};
}
function atlasShortcuts(chart,hit) {
  const line=chart.lines[0], change=chart.events[0];
  if(line||change) {
    const branch=line?coEntry(line.co,line.id,
      hit([atlasName(line.co),line.title,line.models.length===1?line.models[0]:""].filter(Boolean).join(" · ")),"search-hit"):"";
    const event=change?changeLink(change,
      hit([change.clock,change.day].filter(Boolean).join(" ")+" · "+change.title),"search-hit"):"";
    return branch+event;
  }
  const r=chart.relations[0], h=chart.history[0];
  if(r)return atlasLink("links",hit(r.entity+" · "+r.type),{entity:r.id},"search-hit");
  return h?actionLink({view:"atlas",q:state.q},hit(h.period+" · "+atlasName(h.company)+" · "+h.title),"search-hit"):"";
}
function atlasLookup(q) {
  const terms=searchTerms(q), related=searchSections(q,terms);
  const {lines,events,history,relations}=related.chart;
  const rows=lines.map(({co,id,title,models})=>coEntry(co,id,`<b>${esc(atlasName(co))} · ${esc(title)}</b>
    <span>${esc(models.slice(0,7).join("、"))} ${icon("right",13)}</span>`));
  return `<section class="panel at-stream"><div class="at-row"><h3>图谱里查找“${esc(q)}”</h3>
    ${actionLink({view:"atlas"},"清除搜索","at-more")}</div>
    <p class="at-tip">${rows.length} 条产品线 · ${events.length} 条变化与线索${history.length?" · "+history.length+" 条沿革":""}${relations.length?" · "+relations.length+" 个关联主体":""}。${terms.length?"收录的是代表型号，未收录不等于没有。":"请输入文字或数字。"}</p>
    ${searchLinks(related,!related.items)}
    <div class="at-results">${rows.join("")}</div>
    ${lookupConnections(relations)}
    ${historyResults(history,!lines.length&&!events.length&&!relations.length)}
    ${events.slice(0,count).map(c=>changeCard(c)).join("")}
    ${events.length>count?'<button class="soft" data-more>继续查看</button>':""}</section>`;
}

function yearsInAtlas() {
  const periods=Object.values(atlas().companies).flatMap(c=>c.history.map(h=>h.period.slice(0,4)));
  return [...new Set(periods)].sort().reverse();
}
function historyStrip(co) {
  const list=atlasCo(co).history;
  const picks=[list[0],list[Math.floor((list.length-1)/2)],list.at(-1)];
  return `<div class="at-strip">${atlasLink("history",`<b>业务如何延伸 ${icon("right",14)}</b><small>查看 ${list.length} 个节点和依据</small>`,{company:co})}
    ${picks.map(p=>atlasLink("history",`<b>${esc(p.period)}</b><span>${esc(p.title)}</span>`,{company:co,year:p.period.slice(0,4)})).join("")}</div>`;
}
function historyData(cos) {
  return cos.flatMap(co=>atlasCo(co).history.map(h=>({...h,company:co})))
    .sort((a,b)=>b.period.localeCompare(a.period));
}
function milestone(h) {
  return `<article class="at-event at-milestone">
      <div class="at-date"><time datetime="${esc(h.period)}">${esc(h.period)}</time></div>
      <div class="at-content">
        <div class="at-links">${coEntry(h.company,"",esc(atlasName(h.company)))}
        ${h.lines.map(line=>coEntry(h.company,line,esc(primaryName(line)))).join("")}</div>
        <h3>${esc(h.title)}</h3>${h.note?`<p>${esc(h.note)}</p>`:""}
        ${sourcesFor(h.evidence)}</div>
    </article>`;
}
function historyResults(hits,open) {
  if(!hits.length)return "";
  return `<details class="at-undated" ${open?"open":""}><summary>业务沿革 · ${hits.length} 条记录</summary>${hits.map(milestone).join("")}</details>`;
}
function historyPage() {
  const co=atlasFirm(), model=atlas();
  const cos=timeScope();
  const sequence=historyData(cos).filter(h=>(!state.year||h.period.slice(0,4)<=state.year)&&
    (!state.line||h.lines.includes(state.line)));
  const title=co?atlasName(co):groupLabel(cos);
  const years=yearsInAtlas();
  const focus={company:co,group:state.group,vs:state.vs,anchor:state.anchor};
  const line=Object.entries(model.lanes).map(([k,v])=>[k,v[0]]);
  return `<section class="panel at-stream">
    <div class="at-row"><h3>${esc(title)} · 历年业务节点</h3>
      ${atlasLink("timeline","查看近期变化 "+icon("arrow",14),{...focus,line:state.line},"at-more")}</div>
    <div class="at-filters">${atOption("line","业务环节",[["","全部环节"],...line],state.line)}
      ${atOption("year","截至年份",[["","所有年份"],...years.map(y=>[y,y+" 年"])],state.year)}
      ${atlasLink("history","从头查看",focus,"at-more")}</div>
    <p class="at-tip">${sequence.length} 个有据可查的节点。按事件发生或报告所属年月回看，只有年份的信息保留到年。事后回顾也可能列在往年，这里不能还原当时可获得的全部资料。</p>
    ${sequence.map(milestone).join("")||'<div class="at-empty">该范围暂未找到可核实的沿革资料。</div>'}</section>`;
}

function healthText(s) {
  const last=s.lastFull?"上次完整读取 "+s.lastFull.slice(0,16).replace("T"," "):"上次完整读取时间未记录";
  return s.status==="ok"?"本轮完整读取":
    s.status==="offline"?"离线预览":(s.status==="partial"?"本轮只读到部分入口":"本轮未读到")+"，"+last;
}
function companySources(cos) {
  const hasA=cos.some(k=>/^(深交所|上交所)/.test(atlasCo(k)?.market||""));
  return data.sources.filter(s=>cos.includes(s.publisher)||s.id==="disclosures"&&hasA);
}
function healthBox(cos) {
  const entries=companySources(cos);
  if(!entries.length||data.offline)return "";
  const missed=entries.filter(s=>s.status!=="ok");
  const intro=missed.length?esc(missed.map(s=>s.name).join("、"))+" 本轮未完整读取，仍显示已收录记录":
    "本轮公司相关渠道 "+entries.length+" 个来源读取正常";
  return `<details class="at-health ${missed.length?"at-health-warn":""}">
    <summary>${intro} · ${esc(stamp(data.updated))} 北京时间</summary>
    <div>${entries.map(s=>`<p>${outLink(s.url,s.name)}　${esc(healthText(s))}</p>`).join("")}
    <small>仅反映登记入口的读取情况。不能覆盖全部产品、公众号和线下活动。</small>
    ${actionLink({view:"sources",tab:"directory",company:cos.length===1?cos[0]:""}," 查官网与公众号")}</div></details>`;
}

function owned(co) {
  return atlas().relationships.filter(r=>r.companies.includes(co));
}
function relationsLink(co,key,label) {
  return atlasLink("links",esc(label),{company:co,entity:key});
}
function companyConnections(co) {
  return `<div class="at-connected">${atlasLink("links",icon("link",15)+" 品牌与关联",{company:co},"at-more")}
    ${owned(co).map(r=>relationsLink(co,r.id,r.entity+" · "+r.type)).join("")}</div>`;
}
function annotatedProof(items) {
  if(!items.length)return "";
  return `<div class="at-proof">${items.map(e=>{
    const r=e.report&&reportOf(e.report), s=proof(e);
    return outLink(s.url,(r?atlasName(r.company)+" ":"")+s.label);
  }).join("")}</div>`;
}
function relationCard(r) {
  const reports=r.transactions?`<div class="at-trades"><h4>2026 年上半年商品交易</h4>
    <p class="at-tip">箭头从卖方指向买方。每行保留披露方在附注中的写法，点击金额查原表。</p>
    ${r.transactions.map(t=>{
      const rep=reportOf(t.report);
      return `<div><span>${esc(t.seller)} ${icon("arrow",15)} ${esc(t.buyer)}</span>
        <strong>${atPage(rep,t.page,amountText(t.amount))}</strong>
        <small>${esc(atlasName(rep.company))}中报 · ${esc(t.label)} · 第 ${t.page} 页</small></div>`;
    }).join("")}</div>`:"";
  const events=(r.changes||[]).map(id=>atlas().changes.find(c=>c.id===id)).filter(Boolean);
  return `<section class="panel at-relationship"><div class="at-row"><div class="at-links">
    ${r.companies.map(k=>coEntry(k,"",esc(atlasName(k))+" "+icon("right",13))).join("")}
    </div><span class="at-badge">${esc(r.type)}</span></div>
    <h3>${esc(r.entity)}</h3><p>${esc(r.scope)}</p>
    <div class="at-position">${r.companies.map(co=>r.lines[co].map(line=>coEntry(co,line,esc(branchOf(co,line).title))).join("")).join("")}</div>
    ${reports}${events.length?`<div class="at-minis">${events.map(c=>changeLink(c,`<small>${esc(c.day||"日期待核")}</small>${esc(c.title)}`)).join("")}</div>`:""}
    <p class="at-caution">${esc(r.boundary)}</p>${annotatedProof(r.evidence)}</section>`;
}
function relations() {
  const co=atlasFirm(), rows=co?owned(co):atlas().relationships;
  const matches=state.entity?rows.filter(r=>r.id===state.entity):[];
  const list=matches.length?matches:rows;
  return `<div class="at-row at-rel-heading"><h3>${esc(co?atlasName(co)+"的关联主体":"从公司到品牌与合作伙伴")}</h3>
      ${matches.length?atlasLink("links","查看更多关系",{company:co},"at-more"):""}</div>
    <div class="at-rel-list ${list.length===1?"one":""}">${list.map(relationCard).join("")}</div>
    <p class="at-tip">依据各期报告及品牌官网列举业务相关主体。关系随时间变化，非完整股权结构或客户名单。</p>`;
}
function lookupConnections(found) {
  return found.length?`<div class="at-connected"><b>关联主体</b>${found.map(r=>relationsLink("",r.id,r.entity)).join("")}</div>`:"";
}
function comparisonGuide(chain) {
  if(chain)return `<div class="at-guide"><b>从供应链看</b> ${relationsLink("digibird","joint","小鸟、利亚德与武汉利亚德羽控，三组商品交易怎么读？")}${icon("right",14)}</div>`;
  const task=atlas().changes.find(c=>c.id==="nova-taishan");
  if(!task)return "";
  return `<div class="at-guide"><b>共同涉及的业务</b>
    ${changeLink(task,"诺瓦旗下北京嗨动把 LED 发送放进光纤坐席，会改变哪些设备的选型？")}${icon("right",14)}</div>`;
}

function yearPair(r) {
  const same=atlas().comparisons?.[r.id];
  if(!same)return "";
  const before=reportOf(same.previous);
  const quarterly=!!r.quarter;
  const rows=same.segments.map(x=>{
    const unit=before.segmentUnit||"元";
    const oldAmount=unit==="元"?money(x.previous):x.previous.toLocaleString("zh-CN",{minimumFractionDigits:2,maximumFractionDigits:2})+" "+unit;
    const sign=x.points>0?"+":"";
    const current=r.segments.find(t=>t.name===x.name);
    const nowAmount=r.segmentUnit?current.amount.toFixed(2)+" "+r.segmentUnit:money(current.amount);
    return `<tr><th scope="row">${esc(x.name)}${x.base?`<small>上期合并比较<br>${esc(x.base.join(" + "))}</small>`:""}</th>
      <td><b>${x.then.toFixed(2)}%</b><small>${oldAmount}</small></td>
      <td><b>${x.now.toFixed(2)}%</b><small>${nowAmount}</small></td>
      <td class="${x.points>0?"at-up":x.points<0?"at-down":""}">${sign}${x.points.toFixed(2)}</td></tr>`;
  }).join("");
  return `<div class="at-same"><div class="at-row"><h3>${quarterly?"对照上年同期":"业务比重怎么变了"}</h3>
     ${filingLink(before,"看"+esc(before.period)+"原表 "+icon("arrow",14),"at-more")}</div>
     <p class="at-tip">${esc(before.period)} → ${esc(r.period)} · 同期${quarterly?"累计":""}营业收入从 ${money(before.total)} 到 ${money(r.total)}。</p>
     ${r.compareNote?`<p class="at-insight">${esc(r.compareNote)}</p>`:""}
     ${quarterly&&before.quarter?`<p>第三季度单季从 ${money(before.quarter.total)} 到 ${money(r.quarter.total)}。</p>`:""}
     ${rows?`<table><thead><tr><th>产品分类</th><th>${esc(before.period)}</th><th>${esc(r.period)}</th><th>变化<small>百分点</small></th></tr></thead>
       <tbody>${rows}</tbody></table>
       <p class="at-tip">按各期营业收入计算占比，差值单位为百分点。披露为约数时取原报告占比。未能确认可比口径的行不直接配对。差值先算后取整，可能与展示值相差 0.01。</p>`:""}
     <div class="at-proof">${[before,r].map(rep=>{
       const pages=rep.segmentPages.length?rep.segmentPages:[rep.totalPage];
       return pages.map(page=>atPage(rep,page,rep.period+" · 第 "+page+" 页")).join("");
     }).join("")}</div></div>`;
}
