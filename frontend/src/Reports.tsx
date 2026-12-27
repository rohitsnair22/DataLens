import { useEffect, useRef, useState } from "react";
import { api } from "./model";
import { file, palette, post, type Chart, type Figure } from "./studioModel";
import { loadPlotly } from "./StudioPlot";
import "./reports.css";

type Library = { saved: { id: string; title: string; date: string }[]; sections: string[]; charts: Record<string,string> };
type Snapshot = { id: string; title: string; author: string; description: string; date: string; dataset: string; tables: Record<string,Record<string,unknown>[]>; figures: {title:string;figure:Figure;chart:Chart}[] };
const value = (v: unknown) => v == null ? "—" : typeof v === "object" ? JSON.stringify(v) : typeof v === "number" ? v.toLocaleString(undefined,{maximumSignificantDigits:7}) : String(v);
const reportStyle = `body,.paper{font:14px system-ui,sans-serif;color:#20322c;background:white}.paper{padding:28px;max-width:1100px;margin:auto}.paper h1{font-size:30px}.paper h2{font-size:17px;margin-top:26px;color:#224c3a}.paper table{width:100%;border-collapse:collapse;font-size:12px}.paper th,.paper td{text-align:left;vertical-align:top;padding:6px;border-bottom:1px solid #cddbd2;overflow-wrap:anywhere;max-width:250px}.paper th{background:#edf5ed;color:#213b2a}.paper img{max-width:100%}.paper .wordmark{display:flex;align-items:center;gap:8px;font-weight:750}.paper .wordmark img{width:28px}.paper tr,.paper figure{break-inside:avoid}@page{size:landscape;margin:15mm;@bottom-right{content:"DataLens  ·  " counter(page) " / " counter(pages)}}`;
const mark = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 40 40"><rect width="40" height="40" rx="10" fill="#c7f591"/><g fill="#20321d"><rect x="8" y="21" width="6" height="11" rx="1.5"/><rect x="17" y="14" width="6" height="18" rx="1.5"/><rect x="26" y="8" width="6" height="24" rx="1.5"/></g></svg>';

