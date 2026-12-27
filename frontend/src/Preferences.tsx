import { useState } from "react";
import { api, bytes } from "./model";
import { post } from "./studioModel";

export type Prefs = {theme: string; preview: number; rows: number; jobs: number; export: string};
export type SettingsInfo = {preferences: Prefs; directory: string; version: string};
export default function Preferences({info,onSave,limit}:{info:SettingsInfo;onSave:(value:SettingsInfo)=>void;limit:number}){
  const [p,set]=useState(info.preferences),[msg,notify]=useState(""),[busy,working]=useState(false);
  function edit<K extends keyof Prefs>(key:K,value:Prefs[K]){set({...p,[key]:value});notify("")}
  async function save(reset=false){
    if(reset && !window.confirm("Reset workspace preferences to their defaults?"))return;
    working(true);try{const saved=await api<SettingsInfo>("/settings"+(reset?"/reset":""),post(reset?{}:p));onSave(saved);set(saved.preferences);notify("Preferences saved.")}catch(e){notify((e as Error).message)}finally{working(false)}
  }
  return <section className="panel settings"><h2>Workspace preferences</h2>
    <label>Theme<select value={p.theme} onChange={e=>edit("theme",e.target.value)}><option value="dark">Dark</option><option value="light">Light</option></select></label>
    <label>Default preview rows<select value={p.preview} onChange={e=>edit("preview",+e.target.value)}>{[10,25,50,100].map(n=><option key={n}>{n}</option>)}</select></label>
    <label>Default report format<select value={p.export} onChange={e=>edit("export",e.target.value)}>{["html","pdf","csv","xlsx","json"].map(f=><option key={f} value={f}>{f.toUpperCase()}</option>)}</select></label>
    <label>Maximum training rows<input type="number" min={20} max={100000} value={p.rows} onChange={e=>edit("rows",+e.target.value)}/></label>
    <label>Concurrent training jobs<select value={p.jobs} onChange={e=>edit("jobs",+e.target.value)}>{[1,2,3,4].map(n=><option key={n}>{n}</option>)}</select></label>
    <button className="primary" disabled={busy} onClick={()=>save()}>Save preferences</button><button disabled={busy} onClick={()=>save(true)}>Reset preferences</button><p role="status">{msg}</p>
    <h2>Local storage</h2><p>{info.directory}</p><p>Upload limit · {bytes(limit)}</p><a href="/api/settings/backup" download>Back up workspace</a>
    <h2>About DataLens</h2><img src="/mark.svg" alt="" width="40"/><p>DataLens {info.version} · Turn Data Into Intelligence.</p><p>Free, offline analytics and machine learning by Rohit S Nair. DataLens source is MIT licensed.</p></section>
}
