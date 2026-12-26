"use client";
import {useEffect,useState} from "react";
import {choices, type Step} from "../lib/choices";

const main = "https://weichenhk.github.io/LEDHOT/";
export default function Page() {
  const [article,setArticle] = useState<"article"|"replacement"|"maintenance"|"">("");
  const [step,setStep] = useState(0);
  const [answers,set] = useState<Partial<Record<Step,string>>>({});
  const [status,setStatus] = useState<"ready"|"pending"|"sent"|"recorded"|"failure">("ready");
  const sequence: Step[] = article ? [article] : ["role","pain","outcome"];
  const key = sequence[step], current = choices[key];
  const done = status === "recorded" || status === "sent";
  useEffect(()=>{
    const id = new URLSearchParams(location.search).get("article");
    const review = id==="10g"?"article":id==="card"?"replacement":id==="service"?"maintenance":"";
    setArticle(review);
    try {
      if(localStorage.getItem(review ? "ledhot.feedback."+id:"ledhot.research.v1")) setStatus("recorded");
    } catch {}
  },[]);
  async function submit() {
    if(!answers[key] || status==="pending" || done) return;
    if (step<sequence.length-1) {
      setStep(step+1);
      document.querySelector("main")?.scrollIntoView({block:"start"});
      return;
    }
    setStatus("pending");
    try {
      const res = await fetch("/api/vote",{method:"POST",headers:{"content-type":"application/json"},body:JSON.stringify(answers)});
      if(!res.ok || !(await res.json() as {ok:boolean}).ok) throw Error();
      setStatus("sent");
      try{localStorage.setItem(article?"ledhot.feedback." + (article==="article"?"10g":article==="replacement"?"card":"service"):"ledhot.research.v1","1");}catch{}
    } catch { setStatus("failure"); }
  }
  return <div className="wrap">
    <header><a href={main} className="logo"><img src="/favicon.svg" alt="" width={30} height={30}/>LED<span>HOT</span></a><a href={main}>回到资讯站</a></header>
    <main>
      <section className="mast">
        <p>{article?"专栏回访":"读者选题调查"}</p>
        <h1>{article?"这篇文章帮到你了吗？":"下一篇，写你的难题。"}</h1>
        <span>{article?"一题，帮我们改进显控实务专栏。":"三个单选题，约半分钟。无需注册。"}</span>
      </section>
      {done?<section className="complete" role="status">
        <div className="ok">✓</div><h2>{status==="sent"?"谢谢，已计入选题统计。":"这个浏览器已经提交过了。"}</h2>
        <p>我们会对照实际项目中的问题和大家需要的工具来选题。</p>
        <a className="primary" href={main+"?view=control"}>看专业显控动态</a>
      </section>:<form onSubmit={e=>{e.preventDefault();void submit();}}>
        <div className="track"><span>{step+1} / {sequence.length}</span>
          {sequence.map((part,i)=><b key={part} className={i<=step?"active":""}/>)}</div>
        <fieldset disabled={status==="pending"} key={key}>
          <legend>{current.title}</legend>
          <p>{current.note}</p>
          <div className="options">{current.items.map(([id,title])=><label key={id}>
            <input type="radio" name={key} value={id} checked={answers[key]===id}
              onChange={()=>{setStatus("ready");set({...answers,[key]:id});}}/>
            <span>{title}</span></label>)}</div>
        </fieldset>
        {status==="failure"&&<p role="alert">暂时没能确认提交结果，请检查连接后重试。</p>}
        <div className="row">
          {step>0&&<button type="button" disabled={status==="pending"} onClick={()=>{setStep(step-1);setStatus("ready");}}>上一题</button>}
          <button className="primary" disabled={!answers[key]||status==="pending"}>{status==="pending"?"正在提交":step===sequence.length-1?"提交选择":"下一题"}</button>
        </div>
      </form>}
    </main>
    <footer>选项按全体和岗位分别计数，不保存逐人答卷或联系信息。累计满 5 票的选项才可公开显示该项票数。浏览器会记住已提交状态，托管服务可能记录常规访问日志。</footer>
  </div>
}