export default function Reports({id, initialFormat}:{id:string;initialFormat:string}) {
  const base="/datasets/"+id+"/reports";
  const [lib,library]=useState<Library>(), [report,show]=useState<Snapshot>(), [title,setTitle]=useState("Dataset analysis"), [author,setAuthor]=useState(""), [desc,describe]=useState(""), [date,setDate]=useState(new Date().toLocaleDateString("en-CA")), [sections,include]=useState<string[]>([]), [charts,select]=useState<string[]>([]), [error,fail]=useState(""), [busy,working]=useState(false), [format,choose]=useState(initialFormat), [images,draw]=useState<string[]>([]);
  const paper=useRef<HTMLElement>(null);
  useEffect(()=>{let live=true;api<Library>(base).then(l=>{if(live){library(l);include(l.sections)}}).catch(e=>live&&fail(e.message));return ()=>{live=false}},[base]);
  useEffect(()=>{
    let live=true;
    draw([]);
    async function render() {
      if (!report?.figures.length) return;
      const engine=await loadPlotly();
      const result:string[]=[];
      for(const item of report.figures){
        if(!live)return;
        const node=document.createElement("div");
        node.className="reportCanvas"; document.body.append(node);
        try {
          await engine.react(node,structuredClone(item.figure.traces),{...item.figure.layout,width:980,height:460,colorway:palette[item.chart.style.palette],xaxis:{...item.figure.layout.xaxis as object,title:{text:item.chart.style.xlabel || item.chart.x}},yaxis:{...item.figure.layout.yaxis as object,title:{text:item.chart.style.ylabel || item.chart.y}}},{staticPlot:true});
          result.push(await engine.toImage(node,{format:"png",width:980,height:460}));
        } finally {engine.purge(node);node.remove()}
      }
      if(live)draw(result);
    }
    render().catch(e=>live&&fail(e.message));return ()=>{live=false}
  },[report]);
  function toggle(items:string[],v:string){return items.includes(v)?items.filter(x=>x!==v):[...items,v]}
  async function run(fn:()=>Promise<void>){working(true);fail("");try{await fn()}catch(e){fail((e as Error).message)}finally{working(false)}}
  async function generate(){
    const r=await api<Snapshot>(base,post({title,author,description:desc,date,sections,charts}));show(r);library(await api<Library>(base));
  }
  async function download(){
    if(!report||!paper.current)return;
    if(format==="pdf"){window.print();return}
    if(format==="html"){
      const doc=document.implementation.createHTMLDocument(report.title);
      const style=doc.createElement("style");style.textContent=reportStyle;doc.head.append(style);
      doc.body.append(paper.current.cloneNode(true));file("DataLens-report.html",new Blob(["<!doctype html>"+doc.documentElement.outerHTML],{type:"text/html"}));return
    }
    const r=await fetch("/api"+base+"/"+report.id+"/export/"+format);if(!r.ok)throw Error("Report export failed.");file("DataLens-report."+format,await r.blob());
  }
  return <div className="reportWorkspace"><style>{reportStyle.replace("body,.paper",".paper")}</style>
    <section className="panel reportForm"><h2>Report builder</h2>
    <div className="reportFields"><label>Report title<input value={title} maxLength={180} onChange={e=>setTitle(e.target.value)}/></label><label>Author<input value={author} maxLength={160} onChange={e=>setAuthor(e.target.value)}/></label><label>Report date<input type="date" value={date} onChange={e=>setDate(e.target.value)}/></label></div>
    <label>Description<textarea value={desc} maxLength={1500} onChange={e=>describe(e.target.value)}/></label>
    <fieldset><legend>Sections</legend>{lib?.sections.map(s=><label key={s}><input type="checkbox" checked={sections.includes(s)} onChange={()=>include(toggle(sections,s))}/>{s}</label>)}</fieldset>
    {!!Object.keys(lib?.charts||{}).length&&<fieldset><legend>Saved charts and dashboard widgets</legend>{Object.entries(lib!.charts).map(([key,label])=><label key={key}><input type="checkbox" checked={charts.includes(key)} onChange={()=>select(toggle(charts,key))}/>{label}</label>)}</fieldset>}
    <button className="primary" disabled={busy||!lib||!title.trim()||!date||!sections.length&&!charts.length} onClick={()=>run(generate)}>Generate report</button>
    {!!lib?.saved.length&&<label>Saved reports<select value={report?.id||""} disabled={busy} onChange={e=>run(async()=>show(await api<Snapshot>(base+"/"+e.target.value)))}><option disabled value="">Select a report</option>{lib.saved.map(r=><option key={r.id} value={r.id}>{r.title} · {r.date}</option>)}</select></label>}
    </section>{error&&<p role="alert">{error}</p>}
    {report&&<><section className="reportActions"><label>Export format <select value={format} onChange={e=>choose(e.target.value)}>{["pdf","html","xlsx","csv","json"].map(f=><option key={f} value={f}>{f.toUpperCase()}</option>)}</select></label><button className="primary" disabled={busy||images.length!==report.figures.length} onClick={()=>run(download)}>{format==="pdf"?"Print / Save PDF":"Export report"}</button></section>
    <article className="paper" ref={paper}><div className="wordmark"><img alt="" src={"data:image/svg+xml,"+encodeURIComponent(mark)}/>DataLens</div><small>Turn Data Into Intelligence.</small><h1>{report.title}</h1><p>{[report.dataset,report.date,report.author].filter(Boolean).join(" · ")}</p><p>{report.description}</p>
    {Object.entries(report.tables).map(([name,rows])=>{const cols=[...new Set(rows.flatMap(Object.keys))];return <section key={name}><h2>{name}</h2>{rows.length?<div className="reportTable"><table><thead><tr>{cols.map(c=><th key={c}>{c}</th>)}</tr></thead><tbody>{rows.map((row,i)=><tr key={i}>{cols.map(c=><td key={c}>{value(row[c])}</td>)}</tr>)}</tbody></table></div>:<p>No entries for this dataset version.</p>}</section>})}
    {report.figures.map((f,i)=><figure key={i}><h2>{f.title}</h2>{images[i]?<img alt={f.title} src={images[i]}/>:<p>Rendering chart…</p>}<figcaption>{f.figure.matched} of {f.figure.total} records · {f.figure.notes.join(" ")}</figcaption></figure>)}</article></>}</div>
}
