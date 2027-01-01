"use strict";

// All data is built into the page. Filters, search and bookmarks stay on the device.
const $ = selector => document.querySelector(selector);
const all = selector => [...document.querySelectorAll(selector)];
const data = JSON.parse($("#edition").textContent);
const sources = new Map(data.sources.map(s => [s.id, s]));
const universe = [...data.events, ...data.archive];
const stories = new Map(universe.map(e => [e.id, e]));
const days = Object.keys(data.briefs);
const today = data.updated.slice(0, 10);
const views = { atlas:"公司图谱", control:"专业显控", home:"热点", topics:"专题", daily:"每日简报", sources:"信源库", saved:"我的", catalog:"产品与版本" };
const D = $("#dialog");
const container = $("#main-content");
// Reuse the static guide links on the home page, vendor pages and in search.
// Keep their separate shelf out of the news, product and atlas counts.
const guideShelf = $("#field-guides");
function fieldLinks(company = "", terms = []) {
  if (!guideShelf) return "";
  const shelf = guideShelf.cloneNode(true);
  const extra = $("#other-guides");
  if (terms.length && extra) shelf.append(extra.content.cloneNode(true));
  if (company || terms.length) {
    const tools = shelf.querySelector(".field-tools");
    for (const link of tools.querySelectorAll("a")) {
      const entry = [...shelf.querySelectorAll("[data-vendor]")].find(a => a.href === link.href);
      if (entry) entry.dataset.terms += " " + link.dataset.terms;
      else {
        link.dataset.vendor = link.dataset.company || "";
        shelf.append(link);
      }
    }
    tools.remove();
  }
  for (const a of shelf.querySelectorAll("[data-vendor]")) {
    const vendors = a.dataset.vendor.split(" ");
    if ((company && !vendors.includes(company)) ||
        (terms.length && !hasTerms(searchFields([a.textContent, a.dataset.terms]), terms))) {
      a.remove();
    } else if (vendors.length > 1 && company) {
      a.hash = company;
    }
  }
  return shelf.querySelector("[data-vendor]") ? shelf.outerHTML : "";
}
const searchInput = $("#search input");
const symbols = {
  search:'<circle cx="10.7" cy="10.7" r="7.1"/><path d="m16.1 16.1 4.2 4.2"/>',
  rss:'<circle cx="5" cy="19" r="1.25" fill="currentColor"/><path d="M4 11a9 9 0 0 1 9 9M4 4a16 16 0 0 1 16 16"/>',
  bookmark:'<path d="M5 5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2v16l-7-4.5L5 21z"/>',
  github:'<path fill="currentColor" stroke="none" d="M12 .7a11.5 11.5 0 0 0-3.64 22.4c.58.1.79-.25.79-.55v-2.14c-3.22.7-3.9-1.34-3.9-1.34-.52-1.35-1.29-1.7-1.29-1.7-1.05-.72.08-.71.08-.71 1.17.08 1.78 1.2 1.78 1.2 1 1.77 2.66 1.26 3.32.96.1-.76.4-1.26.73-1.56-2.57-.29-5.26-1.28-5.26-5.69 0-1.26.45-2.3 1.19-3.1-.12-.3-.51-1.47.11-3.06 0 0 .97-.31 3.17 1.18a11 11 0 0 1 5.78 0c2.2-1.49 3.16-1.18 3.16-1.18.64 1.59.24 2.76.12 3.06.74.8 1.18 1.84 1.18 3.1 0 4.42-2.7 5.39-5.27 5.68.42.36.78 1.07.78 2.15v3.15c0 .31.21.66.8.55A11.5 11.5 0 0 0 12 .7Z"/>',
  sun:'<circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5"/>',
  moon:'<path d="M20.9 14.1A9 9 0 0 1 9.9 3.1a9 9 0 1 0 11 11Z"/>',
  left:'<path d="m15 6-6 6 6 6"/>',
  right:'<path d="m9 6 6 6-6 6"/>',
  down:'<path d="m6 9 6 6 6-6"/>',
  arrow:'<path d="M4 12h16m-6-6 6 6-6 6"/>',
  external:'<path d="M5 19 19 5M6 5h13v13"/>',
  clock:'<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  close:'<path d="m6 6 12 12M6 18 18 6"/>',
  link:'<path d="m8 11-3 3a4.24 4.24 0 0 0 6 6l3-3m-4-10 3-3a4.24 4.24 0 0 1 6 6l-3 3m-8 3 8-8"/>',
  copy:'<rect x="8" y="8" width="12.5" height="13" rx="2"/><path d="M15 5V4a1.5 1.5 0 0 0-1.5-1.5H4.8A1.8 1.8 0 0 0 3 4.3v9A1.8 1.8 0 0 0 4.8 15H5"/>',
  trending:'<path d="m2.5 17.5 7-7 4 4 8-8m-6 0h6v6"/>',
  calendar:'<rect x="3" y="5" width="18" height="16" rx="2.5"/><path d="M7.5 3v4m9-4v4M3 10h18"/>',
  filter:'<path d="M3 7h5m4 0h9M3 17h9m4 0h5"/><circle cx="10" cy="7" r="2"/><circle cx="14" cy="17" r="2"/>',
  flame:'<path d="M12 22c-4.5 0-8-3.4-8-7.9 0-2.4 1-4.7 2.7-6.3.4 2 1.4 3 2.6 3.5C8.5 7 10.5 4.5 14 2c0 4.4 6 6.5 6 12.1 0 4.5-3.5 7.9-8 7.9Z"/><path d="M10.5 21c-2.3-2-1.9-4.5 1.7-7 .4 2.4 3.5 3.1 2 6.4"/>',
  bolt:'<path fill="currentColor" stroke="none" d="m13.65 1.2-11 12.54c-.5.57-.1 1.46.66 1.46h6.57l-.97 7.1c-.12.81.9 1.23 1.41.65L21.2 10.16c.5-.57.1-1.44-.65-1.44h-6.28l.78-6.87a.8.8 0 0 0-1.4-.65Z"/>',
  target:'<circle cx="12" cy="12" r="8.5"/><circle cx="12" cy="12" r="4"/><path d="M12 1v4m0 14v4M1 12h4m14 0h4"/>',
  info:'<circle cx="12" cy="12" r="9"/><path d="M12 11v5m0-9v.2"/>',
  grid:'<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/>',
  radio:'<path d="M4.5 4.5a10.6 10.6 0 0 0 0 15m15-15a10.6 10.6 0 0 1 0 15m-11.7-12a6.4 6.4 0 0 0 0 9m8.4-9a6.4 6.4 0 0 1 0 9"/><circle cx="12" cy="12" r="1.7" fill="currentColor"/>',
  check:'<path d="m4 12 5 5 11-11"/>',
};
const icon = (key, size=18) => `<svg class="icon i-${key}" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${symbols[key]}</svg>`;
const escapeText = value => String(value ?? "").replace(/[&<>"']/g, ch => ({
  "&":"&amp;", "<":"&lt;", ">":"&gt;", '"':"&quot;", "'":"&#39;"
})[ch]);
const esc = escapeText;
const safeLink = s => /^https:\/\/[a-z0-9.-]+\/[^\s\\]*$/i.test(s) ? esc(s) : "#";
const external = 'target="_blank" rel="noopener noreferrer"';
const studioPath = location.protocol === "file:" ? "column/index.html" : "column/";
const button = (action,name,glyph,extra="") =>
  `<button class="tool" data-action="${action}" title="${name}" aria-label="${name}" ${extra}>${icon(glyph)}</button>`;
