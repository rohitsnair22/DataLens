const {app,BrowserWindow,dialog,Menu,session} = require("electron");
const {spawn} = require("node:child_process");
const {randomBytes} = require("node:crypto");
const {createInterface} = require("node:readline");
const fs = require("node:fs");
const path = require("node:path");
const {setTimeout:delay} = require("node:timers/promises");

app.setName("DataLens");
if(process.env.DATALENS_TEST_HOME) app.setPath("userData",path.resolve(process.env.DATALENS_TEST_HOME));
let worker, win, closing=false;
if(!app.requestSingleInstanceLock()) app.quit();
else {
  app.on("second-instance",()=>{if(win){win.restore();win.focus()}});
  app.whenReady().then(start).catch(e=>{dialog.showErrorBox("DataLens startup failed",e.message);app.quit()});
}
async function start(){
  const home=app.getPath("userData");
  const data=path.join(home,"workspace");
  fs.mkdirSync(data,{recursive:true});
  const log=path.join(home,"backend.log");
  if(fs.existsSync(log)&&fs.statSync(log).size>1000000)fs.renameSync(log,log+".old");
  const secret=randomBytes(32).toString("hex");
  const root=app.isPackaged?path.join(process.resourcesPath,"backend"):path.join(__dirname,"../.local/backend/datalens-service");
  worker=spawn(path.join(root,"datalens-service"+(process.platform==="win32"?".exe":"")),[],{windowsHide:true,stdio:["pipe","pipe","pipe"],env:{...process.env,DATALENS_SESSION:secret,DATALENS_DATA_DIR:data}});
  const lines=createInterface({input:worker.stdout});
  const ready=new Promise((resolve,reject)=>{
    const clock=setTimeout(()=>reject(Error("The analysis service timed out. See "+log)),90000);
    worker.once("error",e=>{clearTimeout(clock);reject(e)});
    worker.once("exit",()=>{clearTimeout(clock);reject(Error("The analysis service stopped. See "+log))});
    lines.once("line",line=>{clearTimeout(clock);const port=Number(line);if(Number.isInteger(port)&&port>0&&port<65536)resolve("http://127.0.0.1:"+port);else reject(Error("Invalid service address."))});
  });
  worker.stderr.on("data",chunk=>fs.appendFileSync(log,chunk));
  worker.stdin.on("error",()=>{});
  worker.on("exit",()=>{if(!closing&&win){dialog.showErrorBox("DataLens service stopped","Restart DataLens. Details are in "+log);app.quit()}});
  const origin=await ready;
  let healthy=false;
  for(let i=0;i<300;i++){
    if(worker.exitCode!==null)break;
    try{healthy=(await fetch(origin+"/api/health",{headers:{"x-datalens-session":secret},signal:AbortSignal.timeout(1000)})).ok}catch{}
    if(healthy)break;
    await delay(100);
  }
  if(!healthy)throw Error("The workspace could not open. See "+log);
  const ses=session.defaultSession;
  ses.setPermissionRequestHandler((_wc,_perm,answer)=>answer(false));
  ses.webRequest.onBeforeRequest((d,cb)=>cb({cancel:/^(https?|wss?):/.test(d.url)&&new URL(d.url).origin!==origin}));
  ses.webRequest.onBeforeSendHeaders((d,cb)=>{if(new URL(d.url).origin===origin)d.requestHeaders["X-DataLens-Session"]=secret;cb({requestHeaders:d.requestHeaders})});
  win=new BrowserWindow({width:1400,height:900,minWidth:700,minHeight:480,show:false,backgroundColor:"#171d18",webPreferences:{contextIsolation:true,sandbox:true,nodeIntegration:false,webviewTag:false}});
  win.webContents.setWindowOpenHandler(()=>({action:"deny"}));
  win.webContents.on("will-navigate",(e,url)=>{if(url!==origin+"/")e.preventDefault()});
  Menu.setApplicationMenu(Menu.buildFromTemplate([{label:"DataLens",submenu:[{label:"About DataLens",click:()=>dialog.showMessageBox(win,{message:"DataLens "+app.getVersion(),detail:"Turn Data Into Intelligence.\nRohit S Nair · MIT License"})},{label:"Restart",click:()=>{app.relaunch();app.quit()}},{role:"quit"}]},{role:"editMenu"},{label:"View",submenu:[{role:"togglefullscreen"},{role:"resetZoom"},{role:"zoomIn"},{role:"zoomOut"}]}]));
  await win.loadURL(origin+"/"); win.show();
}
app.on("window-all-closed",()=>app.quit());
app.on("before-quit",e=>{
  if(closing||!worker||worker.exitCode!==null)return;
  closing=true;e.preventDefault();
  worker.once("close",()=>app.quit());
  worker.stdin.end();
  setTimeout(()=>{if(worker.exitCode===null)worker.kill()},10000).unref();
});
