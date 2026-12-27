const assert=require("node:assert/strict");
const path=require("node:path");
const fs=require("node:fs");
const {_electron}=require("../frontend/node_modules/playwright-core");
(async()=>{
  const parent=path.resolve(".local");const home=fs.mkdtempSync(path.join(parent,"desktop-smoke-"));
  const app=await _electron.launch({executablePath:path.resolve(process.argv[2]),env:{...process.env,DATALENS_TEST_HOME:home},timeout:90000});
  try{
    const page=await app.firstWindow();
    page.setDefaultTimeout(25000);console.log("Window opened",page.url());const errors=[];page.on("console",m=>{if(m.type()==="error")console.log(m.text())});
    page.on("pageerror",e=>errors.push(e.message));
    await page.getByRole("heading",{name:"Workspace overview"}).waitFor();
    await page.locator(".js-plotly-plot").first().waitFor();
    await page.getByRole("button",{name:"Reports",exact:true}).click();
    await page.getByRole("button",{name:"Generate report"}).click();
    await page.locator(".paper").getByRole("heading",{name:"Dataset analysis"}).waitFor();
    const pdf=await app.evaluate(async({BrowserWindow})=>(await BrowserWindow.getAllWindows()[0].webContents.printToPDF({preferCSSPageSize:true})).length);
    assert(pdf>10000);
    await page.getByRole("button",{name:"Export report"}).waitFor();
    const target=path.join(home,"review.html");
    await app.evaluate(({session},dest)=>{
      session.defaultSession.once("will-download",(_event,item)=>item.setSavePath(dest));
    },target);
    await page.getByRole("button",{name:"Export report"}).click();
    for(let i=0;i<100&&!fs.existsSync(target);i++){
      await new Promise(resolve=>setTimeout(resolve,100));
    }
    assert(fs.readFileSync(target,"utf8").includes("Dataset overview"));
    const prep=await page.evaluate(async()=>{
      const [m]=await (await fetch("/api/datasets")).json();
      const base="/api/datasets/"+m.id;
      const send=async(url,data)=>{const r=await fetch(base+url,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(data)});if(!r.ok)throw Error(await r.text());return r.json()};
      const chart={type:"Histogram",x:"",title:"Observed distribution"};
      chart.x=(await (await fetch(base)).json()).fields.find(f=>f.type==="Numerical").name;
      const saved=await send("/studio/charts",chart);
      const board=await send("/studio/boards",{name:"Offline review",widgets:[{chart}]});
      const operation={tool:"Duplicates",method:"first",columns:[chart.x]};
      await send("/cleaning/preview",{revision:0,operation});
      await send("/cleaning/apply",{revision:0,operation,confirmed:true});
      await send("/cleaning/save",{revision:1,name:"Smoke version"});
      const report=await send("/reports",{date:"2026-01-01",title:"Chart report",charts:[saved.id]});
      return [board.id,report.id];
    });
    assert(prep.every(Boolean));
    await page.getByRole("button",{name:"Datasets",exact:false}).first().click();
    await page.getByRole("button",{name:"Reports",exact:true}).click();
    await page.getByLabel("Saved reports").selectOption(prep[1]);
    await page.locator("figure img").waitFor({timeout:60000});
    await page.getByRole("button",{name:"Settings",exact:true}).click();
    await page.getByText("About DataLens",{exact:true}).waitFor();
    assert.deepEqual(errors,[]);
    console.log("Installed window, charts, report preview, PDF, cleaning, version save, dashboard creation, saved chart rendering and Settings passed.");
  }finally{await app.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