const parseDay = day => new Date(day + "T00:00:00Z");
const plusDay = (day,n) => new Date(+parseDay(day) + n*864e5).toISOString().slice(0,10);
const md = day => `${Number(day.slice(5,7))} 月 ${Number(day.slice(8))} 日`;
const weekday = day => "星期"+"日一二三四五六"[parseDay(day).getUTCDay()];
const stamp = iso => iso.slice(5, 16).replace("-", "/").replace("T", " ");
const dayTag = day => day === today ? "今天" : day === plusDay(today,-1) ? "昨天" : weekday(day);
const sourceName = id => sources.get(id)?.name || "原文来源";
const getStory = id => stories.get(id) || saved.find(e => e.id === id) || clips.find(e=>e.id===id);
const storyUrl = id => `?story=${encodeURIComponent(id)}`;
const groupBy = (list, key) => {
  const groups = new Map();
  for (const item of list) {
    const k = item[key];
    if (!groups.has(k)) groups.set(k, []);
    groups.get(k).push(item);
  }
  return groups;
};
const memory = {
  read(key, fallback) {
    try { return JSON.parse(localStorage.getItem("ledhot.1."+key)) ?? fallback; }
    catch { return fallback; }
  },
  write(key, value) {
    try { localStorage.setItem("ledhot.1."+key, JSON.stringify(value)); return true; }
    catch { return false; }
  }
};
function readSaved() {
  const items = memory.read("saved",[]);
  return Array.isArray(items) ? items.filter(e => e && typeof e.id === "string" && /^[a-z0-9-]+$/.test(e.id) &&
    Array.isArray(e.reports) && e.reports.length && Array.isArray(e.tags) && Array.isArray(e.references) &&
    /^\d{4}-\d{2}-\d{2}$/.test(e.day)) : [];
}
let saved = readSaved(), activeSlide = 0, trendDays = 7, count = 20, toastTimer;
let filtersOpen = false;
const isSaved = id => saved.some(e => e.id === id);
function toast(message) {
  const el = D.open ? $("#dialog-toast") : $("#toast");
  if (D.open) $("#toast").hidden=true;
  el.textContent = message; el.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(()=>el.hidden = true, 2400);
}
function setTheme(theme) {
  document.documentElement.dataset.theme = theme;
  const dark = theme === "dark";
  $("#theme").innerHTML = icon(dark ? "sun" : "moon",20);
  $("#theme").setAttribute("aria-label",$("#theme").title = dark ? "切换浅色模式" : "切换深色模式");
}
function route() {
  const q = new URLSearchParams(location.search);
  const filter = (key,options) => options.includes(q.get(key)) ? q.get(key) : "";
  const company=filter("company",Object.keys(data.control.brands));
  const wider=company&&atlasCo(company)&&!data.control.specialists.includes(company);
  // Links made while 专业显控 was the front page carry a role, signal or company without a view.
  const view=filter("view",Object.keys(views))||(["lens","signal","peers","company"].some(k=>q.has(k))&&
    !["category","topic","source","q","sort"].some(k=>q.has(k))?"control":"home");
  return {
    view:view==="control"&&wider?"home":view,
    ...atlasRoute(q,filter),
    peers:filter("peers",["1"]), company, desk:filter("desk",Object.keys(data.desks)),
    lens:filter("lens",Object.keys(data.control.roles)), signal:filter("signal",data.control.signals),
    tab:filter("tab",["follow","clips","directory","updates","hardware","firmware"]),
    category:filter("category",data.categories), topic:filter("topic",data.topics),
    source:filter("source",[...sources.keys()]), q:(q.get("q") || "").slice(0,100).trim(),
    day:filter("day",days), story:q.get("story") || "", sort:filter("sort",["hot"]),
    language:filter("language",["zh","en","official"]), range:filter("range",["7","30"]),
  };
}
let state = route();
function pathFor(params) {
  const query = new URLSearchParams();
  const bare=!["lens","signal","peers","company"].some(key=>params[key]);
  for (const [key,val] of Object.entries(params)) {
    if (val && !(key === "view" && val === "home" && bare)) query.set(key,val);
  }
  if (query.size) return "?" + query;
  // A file: document cannot use pushState to change from the file to its directory.
  return location.protocol === "file:" ? "index.html" : "./";
}
// Keep the reader's place on this history entry, never in a shared link.
function readingPosition() {
  return {
    count, activeSlide, filtersOpen,
    undated: !!$(".at-undated[open]"),
    expanded: all(".at-event[data-identity] details[open]")
      .map(el=>el.closest("[data-identity]").dataset.identity)
  };
}
function reopenMovements(position) {
  const undated=$(".at-undated");
  if(undated && position?.undated)undated.open=true;
  if(!position?.expanded?.length)return;
  for(const entry of all(".at-event[data-identity]")) {
    const detail=entry.querySelector(".at-content > details");
    if(detail && position.expanded.includes(entry.dataset.identity))detail.open=true;
  }
}
function rememberPage() {
  history.replaceState({...history.state,position:readingPosition()},"");
}
function navigate(patch, {fresh=false,scroll=false,replace=false}={}) {
  const next = { ...(fresh ? {} : state), story:"", ...patch };
  if(!replace)rememberPage();
  if (D.open) D.close();
  history[replace ? "replaceState" : "pushState"]({}, "", pathFor(next));
  state=route();
  if (fresh) { filtersOpen = false;activeSlide=0; }
  count=20;
  render();
  if (scroll) window.scrollTo(0,0);
}
// Keep dotted numbers and slash lists intact. A literal term cannot span two fields.
const searchForm = (s,separator) => String(s??"").normalize("NFKC").toLowerCase()
  .replace(/(?<![a-z\d.])\d{1,3}(?:,\d{3})+(?!\d)/g,n=>n.replaceAll(",",""))
  .replace(/\b(micro|mini)[\s_‐‑–—-]+led\b/g,"$1led")
  .replace(/[\s_‐‑–—-]+/g,(gap,i,t)=>/\d/.test(t[i-1])&&/\d/.test(t[i+gap.length])?"-":separator);
