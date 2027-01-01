"use strict";

// The same IDs drive deep links, the timeline, the optional local workbench and RSS.
const atlasModes = {compare:"产品对照",overview:"业务全景",timeline:"变化时间线",history:"业务沿革",links:"品牌关系",reports:"读财报"};
const atlasKinds = {product:"新品与改动",direction:"经营与财报",context:"展会与项目",lead:"待核线索"};
function atlasRoute(q,filter) {
  const token = name=>/^[a-z0-9-]{1,90}$/i.test(q.get(name)||"")?q.get(name):"";
  // Old comparison links had one extra column. Keep all visible selections as equals.
  // Old timelines and briefs contained only vs. Preserve that explicitly selected scope.
  const ids=Object.keys(data.atlas.companies);
  const legacy=filter("anchor",ids);
  const selected=(q.get("vs")||"").slice(0,4096).split(",").filter(k=>ids.includes(k));
  if(legacy&&(!q.get("mode")||q.get("mode")==="compare"))selected.unshift(legacy);
  if(!selected.length&&q.get("group")==="chain")selected.push("tricolor","leyard","unilumin");
  return {
    vs:[...new Set(selected)].join(","),
    mode:filter("mode",Object.keys(atlasModes)), line:filter("line",Object.keys(data.atlas.lanes)),
    kind:filter("kind",[...Object.keys(atlasKinds),...Object.values(data.atlas.kinds).flat()]),
    group:filter("group",["all"]), span:filter("span",["30","90","180","365"]),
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
  return {url:r.lookup?r.url:r.url+"#page="+e.page,label:`${r.period} · 第 ${e.page} 页${r.lookup?" · 检索 "+r.code:""}`};
}
function sourcesFor(items) {
  return `<div class="at-proof">${items.map(proof).map(s=>s.locator?
    `<span>${esc(s.label)} · ${esc(s.locator)}</span>`:outLink(s.url,s.label)).join("")}</div>`;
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
  const cos=storyCompanies(e).filter(atlasCo);
  if(!changes.length&&!filing&&!cos.length) return "";
  return `<section class="at-context"><h3>放回公司业务看</h3>
    ${changes.map(c=>`<b>${esc(productPosition(c))} · ${esc(c.kind)}</b>
    <p>${esc(c.prior)} ${esc(c.impact)}</p>${changeLink(c,"看前后变化与证据 "+icon("arrow",14))}`).join("")}
    ${filing?filingLink(filing,esc(filing.period)+" · 收入与原表 "+icon("arrow",14)):""}
    ${cos.length>4?`<details><summary>查看涉及的 ${cos.length} 家公司与品牌</summary>`:""}
    <div class="at-links">${cos.map(co=>coEntry(co,changes.find(c=>c.company===co)?.lines[0],
      esc(atlasName(co))+(cos.length>4?"":"业务全景"))).join("")}</div>${cos.length>4?"</details>":""}
    </section>`;
}
function atlasEntry() {
  return `<div class="at-door">${atlasLink("compare",icon("grid",17)+" 公司图谱",{},"at-map-link")}
    ${actionLink({view:"catalog"},"产品与版本","at-utility")}
    ${actionLink({view:"topics",desk:"fiber"},"10G 试算","at-utility")}
    <span>${data.control.primary.length} 家公司与品牌 · ${Object.keys(atlas().lanes).length} 个业务环节</span>
    ${atlasLink("timeline","最新变化 "+icon("right",14))}
    ${atlasLink("reports","分项收入 "+icon("right",14))}</div>`;
}
let orderedCompanies;
const companyIds = ()=>orderedCompanies??=Object.keys(atlas().companies).sort((a,b)=>atlasName(a).localeCompare(atlasName(b),"zh-CN"));
const laneOrder = ()=>Object.keys(atlas().lanes);
const inLane = line=>companyIds().filter(co=>!line||branchOf(co,line));
const chosenIds = ()=>state.vs?state.vs.split(","):[];
function viewerCompanies() {
  return follows.filter(f=>f.type==="company"&&atlasCo(f.id)).map(f=>f.id);
}
function timeScope() {
  const co=atlasFirm();
  return co?[co]:state.vs?chosenIds():companyIds();
}
function groupLabel(cos) {
  if(!state.vs)return "全部公司";
  return cos.length>4?"自选 "+cos.length+" 家":cos.map(atlasName).join("、");
}
function watchGroup() {
  if(atlasFirm())return [atlasFirm()];
  if(atlasMode()==="compare"&&!state.vs)return inLane(state.line);
  if(atlasMode()==="links")return companyIds().filter(co=>owned(co).length);
  if(atlasMode()==="reports")return companyIds().filter(co=>facts(co).length);
  return timeScope();
}
function watchRivals() {
  const add=watchGroup().filter(id=>!follows.some(f=>f.type==="company"&&f.id===id));
  follows.push(...add.map(id=>({type:"company",id})));
  const ok=memory.write("follow",follows);
  render();
  toast(ok?`已把 ${add.length} 家公司加入“我的关注”`:"本机存储不可用，仅在本次访问中关注");
}
function watchTools(cos) {
  if(cos.length===data.control.primary.length||state.q)return `<div class="at-actions">
    <button class="soft" data-rss-file="feeds/atlas.xml">${icon("rss",15)} 复制图谱 RSS</button></div>`;
  if(cos.length===1)return `<div class="at-actions">${followButton("company",cos[0])}
    <button class="soft" data-rss-file="feeds/${cos[0]}.xml">${icon("rss",15)} 复制公司 RSS</button></div>`;
  const on=cos.every(id=>follows.some(f=>f.type==="company"&&f.id===id));
  return `<div class="at-actions">
    ${on?actionLink({view:"saved",tab:"follow"},icon("check",15)+" 已关注 "+cos.length+" 家","soft"):
       `<button class="primary" data-watch-rivals>＋ 关注 ${cos.length} 家</button>`}
    <button class="soft" data-group-opml>${icon("rss",15)} 导出本组 OPML</button></div>`;
}
function peerEditor(){
  const peers=chosenIds(), ids=companyIds();
  return `<details class="at-editor" ${peers.length===1?"open":""}><summary>${icon("filter",15)} 自选公司对照</summary>
    <div class="at-pick-tools">
      <input id="peer-query" type="search" placeholder="输入公司、品牌或型号" aria-label="查找对照公司" maxlength="80">
      <select id="peer-line" aria-label="按环节选择公司"><option value="">全部环节</option>
        ${laneOrder().map(id=>`<option value="${id}" ${state.line===id?"selected":""}>${esc(primaryName(id))}</option>`).join("")}
      </select>
      ${viewerCompanies().length?'<button class="soft" data-use-watch>选取已关注公司</button>':""}
      <button class="soft" data-clear-peers>清空勾选</button>
    </div>
    <fieldset><legend>勾选要比较的公司，可以跨环节选择</legend>${ids.map(co=>`<label ${state.line&&!branchOf(co,state.line)?"hidden":""}><input
      type="checkbox" data-rival value="${co}" ${peers.includes(co)?"checked":""}>${esc(atlasName(co))}</label>`).join("")}
      <span id="peer-empty" hidden>没有匹配。试试其他品牌名或切换环节。</span></fieldset>
    <div class="at-actions"><button class="primary" data-compare-set>应用对照</button>
    <span id="peer-count" role="status">已选 ${peers.length} 家</span>
    ${peers.length?atlasLink("compare","返回全部公司",{},"at-more"):""}</div>
    <p class="at-tip">应用后可复制网址分享这组公司。自选范围也用于时间线、简报和订阅。</p>
  </details>`;
}
function filterPeers(){
  const terms=searchTerms($("#peer-query").value),line=$("#peer-line").value;
  let shown=0;
  for(const box of all("[data-rival]")){
    const id=box.value, c=atlasCo(id);
    box.parentElement.hidden=!!((line&&!branchOf(id,line))||(terms.length&&!hasTerms(searchFields([
      ...companyTerms(id),...c.branches.flatMap(b=>[b.title,...branchModels(b)])]),terms)));
    if(!box.parentElement.hidden)shown++;
  }
  $("#peer-empty").hidden=!!shown;
  $("#peer-count").textContent="已选 "+all("[data-rival]:checked").length+" 家";
}
function choosePeers(action) {
  if(action!=="apply"){
    const ids=action==="watch"?viewerCompanies():[];
    for(const box of all("[data-rival]"))box.checked=ids.includes(box.value);
    $("#peer-query").value="";
    $("#peer-line").value="";
    filterPeers();
    return;
  }
  const peers=all("[data-rival]:checked").map(e=>e.value);
  if(peers.length<2){toast("请至少勾选两家公司");return;}
  navigate({view:"atlas",mode:"compare",vs:peers.join(",")},{fresh:true,scroll:true});
}
document.addEventListener("input",e=>{if(e.target.id==="peer-query")filterPeers()});
function atlasPage() {
  const mode=atlasMode(), co=atlasFirm(), model=atlas();
  const group=watchGroup();
  const copy=mode==="compare"?`收录 ${companyIds().length} 家公司与品牌，覆盖 ${laneOrder().length} 个业务环节。按产品用途查型号和出处。`:
    mode==="timeline"?"日期按来源标注。展开一条变化，可查原有产品、影响和待核问题。":
    mode==="history"?"按资料回看业务如何延伸。最早收录的记录未必是企业进入该领域的时间。":
    mode==="links"?"追到子公司和品牌，分清产品归属、项目合作与关联交易。":
    mode==="reports"?"按原报告查看业务收入与增速。点击页码可回到 PDF 原表。":
    "按公司名称查代表产品、资料来源和已收录动态。";
  const links=Object.entries(atlasModes).map(([k,label])=>{
    let target=co?{company:co}:{};
    if(k==="compare")target=state.vs?{vs:state.vs}:state.line?{line:state.line}:{};
    else if(["timeline","history"].includes(k)){
      if(!co&&state.vs)target.vs=state.vs;
      if(["compare","timeline","history","overview"].includes(mode))target.line=state.line;
    }
    return atlasLink(k,label,target,!state.q&&mode===k?"selected":"");
  });
  const timelineList=mode==="timeline"&&!state.q&&!state.pick;
  const note=group.length===data.control.primary.length||state.q?"全部公司的解读与线索":
    (group.length<4?group.map(atlasName).join("、"):"本组 "+group.length+" 家")+" · 关注保存在本机";
  const subscriptions=`<div class="at-head-tools">${watchTools(group)}<small>${esc(note)}</small></div>`;
  return `<div class="atlas${timelineList?" at-timeline":""}">
    <header class="at-head"><div><h2>公司图谱</h2><p>${copy}</p></div>
    ${timelineList?`<details class="at-subscriptions"><summary>关注与订阅</summary>${subscriptions}</details>`:subscriptions}</header>
    <div class="at-tabs">${links.join("")}</div>
    ${!state.q&&mode!=="compare"?firmTabs(mode,co):""}
    ${state.q?"":healthBox(group)}
    ${state.q?atlasLookup(state.q):mode==="compare"?comparison():mode==="history"?historyPage():mode==="links"?relations():mode==="timeline"?timeline():
      mode==="reports"?(co?financials(co):reportIndex()):co?overview(co):companyIndex()}
    <footer class="at-foot">业务归类与变化解读核至 ${esc(model.asOf)}。自动线索采集于 ${stamp(data.updated)}。以厂商原文、正式报告及实际交付为准。
    ${outLink(data.site+"api/atlas.json","图谱数据")} ${outLink(data.repo+"/blob/main/docs/company-atlas.md","收录依据")}</footer>
  </div>`;
}
function companySelect(id,chosen,ids=companyIds(),empty="全部公司"){
  return `<select id="${id}" aria-label="选择公司"><option value="">${empty}</option>
    ${ids.map(co=>`<option value="${co}" data-search="${esc([co,...(atlasCo(co)?.aliases||[]),atlasCo(co)?.code,atlasCo(co)?.legal].join(" "))}" ${co===chosen?"selected":""}>${esc(atlasName(co))}</option>`).join("")}</select>`;
}
function firmTabs(mode,selected) {
  const timed=["timeline","history"].includes(mode),mine=viewerCompanies();
  const activeMine=state.vs&&state.vs===mine.join(",");
  const ids=companyIds().filter(co=>mode==="reports"?facts(co).length:mode==="links"?owned(co).length:true);
  return `<div class="at-firms">${atlasLink(mode,mode==="links"?"全部关系":mode==="reports"?"财报目录":"全部公司",{},!selected&&!state.vs?"active":"")}
    ${timed&&state.vs&&!activeMine?atlasLink(mode,"自选 "+chosenIds().length+" 家",{vs:state.vs},"active"):""}
    ${timed&&mine.length?atlasLink(mode,"已关注",{vs:mine.join(",")},activeMine?"active":""):""}
    ${companySelect("atlas-company",selected,selected&&!ids.includes(selected)?[selected,...ids]:ids,"按公司查看")}</div>`;
}
function branchModels(b) {
  return b.groups.flatMap(g=>g.models);
}
function companyTerms(co) {
  const c=atlasCo(co);
  return c?[c.name,c.legal,c.code,co,...(c.aliases||[])]:[brandName(co)];
}
function newest(co,line="") {
  const merged=atlasEvents().filter(c=>c.company===co && c.day&&(!line||c.lines.includes(line)));
  return merged[0];
}
function sectorNav() {
  return `<select id="sector-select" aria-label="选择业务环节"><option value="">全部业务环节</option>
    ${laneOrder().map(id=>`<option value="${id}" ${state.line===id?"selected":""}>${esc(primaryName(id))} · ${inLane(id).length} 家</option>`).join("")}</select>`;
}
function companyIndex(line="") {
  const ids=inLane(line);
  return `<div class="at-company-list">${ids.map(co=>{
    const c=atlasCo(co), b=branchOf(co,line);
    const entry=b?coEntry(co,line,esc(b.title),"at-card-title"):coEntry(co,"",esc(c.name),"at-card-title");
    const models=b?branchModels(b):c.branches.map(b=>b.title);
    return `<article class="panel at-company-card"><div class="at-row">
       ${b?coEntry(co,"",esc(c.name),"at-label"):`<small>${c.branches.length} 条产品线</small>`}
       ${universe.some(e=>storyCompanies(e).includes(co))?companyNews(co,"全部资讯 "+icon("right",12),"at-more"):atlasLink("compare","加入对照",{vs:co,line},"at-more")}</div>
       <h3>${entry}</h3><p>${esc(models.slice(0,5).join(" · "))}${models.length>5?" 等":""}</p>
       ${b?`<p class="at-tip">${esc(b.role)}</p>`:""}
       <div class="at-links">${b&&proof(b.evidence[0]).url?outLink(proof(b.evidence[0]).url,new URL(proof(b.evidence[0]).url).pathname==="/"?"官网首页":"查原文"):actionLink({view:"sources",tab:"directory",company:co},"资料渠道")}
       ${coEntry(co,line,b? "产品与核对项 "+icon("right",13):"业务全景 "+icon("right",13))}</div>
    </article>`;
  }).join("")}</div>`;
}
function reportIndex(){
  const ids=companyIds().filter(id=>facts(id).length);
  return `<section class="panel at-stream"><h3>${ids.length} 家公司 · ${atlas().reports.length} 份已核报告</h3>
    <p class="at-tip">各公司的披露分类不同。选择公司或报告期，核对原始表格、同比与分项范围。</p>
    <div class="at-results">${ids.map(id=>{
      const list=facts(id);
      return atlasLink("reports",`<b>${esc(atlasName(id))} · ${esc(atlasCo(id).code)}</b>
        <span>${esc(list.at(-1).period)} 至 ${esc(list[0].period)} · ${list.length} 份 ${icon("right",13)}</span>`,{company:id});
    }).join("")}</div></section>`;
}
function lineIndex() {
  return `<div class="at-lane-list">${laneOrder().map(id=>{
    const ids=inLane(id), [title,desc]=atlas().lanes[id];
    return `<section class="panel at-lane">
      <div><div class="at-row"><h3>${atlasLink("compare",esc(title)+" "+icon("right",15),{line:id})}</h3>
        <span>${ids.length} 家</span></div>
      <p>${esc(desc)}</p></div><div class="at-chip-list">
        ${ids.map(co=>coEntry(co,id,esc(atlasName(co)))).join("")}
      </div></section>`;
  }).join("")}</div>`;
}
function selectionInfo(){
  const feeds=new Set(data.sources.filter(s=>s.kind==="厂商官网"&&s.status!=="paused"&&atlasCo(s.publisher)).map(s=>s.publisher));
  const filers=new Set(atlas().reports.map(r=>r.company));
  const catalogs=new Set(data.control.catalogs.map(c=>c.company));
  return `<details class="at-method"><summary>收录范围与依据</summary>
    <p>从行业研究、展会报道和标准起草单位查找候选。能查到代表产品和资料出处才列入图谱。报道数量会受公开渠道和语言影响，不能用来判断市场份额。</p>
    <p>已接入 ${feeds.size} 家厂商的公开动态、${catalogs.size} 家的产品或版本目录。另核对了 ${filers.size} 家公司的 ${atlas().reports.length} 份定期报告。各项覆盖可以重叠。</p>
    <p>同一公司的品牌通常合并检索。单独披露财报的控股子公司、独立发布产品的合资公司可能单列。图谱数量不能用来统计独立集团。</p>
    ${sourcesFor(atlas().selection)}
    <div class="at-links">${actionLink({view:"sources",tab:"directory"},"查看每家的资料渠道")}${actionLink({view:"sources"},"查看采集状态")}</div></details>`;
}
function comparison() {
  const cols=chosenIds(), line=state.line;
  const nav=`<section class="panel at-comparison at-map-filters">
    <div class="at-row">${cols.length?`<h3>自选 ${cols.length} 家</h3>`:
      `<div class="at-choose">${sectorNav()}${companySelect("atlas-company","",inLane(line),"直达公司")}</div>`}
      ${cols.length?atlasLink("compare","全部业务环节",{},"at-more"):
        line?atlasLink("timeline","本环节动态 "+icon("right",14),{line},"at-more"):
        atlasLink("overview","全部公司 "+icon("right",14),{},"at-more")}</div>
    ${peerEditor()}
    ${cols.length>1?"":line?`<p class="at-tip">${esc(atlas().lanes[line][1])}</p>`:
      `<p class="at-tip">点公司查产品，点环节看各家型号。名称按拼音或字母排列，同一家公司可出现在多个环节。</p>`}
    ${!cols.length&&!line?selectionInfo():""}
    </section>`;
  if(cols.length<2)return nav+(line?companyIndex(line):lineIndex());
  const rows=laneOrder().filter(id=>cols.some(co=>branchOf(co,id)));
  function cell(co,line) {
    const b=branchOf(co,line);
    if(!b) return '<span class="at-unknown">未核实</span>';
    const examples=branchModels(b).slice(0,2).join(" · ");
    return coEntry(co,line,`<b>${esc(b.title)}${b.integrated?'<em>集成</em>':""}</b><span>${esc(examples)}</span>`,"at-cell");
  }
  const recent=cols.map(co=>{
    const c=newest(co);
    return `<div class="at-recent">${coEntry(co,"",esc(atlasName(co))+" "+icon("right",14))}
      ${c?`<small>${esc(c.day)} · ${esc(c.kind)}</small>${changeLink(c,esc(c.title),"at-story")}`:
        `<small>暂无日期记录</small>${coEntry(co,"","查看产品资料","at-story")}`}</div>`;
  });
  return nav+`<section class="panel at-comparison">
    <div class="at-row"><h3>各家产品按业务环节对照</h3>${atlasLink("timeline","看本组时间线 "+icon("arrow",15),{vs:state.vs},"at-more")}</div>
    <p class="at-tip">同一用途的产品未必能互换。“集成”表示能力包含在其他产品里。“未核实”表示暂无资料。</p>
    <div class="at-table ${cols.length>5?"at-wide":""}"><table class="at-grid"><thead><tr><th>业务环节</th>${cols.map(co=>`<th scope="col">${coEntry(co,"",esc(atlasName(co))+" "+icon("right",13))}</th>`).join("")}</tr></thead>
    <tbody>${rows.map(id=>`<tr><th scope="row">${atlasLink("timeline",esc(primaryName(id)),{line:id,vs:state.vs})}<small>${esc(atlas().lanes[id][1].split("。")[0])}</small></th>${
      cols.map(co=>`<td><span class="at-mobile-name">${coEntry(co,"",esc(atlasName(co)))}</span>${cell(co,id)}</td>`).join("")}</tr>`).join("")}</tbody>
    </table></div>
    <div class="at-recent-grid at-flex-grid">${recent.join("")}</div></section>`;
}

function facts(co) {
  return atlas().reports.filter(r=>r.company===co).sort((a,b)=>b.periodEnd.localeCompare(a.periodEnd));
}
const hasCatalog = co=>data.control.catalogs.some(c=>c.company===co);
function coverageLabel(co) {
  const direct=data.sources.some(s=>s.publisher===co&&s.kind==="厂商官网"&&s.status!=="paused");
  const items=universe.filter(e=>storyCompanies(e).includes(co)).length;
  return [direct?"已接入厂商动态":"据公开报道匹配动态",hasCatalog(co)?"跟踪目录":"",items?items+" 条资讯":"暂无匹配资讯"].filter(Boolean).join(" · ");
}
function companyBar(co) {
  const firm=atlasCo(co), reports=facts(co), latest=reports[0];
  const names=[firm.legal,...(firm.aliases||[])].filter(Boolean);
  return `<section class="panel at-profile"><div class="at-summary">
    <div class="at-row"><h3>${esc(firm.name)}</h3>
    <div class="at-links">${companyNews(co)}
    ${atlasLink("compare","加入对照",{vs:co})}
    ${firm.history.length?atlasLink("history","业务沿革",{company:co}):""}
    ${latest?atlasLink("reports","财报与口径",{company:co}):""}
    ${hasCatalog(co)?actionLink({view:"catalog",company:co},"型号与版本"):""}
    ${actionLink({view:"sources",tab:"directory",company:co},"资料渠道")}</div></div>
    ${names.length?`<small>${esc(names.join(" · "))}${firm.code?` · ${esc(firm.market)} ${esc(firm.code)}`:""}</small>`:""}
    <p class="at-intro">${esc(firm.intro||firm.branches.map(b=>b.title).join("、"))}</p>
    ${firm.customers?`<dl class="at-facts"><dt>服务对象</dt><dd>${esc(firm.customers)}</dd>
    <dt>如何交付</dt><dd>${esc(firm.delivery)}</dd></dl>`:`<p>${esc(coverageLabel(co))}</p>`}
    <details><summary>业务依据</summary>${sourcesFor(firm.sources)}</details></div>
    <div class="at-disclosure">${latest?filingLink(latest,`<small>${esc(latest.period)} · ${latest.quarter?"前三季度累计":"营业收入"}</small>
      <div class="at-value">${money(latest.total)} ${yoy(latest.yoy)}</div>`):`<small>资料覆盖</small><h4>${firm.branches.length} 条产品线 · ${firm.sources.length} 份依据</h4>`}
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
    <div class="at-groups">${b.groups.map(g=>`<div><b>${esc(g.family===b.title?"代表产品":g.family)}</b><div>
      ${g.models.map(m=>`<span>${esc(m)}</span>`).join("")}</div></div>`).join("")}</div>
    ${list.length?`<div class="at-minis">${list.slice(0,show?5:2).map(c=>
      changeLink(c,`<small>${c.day?esc(c.day.slice(5).replace("-","/")):"无日期"} · ${esc(c.kind)}</small>${esc(c.title)}`)).join("")}</div>`:""}
    <p class="at-question"><b>值得核对</b> ${esc(b.check)}</p>
    <div class="at-bottom">${start?`<p>相关财报行　${filingLink(start,esc(start.period+" · "+b.segments.join("、")))}<br><small>披露范围可能更宽，不能当作这里单个产品的收入。</small></p>`:""}
      ${sourcesFor(b.evidence)}
      <div class="at-links">${newest(co,b.id)?atlasLink("timeline","这条线的变化 "+icon("arrow",14),{company:co,line:b.id}):atlasLink("compare","对照同类产品",{line:b.id})}
      ${atlasLink("timeline","对照同类动向",{group:"all",line:b.id})}
      ${atlasCo(co).history.some(h=>h.lines.includes(b.id))?atlasLink("history","追溯这条线",{company:co,line:b.id}):""}</div></div>
    </section>`;
}
function overview(co) {
  const firm=atlasCo(co), line=branchOf(co,state.line);
  const list=line?[line]:firm.branches;
  const nav=`<div class="at-lines">${coEntry(co,"","全部业务",!line?"active":"")}
   ${firm.branches.map(b=>coEntry(co,b.id,esc(primaryName(b.id)),b===line?"active":"")).join("")}</div>`;
  const side=line?`<aside class="panel at-side"><h3>同行在这一环节做什么</h3><p>${esc(atlas().lanes[line.id][1])}</p>
    ${inLane(line.id).filter(k=>k!==co).slice(0,6).map(k=>{
      const b=branchOf(k,line.id);
      return coEntry(k,line.id,`<b>${esc(atlasName(k))} ${icon("right",13)}</b>${esc(b.title)}
        <small>${esc(branchModels(b).slice(0,3).join("、"))}</small>`);
    }).join("")}
    ${atlasLink("compare","查看同环节全部公司 "+icon("arrow",14),{line:line.id},"at-more")}
    ${atlasLink("timeline","合看变化时间线 "+icon("arrow",14),{line:line.id,group:"all"},"at-more")}</aside>`:"";
  return `${line?`<div class="at-slim at-row"><h3>${coEntry(co,"",esc(firm.name))} ${icon("right",15)} ${esc(line.title)}</h3>
    <div class="at-links">${newest(co,line.id)?atlasLink("timeline","这条线的变化",{company:co,line:line.id}):atlasLink("compare","全部同类产品",{line:line.id})}
    ${atlasLink("compare","加入对照",{vs:co,line:line.id})}
    ${facts(co).length?atlasLink("reports","查财报",{company:co}):""}${hasCatalog(co)?actionLink({view:"catalog",company:co},"型号与版本"):""}</div></div>`:companyBar(co)}
    ${line?"":companyConnections(co)+historyStrip(co)}${nav}<div class="at-branches ${line?"at-focus":""}">${list.map(b=>panelFor(co,b)).join("")}${side}</div>
    ${!line?`<p class="at-tip">以上是已核实的代表产品与能力，未列全 SKU。${companyNews(co,"查看这家公司的新闻")}${hasCatalog(co)?" · "+actionLink({view:"catalog",company:co},"打开最新目录记录"):""}</p>`:""}`;
}
let eventsByDate;
function atlasEvents() {
  if(eventsByDate)return eventsByDate;
  const covered = new Set(atlas().changes.map(c=>citedReport(c)?.id).filter(Boolean));
  const disclosures = atlas().reports.filter(r=>!covered.has(r.id)).map(r=>({
    id:"report-"+r.id, company:r.company, lines:[], day:r.published, kind:"定期报告", clock:"报告披露日",
    title:atlasName(r.company)+" "+r.period+" · "+(r.quarter?"前三季度累计":"营业收入")+" "+money(r.total),
    delta:r.reading, impact:r.caveat, evidence:[{report:r.id,page:r.totalPage}],story:r.story
  }));
  return eventsByDate=[...atlas().changes,...atlas().leads,...disclosures].sort((a,b)=>(b.day||"").localeCompare(a.day||""));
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
    ${state.kind||state.line||state.span?atlasLink("timeline","清除筛选",{company:atlasFirm(),group:state.group,vs:state.vs},"at-more"):""}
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
  const related=[c,...(c.also||[])];
  const lanes=[...new Set(related.flatMap(item=>item.lines))];
  const path=related.length>1?"":c.lines.map(id=>coEntry(c.company,id,esc(branchOf(c.company,id).title))).join("");
  const note=c.kind==="目录变化"?"与上次成功采集的目录相比，新增了这些名称。尚未核实上市时间、适配范围和变动原因。":
    story?.control?.lines?"按报道中的参展企业与展品整理，未确认首发日期或交付状态。":
    c.periodEnd?"发现定期报告标题，等待核对 PDF 原文与财务口径。":"依据来源与标题匹配的报道，尚未核对变化性质。";
  const review=lead?`<p class="at-tip">${note}</p>${versionClues(c)}${outLink(c.url,"打开来源","at-more")}`:
    `<dl class="at-facts">${c.prior?`<dt>此前</dt><dd>${esc(c.prior)}</dd>`:""}
      <dt>${c.kind==="定期报告"?"报告要点":"变化"}</dt><dd>${esc(c.delta)}</dd>
      <dt>编辑判断</dt><dd>${esc(c.impact)}</dd>
      ${c.check?`<dt>下一步</dt><dd>${esc(c.check)}</dd>`:""}
    </dl>${splitProducts(c)}${sourcesFor(c.evidence)}`;
  const evidence=`<div class="at-analysis"><div class="at-position">${related.map(x=>
    coEntry(x.company,"",esc(atlasName(x.company))+"全景")).join("")}
    ${path||(related.length>1?"":!lead?"<span>公司层面</span>":"<span>业务待核</span>")}</div>
    ${review}<div class="at-links">
      ${filing?filingLink(filing,esc(filing.period)+" · 查原表 "+icon("arrow",14)):""}
      ${story?`<a data-story="${esc(c.story)}" href="${esc(storyUrl(c.story))}">看报道与来源</a>${clipButton(story)}`:""}
      ${["nova-taishan","bird-vwc3","yukit-v20","yukit-network","bird-kvm-hebei"].includes(c.id)?
        actionLink({view:"topics",desk:"av"},"生成项目核对单 "+icon("arrow",14)):""}
      ${!lead?writeFrom(c.id):""}
      ${!expanded?changeLink(c,"单独查看 "+icon("right",13)):""}
    </div></div>`;
  const involved=related.map(x=>atlasName(x.company));
  const tagNames=involved.length>4?`涉及 ${involved.length} 家公司与品牌`:involved.join("、");
  const tags=`<span class="at-badge ${lead?"waiting":""}">${esc(c.kind)}</span><strong>${esc(tagNames)}</strong>
    <small>${lanes.length>3?lanes.length+" 个业务环节":lanes.length?esc(lanes.map(primaryName).join(" · ")):lead?"归属待核":"公司层面"}</small>`;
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
function timelineURL(){
  return data.site+pathFor({...state,story:"",pick:""});
}
function groupBrief(){
  const cos=timeScope(), changes=filteredMovements(atlasEvents(),cos).filter(c=>c.day);
  const range=state.span?plusDay(today,1-Number(state.span))+" 至 "+today:"已收录的全部日期";
  const business=state.line?primaryName(state.line):"全部环节";
  const kind=atlasKinds[state.kind]||state.kind||"全部变化";
  const head=["# LEDHOT · 同行动向简报","",
    "简报范围　"+(cos.length>10&&!state.vs?"全部 "+cos.length+" 家公司与品牌":cos.map(atlasName).join("、")),
    range+" · "+business+" · "+kind,
    "站点采集于 "+data.updated.slice(0,16).replace("T"," ")+" 北京时间，编辑核对至 "+atlas().asOf+"。",
    "每家取范围内最新一条有日期的解读。超过 10 家时略去没有解读的公司，待核线索单列。",""];
  const broken=companySources(cos).filter(s=>s.status!=="ok");
  if(broken.length)head.push("本期来源限制",...broken.map(s=>"- "+s.name+"　"+healthText(s)),"");
  for(const co of cos){
    const c=changes.find(item=>item.company===co&&!isLead(item));
    if(!c&&cos.length>10)continue;
    head.push("## "+atlasName(co));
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
  if(!changes.length&&cos.length>10)head.push("当前范围暂无有日期的记录。","");
  const leads=changes.filter(isLead);
  if(leads.length){
    head.push("## 待核线索","","以下仅表示收录到报道或观察到目录变化，尚未确认发布时间与内容。");
    const used=new Set();
    for(const co of cos){
      const candidate=leads.find(c=>!used.has(c.id)&&[c,...(c.also||[])].some(v=>v.company===co));
      if(!candidate)continue;
      used.add(candidate.id);
      const firms=[candidate,...(candidate.also||[])];
      const name=firms.length>4?"多家公司 · "+firms.length+" 家":firms.map(x=>atlasName(x.company)).join("、");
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
    return `<div class="at-links at-back">${atlasLink("timeline","全部公司时间线")}${atlasLink("timeline",esc(atlasName(selected.company))+"全部动向",{company:selected.company})}
      ${coEntry(selected.company,selected.lines[0],"回到业务全景")}</div>
      <section class="panel at-stream">${changeCard(selected,true)}</section>
      ${near.length?`<section class="panel at-stream"><h3>同一环节的其他变化</h3>${near.map(c=>changeCard(c)).join("")}</section>`:""}`;
  }
  const filtered=filteredMovements(rows,cos);
  const dated=filtered.filter(c=>c.day), refs=filtered.filter(c=>!c.day), leads=dated.filter(isLead);
  const title=co?atlasName(co):groupLabel(cos);
  const longer=!filtered.length&&state.span&&["90","180","365",""].find(span=>
    (!span||Number(span)>Number(state.span))&&filteredMovements(rows,cos,span).length);
  return `<section class="panel at-stream"><div class="at-row"><h3>${esc(title)}</h3>
    <div class="at-links"><button class="at-brief-btn" data-peer-brief>${icon("copy",14)} 生成简报</button>
    <button data-copy-timeline>${icon("link",14)} 复制筛选链接</button>
    ${co?coEntry(co,state.line,"看业务全景 "+icon("arrow",14),"at-more"):atlasLink("compare","横向对照 "+icon("arrow",14),{vs:state.vs,line:state.line},"at-more")}</div></div>
    ${timelineFilter()}
    ${state.pick?'<p class="at-tip">这条自动线索已不在当前索引中，可从下方列表查找。</p>':""}
    <p class="at-tip">${dated.length-leads.length} 条有日期的解读，${leads.length} 条待核线索${refs.length?"，另有 "+refs.length+" 条未核实日期的说明":""}。条数不等于发布次数。</p>
    ${refs.length?`<details class="at-undated"><summary>未核实日期的版本说明 · ${refs.length} 条</summary>${refs.map(c=>changeCard(c)).join("")}</details>`:""}
    ${dated.slice(0,count).map(c=>changeCard(c)).join("")}
    ${dated.length>count?`<button class="soft" data-more>继续查看 ${Math.min(20,dated.length-count)} 条 ${icon("down",15)}</button>`:""}
    ${!filtered.length?`<div class="at-empty">本站在此范围内未收录匹配记录，不能据此断定厂商没有变化。
      ${typeof longer==="string"?atlasLink("timeline",longer?"放宽到近 "+longer+" 天":"查看全部日期",{...state,pick:"",span:longer},"at-more"):
        atlasLink("timeline","查看全部变化",{company:co,group:state.group,vs:state.vs})}</div>`:""}
  </section>`;
}

const money = value=>Math.abs(value)>=1e8?(value/1e8).toLocaleString("zh-CN",{minimumFractionDigits:2,maximumFractionDigits:2})+" 亿元":
  (value/1e4).toLocaleString("zh-CN",{maximumFractionDigits:2})+" 万元";
const amountText = n=>n.toLocaleString("zh-CN",{minimumFractionDigits:2,maximumFractionDigits:2})+" 元";
function yoy(number) {
  return typeof number==="number"?`<span class="at-yoy ${number<0?"negative":"positive"}">${number>0?"+":""}${number.toFixed(2)}%</span>`:'<span class="at-na">未摘录</span>';
}
function atShare(r,s) {
  return s.share??(s.amount*({"亿元":1e8,"万元":1e4}[r.segmentUnit]||1)*100/r.total);
}
function atPage(r,page,label) {
  return outLink(r.lookup?r.url:r.url+"#page="+page,(label||"第 "+page+" 页")+(r.lookup?" · 检索 "+r.code:""));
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
        <div class="at-share">${share>=0&&share<=100?`<progress aria-label="${esc(s.name)}收入占比" value="${share}" max="100"></progress>`:""}${share.toFixed(2)}%</div>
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
  const intro=`<h3>${esc(firm.legal||firm.name)}</h3><p class="at-tip">${esc(firm.disclosure)}</p>`;
  if (!r) return `<section class="panel at-finance">${intro}
    <div class="at-empty">当前没有可核实的定期报告，不能据此判断上市状态或收入规模。</div>
    <div class="at-links">${coEntry(co,"","看产品和业务")}${atlasLink("timeline","查近期变化",{company:co})}
      ${actionLink({view:"sources",company:co,tab:"directory"},"查官方渠道")}</div>
    ${sourcesFor(firm.sources)}</section>`;
  const units=r.quarter?"前三季度累计":r.periodEnd.endsWith("-06-30")?"上半年营业收入":"全年营业收入";
  const specifics=atlas().changes.filter(c=>citedReport(c)===r);
  return `<div class="at-fin-grid"><section class="panel at-finance"><div class="at-row"><h3>${esc(firm.legal||firm.name)}</h3>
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
      ${outLink(r.url,r.lookup?"检索 "+r.code+" · "+r.period+"（"+r.published+"）":"打开 "+r.period+" · PDF 共 "+r.pages+" 页","at-pdf")}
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
      const shared=[...companyTerms(co),b.title,primaryName(b.id),b.role];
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
    const shared=[...companyTerms(c.company),c.day,c.title,c.kind,c.delta,c.impact,c.check];
    return match(shared)||(c.facets||[]).some(f=>match([...shared,...modelFields(c.company,f.name),f.fact,f.verify]));
  }));
  // Keep time order within each group, with explicit titles ahead of incidental mentions.
  const headline=c=>match([c.title]);
  events.sort((a,b)=>Number(headline(b))-Number(headline(a)));
  const history=historyData(Object.keys(atlas().companies)).filter(h=>match([...companyTerms(h.company),h.period,h.title,h.note]));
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
  if(!list.length)return "";
  const picks=list.length<=3?list:[list[0],list[Math.floor((list.length-1)/2)],list.at(-1)];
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
  const focus={company:co,group:state.group,vs:state.vs};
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
  return data.sources.filter(s=>s.status!=="paused"&&(cos.includes(s.publisher)||s.id==="disclosures"&&hasA));
}
function healthBox(cos) {
  const entries=companySources(cos);
  if(!entries.length||data.offline)return "";
  const missed=entries.filter(s=>s.status!=="ok");
  const incomplete=cos.length===1?esc(missed.map(s=>s.name).join("、")):entries.length+" 个公司相关来源中有 "+missed.length+" 个";
  const intro=missed.length?incomplete+" 本轮未完整读取，仍显示已收录记录":
    "本轮公司相关渠道 "+entries.length+" 个来源读取正常";
  return `<details class="at-health ${missed.length?"at-health-warn":""}">
    <summary>${intro} · ${esc(stamp(data.updated))} 北京时间</summary>
    <div>${entries.map(s=>`<p>${outLink(s.url,s.name)}　${esc(healthText(s))}</p>`).join("")}
    <small>仅反映登记入口的读取情况。不能覆盖全部产品、公众号和线下活动。</small>
    ${actionLink({view:"sources",tab:"directory",company:cos.length===1?cos[0]:""}," 查资料渠道")}</div></details>`;
}

function owned(co) {
  return atlas().relationships.filter(r=>r.companies.includes(co));
}
function relationsLink(co,key,label) {
  return atlasLink("links",esc(label),{company:co,entity:key});
}
function companyConnections(co) {
  if(!owned(co).length)return "";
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
    ${!list.length?'<p class="at-empty">这家公司暂无已核对的关联记录。</p>':""}
    <div class="at-rel-list ${list.length===1?"one":""}">${list.map(relationCard).join("")}</div>
    <p class="at-tip">依据各期报告及品牌官网列举业务相关主体。关系随时间变化，非完整股权结构或客户名单。</p>`;
}
function lookupConnections(found) {
  return found.length?`<div class="at-connected"><b>关联主体</b>${found.map(r=>relationsLink("",r.id,r.entity)).join("")}</div>`:"";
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