const searchText = s => searchForm(s,"");
// Preserve word starts as well as compact compound names. "Cree" must not
// match the middle of "Screens", even when the same title contains "LED".
const searchFields = values => values.map(s=>{
  const words=searchForm(s," ");
  if(!words.includes(" "))return words;
  // e.g. "A10s Plus-N" must also expose "plusn" at a word boundary.
  const parts=String(s).split(/\s+/).map(searchText).join(" ");
  return [words,parts,words.replaceAll(" ","")].join(" ");
}).join(" ");
function searchTerms(q) {
  return q.normalize("NFKC").replace(/\b(micro|mini)\s+led\b/gi,"$1led")
    .split(/\s+/).map(searchText).filter(w=>/[\p{L}\p{N}]/u.test(w)).map(w=>{
    const literal=w.replace(/[.*+?^${}()|[\]\\]/g,"\\$&");
    // 2.6 is neither the tail of 2.2.6 nor the start of 2.60. VP8 is not VP8000M.
    const start=/^\d/.test(w)?"(?<!\\d|\\d\\.)":/^[a-z]{4,}$/.test(w)?"(?<![a-z])":"";
    return new RegExp(start+literal+(/\d$/.test(w)?"(?!\\d|\\.\\d)":""));
  });
}
const hasTerms = (text,terms) => terms.length>0 && terms.every(t=>t.test(text));
const searchable = e => searchFields([
  e.title,e.summary,e.category==="新品发布"?"产品动态":e.category,e.badge,...e.tags,
  ...(e.references||[]).map(([label])=>label),
  ...storyCompanies(e).flatMap(companyTerms),
  ...e.reports.flatMap(r=>[r.title,sourceName(r.source)])
]);
const queryIndex = new Map(universe.map(e=>[e.id,searchable(e)]));
function matches(e,terms) {
  const { q,category,source,topic,range,language,company } = state;
  if (company&&!storyCompanies(e).includes(company)) return false;
  if (category && category !== e.category) return false;
  if (topic && !e.tags.includes(topic)) return false;
  if (range && e.day < plusDay(today,1-Number(range))) return false;
  if ((source || language) && !e.reports.some(r => {
    const s = sources.get(r.source);
    return (!source || r.source === source) && (!language || (language==="official" ? s?.kind==="厂商官网" : s?.language===language));
  })) return false;
  if (!q) return true;
  return hasTerms(queryIndex.get(e.id)||searchable(e),terms);
}
function searchSections(q,terms) {
  const match=values=>hasTerms(searchFields(values),terms);
  const catalog=catalogMatches(match,q), chart=atlasMatches(match);
  const items=catalog.reduce((n,c)=>n+c.values.length,0);
  const records=chart.lines.length+chart.events.length+chart.history.length+chart.relations.length;
  const news=universe.filter(e=>hasTerms(queryIndex.get(e.id),terms)).length;
  return {catalog,chart,items,records,news};
}
function searchLinks({catalog,chart,items,records,news},compact=false) {
  const {view,q}=state;
  const block=(target,label,example="")=>`<div class="search-scope">
    ${actionLink({view:target,q},label+icon("right",14),"search-total")}${compact?"":example}</div>`;
  const first=catalog[0];
  const hit=label=>esc(label)+" "+icon("right",13);
  const product=first?actionLink({view:"catalog",company:first.company,q},
    hit(brandName(first.company)+" · "+first.values[0]),"search-hit"):"";
  return `<div class="search-links${compact?" compact":""}" role="group" aria-label="其他栏目中的匹配">
    ${view==="catalog"?"":block("catalog",`产品与版本 ${items} 项`,product)}
    ${view==="atlas"?"":block("atlas",`公司图谱 ${records} 条`,atlasShortcuts(chart,hit))}
    ${view==="home"?"":block("home",`全部资讯 ${news} 条`)}
  </div>`;
}
function searchEmpty(related,valid,hasGuide) {
  if(!valid)return placeholder("请输入文字或数字","可以搜索公司、型号或版本号。",true);
  if(related.news)return `<div class="empty search-empty">当前筛选下没有匹配的资讯。${actionLink({view:"home",q:state.q},`查全部资讯（${related.news} 条）`)}</div>`;
  if(related.items||related.records||hasGuide)return '<p class="search-empty">暂无匹配的资讯，可查看上方资料。</p>';
  return placeholder("没有找到匹配内容","试试公司名、产品系列或其他关键词。",true);
}
function bookmark(e, label=false) {
  const on = isSaved(e.id), text = on ? "取消收藏" : "收藏";
  return `<button class="bookmark ${label?"soft":"tool"}" data-action="save" data-id="${esc(e.id)}" aria-pressed="${on}" title="${text}" aria-label="${text}">${icon("bookmark",18)}${label ? (on?"已收藏":"收藏") : ""}</button>`;
}
// Old bookmarks can outlive the edition in which they were saved.
const badgeOf = e => e.badge || e.control?.stage || (e.category==="新品发布"?"产品动态":e.category);
const dateOf = e => e.dateline || "报道日期 "+e.day;
const dateLines = e => dateOf(e).split(" · ").map(part=>`<span>${esc(part)}</span>`).join("");
function category(e,detail=false) {
  // General news keeps the reader's category. The legacy product filter also
  // includes exhibitions and updates, so its key must never label a story.
  const label=detail||e.category==="新品发布"||e.badge==="版本待核"?badgeOf(e):e.category;
  return `<span class="category c${data.categories.indexOf(e.category)}">${esc(label)}</span>`;
}
function linkToStory(e, content, cls="") {
  return `<a class="${cls}" href="${storyUrl(e.id)}" data-story="${esc(e.id)}">${content}</a>`;
}
function tags(e,limit=2) {
  return e.tags.slice(0,limit).map(t=>`<a class="tag" data-topic="${esc(t)}" href="${pathFor({topic:t})}"># ${esc(t)}</a>`).join("");
}


function hero() {
  const list = slideIds();
  if (!list.length) return "";
  activeSlide = activeSlide % list.length;
  const e = stories.get(list[activeSlide]);
  const pos = activeSlide+1;
  return `<section class="hero slide-${pos}" aria-label="行业焦点" aria-roledescription="轮播图">
    <div class="hero-top"><span class="focus-tag">${icon("bolt",14)} ${state.view==="control"?"显控焦点":"行业焦点"}</span><span>${esc(badgeOf(e))} · ${e.day.slice(5).replace("-","/")}</span></div>
    <div class="hero-body" aria-live="polite">
      <h2 class="${e.title.length>32?"long":""}">${linkToStory(e,esc(e.title).replace(/(\d+(?:\.\d+)? (?:米级|英寸|尼特)|(?:Micro|Mini) LED|4K COB|接收卡|10G 光纤直连|XA100 OPT|控制器|会议室)/g,'<span class="unit">$1</span>'))}</h2>
      ${e.summary ? `<p>${esc(e.summary).replace(/(\d+×\d+@\d+ Hz|\d+ bit)/g,'<span class="unit">$1</span>')}</p>` : `<p>${md(e.day)} · ${esc(sourceName(e.reports[0].source))}${e.tags.length?" · "+esc(e.tags.join(" / ")):""}</p>`}
    </div>
    <div class="hero-bottom">
      ${linkToStory(e,"查看详情"+icon("arrow",16),"hero-more")}
      ${list.length>1 ? `<div class="pager">
        <span class="slide-count"><strong>0${pos}</strong> / 0${list.length}</span>
        ${button("prev","上一个焦点","left")}${button("next","下一个焦点","right")}
      </div>` : ""}
    </div>
  </section>`;
}
function sparkline(values,idx) {
  const max = Math.max(1,...values);
  const xy = values.map((a,i)=>[i*82/(values.length-1),23-a*19/max]);
  const parts = xy.slice(1).map(([x,y],i)=>{
    const [px,py] = xy[i], mid=(px+x)/2;
    return `C${mid} ${py},${mid} ${y},${x} ${y}`;
  });
  const line = `M0 ${xy[0][1]} `+parts.join(" ");
  const label = "按日收录数 "+values.join("、");
  return `<svg width="86" height="26" viewBox="-1 0 86 26" class="spark" role="img" aria-label="${label}">
    <title>${label}</title><defs><linearGradient id="spark-${idx}" x1="0" x2="0" y1="0" y2="1">
      <stop offset="0%" stop-color="currentColor" stop-opacity=".18"/><stop offset="100%" stop-color="currentColor" stop-opacity=".01"/>
    </linearGradient></defs>
    <path d="${line} L82 26 H0 Z" fill="url(#spark-${idx})"/>
    <path d="${line}" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>
    <circle cx="82" cy="${xy.at(-1)[1]}" r="2" fill="currentColor"/></svg>`;
}
function trends() {
  const series = Array.from({length:trendDays},(_,i)=>plusDay(today,i+1-trendDays));
  const trends = data.topics.map(name => {
    const values = series.map(date=>data.events.filter(e=>e.day===date && e.tags.includes(name)).length);
    return {name, values, n:values.reduce((a,b)=>a+b,0)};
  }).filter(t=>t.n).sort((a,b)=>b.n-a.n).slice(0,5);
  return `<section class="panel trends">
    <div class="section-bar"><h2>${icon("trending",21)}热门话题</h2>
      <label class="select-label">近 ${trendDays} 天 ${icon("down",14)}
        <select id="period" aria-label="话题统计周期"><option value="7" ${trendDays===7?"selected":""}>近 7 天</option><option value="30" ${trendDays===30?"selected":""}>近 30 天</option></select>
      </label>
    </div>
    <ol>${trends.map(({name,values,n},i)=>`<li><a href="${pathFor({topic:name})}" data-topic="${esc(name)}">
      <em>0${i+1}</em><span class="topic-name">${esc(name)}</span>${sparkline(values,i)}<span class="volume">${n} <small>条</small></span>
    </a></li>`).join("") || "<li>所选周期暂无数据</li>"}</ol>
  </section>`;
}
function hotList() {
  const rows = data.hot.map(id=>stories.get(id)).filter(e=>e.publishers>=2)
    .sort((a,b)=>b.publishers-a.publishers || b.day.localeCompare(a.day)).slice(0,5);
  if (!rows.length) return "";
  return `<section class="panel hot-list">
    <div class="section-bar"><h2>${icon("flame",21)}多源热点</h2><span class="muted">近 7 天</span></div>
    <ol>${rows.map((e,i) => `<li>${linkToStory(e,`<span class="rank">${i+1}</span>
      <div><h3>${esc(e.title)}</h3><p>${e.publishers} 家出版方 <span>·</span> ${e.reports.length} 篇报道</p></div>`)}</li>`).join("")}</ol>
    <a data-view="sources" href="?view=sources" class="how">了解来源与排序 ${icon("right",14)}</a>
  </section>`;
}
function subscribe() {
  return `<section class="panel subscribe">
    <h2>${icon("rss",20)}订阅 LEDHOT</h2><p>通过 RSS 阅读最新资讯或每日简报。</p>
    <button class="soft" data-action="rss">获取订阅地址 ${icon("arrow",15)}</button>
  </section>`;
}
function article(e,{compact=false,daily=false,pro=false}={}) {
  const report=e.reports[0];
  const more=e.reports.length>1;
  const others=daily&&more?[...new Set(e.reports.slice(1).map(r=>sourceName(r.source)))]
    .filter(name=>name!==sourceName(report.source)):[];
  const byCompany=storyCompanies(e);
  const companyTags=byCompany.length>2?linkToStory(e,"涉及 "+byCompany.length+" 家","tag"):
    byCompany.map(k=>actionLink(e.control?toPro({company:k}):{view:"home",company:k},esc(brandName(k)),"tag")).join("");
  const coverage=(others.length?"另见 "+others.slice(0,2).join("、")+" · 共 ":"")+e.reports.length+" 篇报道";
  return `<article class="event ${compact?"compact":""}" data-article="${esc(e.id)}">
    <div class="event-inner">
      <div class="event-head">${pro && e.control?stageBadge(e):category(e)}
        <h3>${linkToStory(e,esc(e.title))}</h3>
      </div>
      ${e.summary ? `<p class="summary">${esc(e.summary)}</p>` : ""}
      ${pro ? angleLine(e) : ""}
      <div class="meta">
        <time datetime="${esc(e.day)}" title="${esc(dateOf(e))}">${esc(compact||e.dateline?.includes("最近报道日")?dateOf(e):e.time || (daily?"":dayTag(e.day)))}</time>
        <a class="original" href="${safeLink(report.url)}" title="在新窗口打开原文" ${external}>${esc(sourceName(report.source))} ${icon("external",12)}</a>
        ${more ? linkToStory(e,esc(coverage),"more-sources") : ""}
        ${state.view==="saved" && state.tab==="clips"?`<button class="text-button" data-clip="${esc(e.id)}" aria-label="移出选题夹　${esc(e.title)}">移出选题夹</button>`:""}
        <span class="row-tags">${pro && byCompany.length ? companyTags : tags(e)}</span>
      </div>
    </div>
    <div class="row-actions">${bookmark(e)}</div>
  </article>`;
}
function placeholder(title,detail,reset=false) {
  return `<section class="empty">
    ${icon(reset?"search":"bookmark",27)}
    <h3>${esc(title)}</h3><p>${esc(detail)}</p>
    <button class="primary" ${reset?'data-action="clear"':'data-view="home"'}>${reset?"清空筛选":"浏览最新资讯"}</button>
  </section>`;
}
function filterRow() {
  const {category,topic,range,language,source,company} = state;
  const opts = (items,active) => items.map(([value,label])=>`<option value="${esc(value)}" ${value===active?"selected":""}>${esc(label)}</option>`).join("");
  const select = (key,label,items,active) => `<label><span class="sr-only">${label}</span>
    <select data-filter="${key}" aria-label="${label}">${opts(items,active)}</select>${icon("down",14)}</label>`;
  const filters = [topic,source,language,range,company].filter(Boolean).length;
  return `<div class="filters">
    <div class="chips" role="group" aria-label="资讯分类">
      ${["",...data.categories].map(c=>{
        const label=c==="新品发布"?"产品动态":c||"全部";
        return `<button data-category="${esc(c)}" aria-label="${esc(label)}" aria-pressed="${category===c}">${esc(label.slice(0,2))}<span>${esc(label.slice(2))}</span></button>`;
      }).join("")}
    </div>
    <button class="filter-toggle" data-action="filter" aria-label="筛选" aria-expanded="${filtersOpen}">${icon("filter",16)}<span>筛选</span>${filters?` (${filters})`:""}</button>
  </div>
  ${filtersOpen?`<div class="filter-extra">
    ${select("company","公司与品牌",[["","全部公司"],...companyIds().map(k=>[k,atlasName(k)])],company)}
    ${select("topic","话题",[["","全部话题"],...data.topics.map(t=>[t,t])],topic)}
    ${select("source","信源",[["","全部信源"],...data.sources.map(s=>[s.id,s.name])],source)}
    ${select("language","来源类型",[["","全部原文"],["zh","含中文原文"],["en","含英文原文"],["official","含厂商官网"]],language)}
    ${select("range","时间范围",[["","全部时间"],["7","近 7 天"],["30","近 30 天"]],range)}
    <button class="text-button" data-action="clear">重置</button>
  </div>`:""}`;
}
function feed() {
  const {q,topic,source,sort,view,category,range,language,company} = state;
  const archive = view==="saved";
  const constrained = !!(q || topic || source || range || language || category || company);
  const base = archive ? saved.map(e=>stories.get(e.id)||e) : sort ? data.hot.map(id=>stories.get(id)) : q || source || company ? universe : data.events;
  const terms=searchTerms(q);
  const list=base.filter(e=>matches(e,terms));
  const related=q&&!archive?searchSections(q,terms):null;
  const subset=list.slice(0,count);
  const shelf=related&&terms.length ? fieldLinks("",terms) : "";
  const empty=()=>related?searchEmpty(related,terms.length,Boolean(shelf)):archive&&!constrained?
    placeholder("还没有收藏","点击资讯右侧的书签图标，下次就能在这里找到它。"):
    placeholder("没有找到符合条件的资讯","试试其他关键词，或放宽时间和来源限制。",true);
  const heading=archive?"我的收藏":q?"资讯":company?brandName(company):topic?topic:source?sourceName(source):sort?"本周热榜":"最新资讯";
  const groups = sort || archive ? "" : [...groupBy(subset,"day")].map(([day,items])=>
    `<section class="group"><div class="day"><h3>${icon("calendar",15)}${md(day)}</h3>${dayTag(day)}<span></span></div>
     ${items.map(e=>article(e)).join("")}</section>`).join("");
  return `<section class="feed panel" id="feed">
    ${related?`<div class="search-heading">
      <button data-remove="q" title="移除关键词" aria-label="移除关键词 ${esc(q)}">${esc(q)} ${icon("close",13)}</button>
      ${terms.length?followButton("q",q):""}</div>
      ${searchLinks(related,list.length>1||!related.items&&!related.records)}
      ${shelf}`:""}
    <div class="section-bar feed-bar">
      <h2>${archive?icon("bookmark",21):q?icon("search",21):icon("radio",21)}${esc(heading)}</h2>
      ${!constrained && !archive ? `<span class="updated" title="每 8 小时尝试采集">北京时间 ${stamp(data.updated)} 更新</span>` : `<span class="updated">${list.length} 条</span>`}
      ${archive?"":`<div class="sort"><button data-sort="" aria-pressed="${!sort}">最新</button><button data-sort="hot" aria-pressed="${!!sort}">热门</button></div>`}
    </div>
    ${archive?'<p class="hint">收藏保存在当前浏览器，清除站点数据后会丢失。</p>':""}
    ${company&&!archive&&atlasCo(company)?`<div class="quick-links all-company">
      ${coEntry(company,"","业务全景")}${atlasLink("timeline","变化时间线",{company})}
      ${data.control.specialists.includes(company)?actionLink(toPro({company}),"仅看显控"):""}
      ${followButton("company",company,true)}</div>`:""}
    ${(archive&&q||topic||source||range||language||company)?`<div class="applied">${[
      ["q",archive?q:""],["company",brandName(company)],["topic",topic],["source",source?sourceName(source):""],["range",range?`近 ${range} 天`:""],
      ["language",({zh:"中文原文",en:"英文原文",official:"厂商官网"})[language]]
    ].filter(([,v])=>v).map(([k,v])=>`<button data-remove="${k}" title="移除条件">${esc(v)} ${icon("close",13)}</button>`).join("")}
    <button class="text-button" data-action="clear">清空</button></div>`:""}
    ${archive&&q&&terms.length?followButton("q",q):""}${filterRow()}
    ${!list.length?empty():groups || subset.map(e=>article(e,{compact:true})).join("")}
    ${list.length>count ? `<button class="load" data-action="more">加载更多 ${icon("down",16)}<span>${count} / ${list.length}</span></button>`:
      list.length>0?`<div class="end">共 ${list.length} 条资讯</div>`:""}
  </section>`;
}
// Editors write one sentence on what changed. Other recent items stay visible
// as plain headlines, so a launch nobody has annotated yet is not dropped.
const ROUTINE=/^资料索引 · /;
function newsFor(category) {
  const list=data.events.filter(e=>e.category===category&&!ROUTINE.test(e.title)&&e.badge!=="版本待核"&&
    !(e.tags.includes("照明")&&!e.tags.some(t=>["Micro LED","Mini LED","大屏显示","显示控制","近眼显示"].includes(t))));
  const told=list.filter(e=>e.shift).slice(0,6);
  return {told,plain:list.filter(e=>!told.includes(e)&&e.day>=plusDay(today,-20)).slice(0,4)};
}
function newsPanel(title,glyph,category) {
  const {told,plain}=newsFor(category);
  const from=e=>esc(sourceName(e.reports[0].source));
  return `<section class="panel lead-news">
    <div class="section-bar"><h2>${icon(glyph,21)}${title}</h2>
      <a class="muted" href="${esc(pathFor({category}))}" data-go>全部 ${icon("right",13)}</a></div>
    <ol>${told.map(e=>`<li>
      <h3>${linkToStory(e,esc(e.title))}</h3>
      <p class="shift"><b>变化</b>${esc(e.shift)}</p>
      <p class="lead-meta"><time datetime="${esc(e.day)}">${md(e.day)}</time>
        <a href="${safeLink(e.reports[0].url)}" ${external}>${from(e)} ${icon("external",11)}</a></p></li>`).join("")}</ol>
    ${plain.length?`<div class="lead-plain"><h3>其他</h3>
      <ul>${plain.map(e=>`<li><time datetime="${esc(e.day)}">${e.day.slice(5).replace("-","/")}</time>${linkToStory(e,esc(e.title))}</li>`).join("")}</ul></div>`:""}
  </section>`;
}
const yuan=n=>{
  const v=Math.abs(n)/1e8;
  return v>=10?v.toFixed(1):v>=.1?v.toFixed(2):"";
};
const sum=n=>yuan(n)?yuan(n)+" 亿":Math.round(Math.abs(n)/1e4)+" 万";
const swing=rate=>`<span class="${rate<0?"down":"up"}">${rate<0?"少":"多"} ${Math.abs(rate).toFixed(Math.abs(rate)<10?1:0)}%</span>`;
function profitCell(c) {
  const now=c.profit<0?"亏 "+sum(c.profit):sum(c.profit);
  const then=c.profitPrior<0?"去年同期亏 "+sum(c.profitPrior):c.profit<0?"去年同期赚 "+sum(c.profitPrior):swing(c.profitYoy);
  return `<b>${now}</b><small>${then}</small>`;
}
function earningsPanel() {
  const e=data.earnings;
  return `<section class="panel money" id="earnings">
    <div class="section-bar"><h2>${icon("trending",21)}财报重点</h2><span class="muted">${esc(e.period)}，都和去年同期比</span></div>
    <div class="money-trends">${e.trends.map((t,i)=>`<article><h3><em>${i+1}</em>${esc(t.title)}</h3><p>${esc(t.text)}</p>
      ${t.inference?`<p class="guess"><b>推断</b>${esc(t.inference)}</p>`:""}
      ${t.sources?`<p class="lead-meta">${t.sources.map(([label,url])=>outLink(url,label)).join("")}</p>`:""}</article>`).join("")}</div>
    <div class="money-rows" role="table" aria-label="五家公司对比">
      <div class="money-row money-head" role="row"><span role="columnheader">公司</span><span role="columnheader">收入</span><span role="columnheader">净利润</span><span role="columnheader">每收 100 元剩的毛利</span><span role="columnheader">怎么看</span></div>
      ${e.companies.map(c=>`<div class="money-row" role="row">
        <div role="cell" class="money-name">${coEntry(c.company,"",esc(atlasName(c.company)))}<small>${esc(c.role)}</small></div>
        <div role="cell" data-label="收入"><b>${sum(c.revenue)}</b><small>${swing(c.revenueYoy)}</small></div>
        <div role="cell" data-label="净利润">${profitCell(c)}</div>
        <div role="cell" data-label="百元毛利"><b>${c.margin.toFixed(0)} 元</b><small class="${c.margin<c.marginPrior?"down":"up"}">去年 ${c.marginPrior.toFixed(0)} 元</small></div>
        <div role="cell" class="money-take"><strong>${esc(c.take)}</strong><p>${esc(c.why)}${c.inference?` <span class="guess"><b>推断</b>${esc(c.inference)}</span>`:""}</p>
          <p class="lead-meta">${outLink(c.url,"季报原文")}<span>第 ${c.pages.join("、")} 页</span></p></div></div>`).join("")}
    </div>
    <p class="hint">${esc(e.next)}数字取自各公司季报，毛利按收入和成本算出。${atlasLink("reports","看分项收入")}</p>
  </section>`;
}
function home() {
  const full = state.view === "home" && !["q","topic","source","company","category","sort","language","range"].some(k=>state[k]);
  return `${full?`<div class="lead-grid">${newsPanel("新品","bolt","新品发布")}${newsPanel("技术动向","target","技术进展")}</div>${earningsPanel()}`:""}
    <div class="columns below">${feed()}<aside>${trends()}${full?hotList():""}${subscribe()}</aside></div>`;
}

function daily() {
  const day = state.day || days[0], pos = days.indexOf(day);
  const list = data.briefs[day].map(id=>stories.get(id));
  const pubs = new Set(list.flatMap(e=>e.reports.map(r=>sources.get(r.source).publisher)));
  return `<div class="columns">
    <section class="panel briefing">
      <div class="digest-top">
        <div><span class="eyebrow">LEDHOT &nbsp; / &nbsp; DAILY</span><h2>每日简报</h2></div>
        <div class="dates">
          ${button("previous-day","上一期","left",pos===days.length-1?"disabled":"")}
          <label class="select-label">${icon("calendar",16)}${day} ${icon("down",14)}
          <select id="date" aria-label="选择简报日期">${days.map(date=>`<option value="${date}" ${date===day?"selected":""}>${date} ${weekday(date)}</option>`).join("")}</select></label>
          ${button("next-day","下一期","right",pos===0?"disabled":"")}
        </div>
      </div>
      <div class="digest-meta">
        <span>${list.length} 条精选 · ${list.reduce((n,e)=>n+e.reports.length,0)} 篇报道 · ${pubs.size} 家出版方</span>
        <div class="digest-actions">
          <button class="text-button" data-action="copy-day">${icon("copy",15)}复制简报</button>
          <button class="text-button" data-action="copy-day-short" title="仅保留当天的报道链接">复制短版</button>
        </div>
      </div>
      ${list.map(e=>article(e,{daily:true})).join("")}
      <p class="hint">按最近报道日组稿，每期最多 8 条。出版方按全部关联报道去重，补充出处另列。多篇报道可能引用同一份材料。日期菜单只列有资讯的日子。</p>
    </section>
    <aside>${subscribe()}${trends()}</aside>
  </div>`;
}
function releaseMethod(){
  const labels={push:"代码或资料推送",workflow_dispatch:"手动刷新",schedule:"定时采集",offline:"离线预览",local:"本机构建",other:"其他构建"};
  const run=data.publication;
  if(!run||!Object.hasOwn(labels,run.trigger))return "";
  return `<div class="quick-links release-method">
    <span>本期更新方式　<strong>${labels[run.trigger]}</strong></span>
    ${run.run?outLink(run.run,"查看本期运行记录"):""}
    ${outLink(data.repo+"/actions/workflows/publish.yml?query=event%3Aschedule","只看定时记录")}
  </div>`;
}
function directory() {
  if(state.tab==="directory")return '<div class="section-bar"><h2>公司与资料渠道</h2>'+actionLink({view:"sources"},"全部信源","soft")+'</div>'+companyLinks("sources")+channels();
  const statuses = {ok:"正常",partial:"部分可用",error:"暂不可用",offline:"离线预览",paused:"暂停采集"};
  const healthy = data.sources.filter(s=>s.status==="ok").length;
  return `<section class="directory">
    <div class="section-bar">
      <h2>${icon("grid",22)}信源库</h2>
      <div class="quick-links">${actionLink({view:"sources",tab:"directory"},"公司与资料渠道")}<a class="soft" href="${safeLink(data.repo)}/issues/new/choose" ${external}>推荐信源 ${icon("external",15)}</a></div>
    </div>
    <p class="hint">北京时间 ${data.updated.slice(0,16).replace("T"," ")} · ${healthy} / ${data.sources.filter(s=>s.status!=="paused").length} 个采集来源完整读取。暂停采集的站点仅保留资料索引。采集正常时也可能尚无符合条件的报道。</p>
    ${releaseMethod()}
    ${["行业媒体","厂商官网","公开披露"].map(kind=>`<h3 class="source-heading">${kind}</h3>
      <div class="source-grid">${data.sources.filter(s=>s.kind===kind).map(s=>`<article class="source-card panel">
        <div class="section-bar"><h3>${s.url?outLink(s.url,s.name):esc(s.name)}</h3>
          <span class="status ${esc(s.status)}">${statuses[s.status]}</span></div>
        <p>${esc(s.about)}</p>
        ${["error","partial"].includes(s.status)?`<p class="at-source-warning">${esc(healthText(s))}</p>`:""}
        <div class="source-meta">
          <span>${s.language==="zh"?"中文":"英文"} · ${s.count} 篇${s.latest?` · 最新 ${s.latest.slice(5).replace("-","/")}`:""}</span>
          ${s.count ?`<a data-source="${esc(s.id)}" href="${pathFor({source:s.id})}">查看资讯 ${icon("right",14)}</a>`:
            s.feeds[0]?outLink(s.feeds[0],"查看入口"):""}
        </div>
      </article>`).join("")}</div>`).join("")}
    <div class="panel rules" id="rules">
      <h2>收录与排序</h2>
      <h3>什么会被收录</h3>
      <p>LEDHOT 每 8 小时尝试读取公开的 RSS、新闻列表及产品目录，按标题筛选 LED 相关内容，覆盖显示、封装、照明、汽车与光互连。我们会过滤纯 OLED 新闻、活动招募和常见获奖稿。行业媒体只引用原标题和链接，少数来源仅展示编辑整理的主题和出处。条款不允许的来源已暂停，不再自动采集或从历史索引回填。显控页面的判断提示是编辑建议，不能代替设备实测。首次发现的目录变化单独标注，并不等同于官方首次发布。</p>
      <h3>如何读懂时间与热度</h3>
      <p>“变化”一行由编辑对照原文写，没写的只列标题。财报重点的数字来自公司季报，标“推断”的是编辑判断。资讯列表按最近一篇报道的日期排列，时间统一为北京时间。只有日期的来源不补写时分，报道日期可能晚于产品发布或论文发表时间。全部资讯收录近 ${data.retention} 天，专业显控回看近 ${data.control.days} 天，最多保留 1,600 篇报道。</p>
      <p>相近标题按规则归组，也可通过开源仓库补充跨语言对应关系。多源热点按近七天事件的出版方数量排序，LED在线和 LEDinside 同属集邦，只计一家。多家报道可能来自同一份新闻稿。</p>
      <p>话题图按日统计去重后的事件数，一件事可以属于多个话题。热门排序兼顾时效、出版方、厂商来源、具体参数和技术或新品属性。显控焦点结合时效、动态类别、摘要与编辑判断，优先覆盖不同公司，不给固定厂商加分。收录数量受来源覆盖影响，不能据此判断市场份额。</p>
      <h3>如何纠错与使用数据</h3>
      <p>本页显示本次读取状态。个别入口不可用时保留过往记录，大范围失败时继续提供上一版。归组、分类与翻译可能有误，厂商参数请以原始资料和实测为准。原文归各发布方所有。</p>
      <p>站内搜索在本机执行。收藏、关注、选题夹和外观设置存于浏览器。页面托管方和点开的外部网站可能依据各自政策记录访问请求。</p>
      <div class="line-buttons"><div class="quick-links">${actionLink({view:"sources",tab:"directory"},"公司与资料渠道")}<a class="soft" href="${safeLink(data.repo)}/issues/new/choose" ${external}>提交纠错 ${icon("external",14)}</a>
      <a class="soft" href="${safeLink(data.repo)}/blob/main/ledhot/editor.py" ${external}>阅读筛选规则 ${icon("external",14)}</a></div>
    </div>
  </section>`;
}
function dialog(html) {
  D.innerHTML=`${button("close","关闭","close")}${html}<div id="dialog-toast" role="status" aria-live="polite" hidden></div>`;
  if (!D.open) D.showModal();
  if($("#rss-select")) $(".rss-custom").textContent=data.site+$("#rss-select").value;
  D.scrollTop=0;
  document.body.classList.add("locked");
}
function story(e) {
  if (!e) {
    dialog(`<h2 id="dialog-title">这条资讯已不在当前索引中</h2><p>全部资讯回看 ${data.retention} 天，专业显控回看 ${data.control.days} 天。可以按公司或型号继续查目录和图谱。</p><button class="primary" data-view="home">返回首页</button>`);
    return;
  }
  dialog(`<div class="story">
    <div class="story-label">${category(e,true)}<div>${dateLines(e)}</div></div>
    <h2 id="dialog-title">${esc(e.title)}</h2>
    ${e.shift ? `<p class="shift"><b>变化</b>${esc(e.shift)}</p>` : ""}
    ${e.summary ? `<p class="story-note">${esc(e.summary)}</p>` : ""}
    <div class="story-tags">${tags(e,6)}</div>
    <div class="line-buttons">${bookmark(e,true)}${clipButton(e)}<button class="soft" data-action="copy-story" data-id="${esc(e.id)}">${icon("link",16)}复制本文链接</button></div>
    ${storyContext(e)}<div class="story-sources"><h3>相关报道 <small>${e.reports.length}</small></h3>
      ${e.reports.map(r=>`<a href="${safeLink(r.url)}" ${external} class="report">
        <div><span>${esc(sourceName(r.source))} · ${esc(sources.get(r.source)?.kind)} · ${esc(r.day)} ${esc(r.time)}</span><strong>${esc(r.title)}</strong></div>${icon("external",18)}</a>`).join("")}
      ${e.references.length ? `<h3>补充出处</h3>${e.references.map(([title,url])=>`<a class="report" href="${safeLink(url)}" ${external}>${esc(title)} ${icon("external",16)}</a>`).join("")}`:""}
    </div>
    <a href="${safeLink(data.repo)}/issues/new/choose" class="how" ${external}>反馈与纠错 ${icon("external",13)}</a>
  </div>`);
}
function openStory(id) {
  rememberPage();
  history.pushState({overlay:true,position:history.state.position},"",pathFor({...state,story:id}));
  state=route();
  document.title=titleOfPage();
  story(getStory(id));
}
function closeDialog() {
  if (D.open) D.close();
  if (state.story) {
    if (history.state?.overlay) history.back();
    else {
      state.story="";
      history.replaceState({},"",pathFor(state));
      document.title=titleOfPage();
    }
  }
}
function rssDialog() {
  dialog(`<div class="rss-dialog">
    <div class="rss-mark">${icon("rss",24)}</div>
    <h2 id="dialog-title">订阅 LEDHOT</h2>
    <p>复制下方链接，添加到你常用的 RSS 阅读器。</p>
    ${[["最新资讯","feed.xml"],["每日简报","daily.xml"]].map(([name,file])=>`<h3>${name}</h3>
      <div class="copy-row"><input readonly aria-label="${name}订阅地址" value="${esc(data.site+file)}">
      <button class="soft" data-action="copy-feed" data-file="${file}">${icon("copy",16)}复制</button></div>`).join("")}
    ${feedOptions()}
    <a class="how" href="api/v1.json" ${external}>获取 JSON 数据 ${icon("external",14)}</a>
  </div>`);
}
async function copyText(text,done) {
  try { await navigator.clipboard.writeText(text); toast(done); }
  catch {
    const field=document.createElement("textarea");
    field.value=text;
    const parent = D.open?D:document.body;
    parent.append(field); field.select();
    if (document.execCommand("copy")) { field.remove(); toast(done); }
    else { dialog('<h2 id="dialog-title">请手动复制</h2>'); D.append(field); field.select(); }
  }
}
function copyDay(short=false) {
  const day=state.day||days[0];
  const text=data.briefs[day].map((id,i)=>{
    const e=stories.get(id);
    if(short) {
      const latest=e.reports.find(r=>r.day===e.day)||e.reports[0];
      return `${i+1}. ${e.title}\n${dateOf(e)} · ${badgeOf(e)}\n${sourceName(latest.source)}  ${latest.url}`;
    }
    return [`${i+1}. ${e.title}`,`${badgeOf(e)} · ${dateOf(e)}`,e.summary,
      ...e.reports.map(r=>`${sourceName(r.source)} · ${r.day}  ${r.url}`),
      ...e.references.map(([name,url])=>`补充出处 · ${name}  ${url}`)
    ].filter(Boolean).join("\n");
  }).join("\n\n");
  return copyText(`LEDHOT 每日简报 · ${day}\n\n${text}\n\n${data.site}?view=daily&day=${day}`,"已复制本期简报");
}

function toggleSave(id) {
  const was = isSaved(id);
  if (!was && !getStory(id)) return;
  saved=was?saved.filter(e=>e.id!==id):[getStory(id),...saved];
  const persisted = memory.write("saved",saved);
  toast(!persisted ? "浏览器存储不可用，本次更改仅保留到刷新前" : was?"已取消收藏":"已保存到我的收藏");
  if (state.view==="saved") container.innerHTML=minePage();
  for (const el of all("[data-action=save]").filter(el=>el.dataset.id===id)) {
    el.setAttribute("aria-pressed", String(!was));
    el.title=was?"收藏":"取消收藏";
    el.setAttribute("aria-label",el.title);
    if (el.classList.contains("soft")) el.innerHTML=icon("bookmark")+(was?"收藏":"已收藏");
  }
}
function render() {
  searchInput.value=state.q;
  searchInput.placeholder="搜型号、版本、资讯…";
  searchInput.setAttribute("aria-label","搜索资讯、公司、技术、型号和版本");
  all("nav a").forEach(a=>{
    if(a.dataset.view===(state.view==="catalog"?"control":state.view)) a.setAttribute("aria-current","page");
    else a.removeAttribute("aria-current");
  });
  document.title=titleOfPage();
  container.innerHTML = composedPage();
  if (state.story) story(getStory(state.story));
}
function freshness() {
  const age = (Date.now() - Date.parse(data.updated)) / 3600000;
  const {late,missed} = data.cadence || {late:12,missed:18};
  const invalid = !Number.isFinite(age) || age < -1/6;
  const stale = invalid || age > late;
  const warning = invalid ? "更新时间异常，请核对设备时钟。" :
    (age > missed ? "可能已错过两次计划更新。" : "本轮更新延迟。") +
    `上次更新于 ${stamp(data.updated)}（北京时间），已超过 ${age > missed ? missed : late} 小时。`;
  $("#notice").innerHTML = data.offline || stale ? `<div class="alert">${icon("info",17)}
    ${data.offline?"离线预览，未进行本轮采集。":esc(warning)}
    <button class="text-button" data-action="reload">重新加载</button></div>` : "";
}
function slide(delta) {
  const list=slideIds();
  activeSlide=(activeSlide+delta+list.length)%list.length;
  $(".hero").outerHTML=hero();
  $(".hero [data-action="+(delta>0?"next":"prev")+"]").focus({preventScroll:true});
}
function applyFilter(patch,keepPosition=false) {
  const anchor=$("#feed"), top=anchor?.getBoundingClientRect().top;
  const focus=document.activeElement;
  let selector="";
  for (const name of ["filter","category","sort","action"]) {
    if (focus?.dataset[name] !== undefined) selector=`[data-${name}="${CSS.escape(focus.dataset[name])}"]`;
  }
  navigate(patch);
  const target=$("#feed");
  if (top != null && target) {
    const header=$(".site-header").offsetHeight+12;
    window.scrollBy(0,target.getBoundingClientRect().top - (keepPosition?top:Math.max(header,top)));
  }
  if (selector) {
    const active = $(selector);
    active?.focus({preventScroll:true});
    if (active?.hasAttribute("data-category")) active.scrollIntoView({block:"nearest",inline:"nearest"});
  }
}
function openSearch() {
  document.body.classList.add("searching");
  searchInput.focus();
  searchInput.select();
}
function endSearch() {
  document.body.classList.remove("searching");
  searchInput.blur();
}
function showResults() {
  const q = searchInput.value.trim();
  endSearch();
  const {view,company}=state;
  if(view==="home") navigate({q},{scroll:true});
  else navigate(view==="catalog"?{view,company,q}:{view:view==="atlas"?"atlas":"home",q},{fresh:true,scroll:true});
}
$("#search").addEventListener("submit",e=>{e.preventDefault();showResults();});
searchInput.addEventListener("search",()=>{if(!searchInput.value && state.q) showResults();});
window.addEventListener("popstate",event=>{
  const old={...state,story:""};
  state=route();
  if (D.open) D.close();
  if (pathFor(old)===pathFor({...state,story:""})) {
    document.title=titleOfPage();
    if (state.story) story(getStory(state.story));
    return;
  }
  const position=event.state?.position;
  count=position?.count||20;
  activeSlide=position?.activeSlide||0;
  filtersOpen=!!position?.filtersOpen;
  render();
  reopenMovements(position);
});
D.addEventListener("close",()=>{
  if (!D.open) document.body.classList.remove("locked");
});
D.addEventListener("cancel",event=>{ event.preventDefault();closeDialog(); });
D.addEventListener("click",e=>{
  if(e.target!==D) return;
  const r=D.getBoundingClientRect();
  if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom) closeDialog();
});
document.addEventListener("keydown",e=>{
  if (D.open || e.isComposing) return;
  if (e.key==="Escape" && (e.target===searchInput || document.body.classList.contains("searching"))) {
    e.preventDefault(); searchInput.value=state.q; endSearch(); return;
  }
  if (["INPUT","SELECT","TEXTAREA"].includes(e.target.tagName) || e.ctrlKey || e.metaKey || e.altKey) return;
  if (e.key==="/") {e.preventDefault();openSearch();}
  if (e.target.closest(".hero") && ["ArrowLeft","ArrowRight"].includes(e.key)) {
    e.preventDefault();slide(e.key==="ArrowLeft"?-1:1);
  }
});
document.addEventListener("change",e=>{
  const el=e.target;
  if (changeSpecial(el)) return;
  if(el.id==="period") {
    trendDays=Number(el.value); $(".trends").outerHTML=trends(); $("#period").focus({preventScroll:true});
  } else if (el.id==="date") navigate({day:el.value});
  else if(el.dataset.filter) applyFilter({[el.dataset.filter]:el.value});
});
document.addEventListener("click",e=>{
  if (e.metaKey||e.ctrlKey||e.shiftKey||e.altKey||e.button!==0) return;
  if (!e.target.closest("#search")) endSearch();
  const target=e.target.closest("a,button");
  if (!target) return;
  const a=target.dataset;
  if (handleSpecial(e,target)) return;
  if (a.story) {e.preventDefault();openStory(a.story);return;}
  if (a.view) {e.preventDefault();activeSlide=0;navigate({view:a.view},{fresh:true,scroll:true});return;}
  if (a.source || a.topic) {
    e.preventDefault(); navigate({view:"home",source:a.source||"",topic:a.topic||""},{fresh:true,scroll:true});return;
  }
  if ("category" in a) {applyFilter({category:a.category});return;}
  if ("sort" in a) {applyFilter({sort:a.sort});return;}
  if (a.remove) {applyFilter({[a.remove]:""});return;}
  if (!a.action) return;
  e.preventDefault();
  switch (a.action) {
    case "prev": slide(-1);break;
    case "next": slide(1);break;
    case "previous-day": navigate({day:days[days.indexOf(state.day||days[0])+1]});break;
    case "next-day": navigate({day:days[days.indexOf(state.day||days[0])-1]});break;
    case "copy-day": copyDay();break;
    case "copy-day-short": copyDay(true);break;
    case "copy-story": copyText(stories.has(a.id)?data.site+storyUrl(a.id):getStory(a.id).reports[0].url,"链接已复制");break;
    case "copy-feed": copyText(data.site+a.file,"订阅地址已复制");break;
    case "search": openSearch();break;
    case "rss": rssDialog();break;
    case "close": closeDialog();break;
    case "save": toggleSave(a.id);break;
    case "filter": filtersOpen=!filtersOpen;$("#feed").outerHTML=feed();$(".filter-toggle").focus({preventScroll:true});break;
    case "more": {
      const prior=count;count+=20;$("#feed").outerHTML=feed();
      all("#feed .event h3 a")[prior]?.focus({preventScroll:true});break;
    }
    case "clear": navigate({view:state.view},{fresh:true,scroll:true});break;
    case "reload": location.reload();break;
    case "theme": {
      const theme=document.documentElement.dataset.theme==="dark"?"light":"dark";
      setTheme(theme);memory.write("theme",theme);break;
    }
  }
});
window.addEventListener("storage",e=>{
  if (["ledhot.1.follow","ledhot.1.clips"].includes(e.key)) {initPro();render();}
  if(e.key==="ledhot.1.saved") {
    saved=readSaved();
    render();
  }
});
all("[data-icon]").forEach(el=>el.innerHTML=icon(el.dataset.icon,el.dataset.icon==="github"?21:19));
setTheme(memory.read("theme","light")==="dark"?"dark":"light");
initPro(); render(); freshness();
document.addEventListener("visibilitychange",()=>{if(!document.hidden)freshness();});
setInterval(freshness, 60_000);
