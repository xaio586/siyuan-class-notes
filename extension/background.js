const LOCAL='http://127.0.0.1:18768/';
const school=u=>/^https:\/\/(lms|lms-new|rms-v5|class|class-rms)\.xjtu\.edu\.cn\//.test(u||'');
const online=u=>/^https:\/\/class(?:-rms)?\.xjtu\.edu\.cn\//.test(u||'');
function courseKey(url){
 const m=typeof url==='string'&&url.match(/^https:\/\/(lms|class)\.xjtu\.edu\.cn\/course\/([1-9]\d{0,14})\/learning-activity#\/[1-9]\d{0,14}$/);
 return m?(m[1]==='class'?'class:':'')+m[2]:null;
}
const activity=u=>!!courseKey(u)||/^https:\/\/lms-new\.xjtu\.edu\.cn\/[a-zA-Z-]+\/course\/\d+\/activity\/lesson\/\d+$/.test(u);
const validMedia=u=>{try{const x=new URL(u);return x.protocol==='https:'&&x.hostname.endsWith('.xjtu.edu.cn')&&!x.username&&!x.password&&!x.port;}catch{return false;}};
chrome.action?.onClicked.addListener(async()=>{
 const url=LOCAL+'batch.html';
 const [tab]=await chrome.tabs.query({url});
 if(tab){await chrome.tabs.update(tab.id,{active:true});await chrome.windows.update(tab.windowId,{focused:true})}
 else await chrome.tabs.create({url});
});
// A suspended school tab may never run injected code. Neither the health
// check nor a read-only scan should wait for or hold the job storage lock.
let serial=Promise.resolve();
chrome.runtime.onMessage.addListener((m,s,reply)=>{
 if(s.url?.startsWith(LOCAL)){
  if(m.type==='ping'){
   reply({ok:true,version:chrome.runtime.getManifest().version,batch:true,catalog:true,classCatalog:true});
   return false;
  }
  if(m.type==='catalog'){
   catalog().then(reply,()=>reply({error:'扩展已连接，暂时无法读取学校标签页，请稍后再收取。',kind:'catalog'}));
   return true;
  }
 }
 serial=serial.catch(()=>{}).then(async()=>{try{reply(await handle(m,s));}catch(e){reply({error:e.message});}});
 return true;
});

async function scanTab(tab){
 if(tab.discarded||tab.frozen)return {skipped:'sleeping'};
 let timer;
 try{
  const scan=async()=>{
   const target={tabId:tab.id};
   if(!online(tab.url))return chrome.scripting.executeScript({target:{...target,allFrames:true},world:'MAIN',files:['catalog.js']});
   const frames=await chrome.scripting.executeScript({target,world:'ISOLATED',files:['class-catalog.js']});
   const result=frames[0]?.result;
   if(result?.needsBinding){
    // A few course lists still use the older per-row Angular binding.
    try{
     const [fallback]=await chrome.scripting.executeScript({target,world:'MAIN',files:['catalog.js']});
     const known=new Map(result.replays.map(r=>[r.source,r]));
     const count=known.size;
     for(const row of fallback.result?.replays||[]){
      if(courseKey(row.source)&&online(row.source))known.set(row.source,row);
     }
     result.replays=[...known.values()];
     const d=result.diagnostic;
     d.missingEntry=Math.max(0,d.missingEntry-(known.size-count));
     d.angularMatched=fallback.result?.diagnostic?.angularMatched||0;
     d.rows=Math.max(d.rows,known.size);
    }catch{/* keep any independently matched rows */}
   }
   return frames;
  };
  const timeout=new Promise(resolve=>{timer=setTimeout(()=>resolve(null),4500)});
  const frames=await Promise.race([scan(),timeout]);
  return frames?{frames}:{skipped:'timedOut'};
 }catch{return {skipped:'failedPages'}}
 finally{clearTimeout(timer)}
}

async function catalog(){
 const open=await chrome.tabs.query({url:['https://lms.xjtu.edu.cn/*','https://class.xjtu.edu.cn/*']});
 const tabs=open.filter(t=>!t.url||/^https:\/\/(?:lms|class)\.xjtu\.edu\.cn\/(?!(?:login|auth|logout|sso)(?:[/?#]|$))/.test(t.url));
 const found=new Map(),cards=new Map(),classPages=tabs.filter(t=>online(t.url)).length;
 const diagnostic={pages:tabs.length,classPages,lmsPages:tabs.length-classPages,listFailed:0,listPartial:0,frames:0,rows:0,missingEntry:0,ambiguous:0,failedPages:0,sleeping:0,timedOut:0,angularMatched:0,angularUnavailable:0,samples:[]};
 // Scan concurrently but merge in the original order, independent of response timing.
 const scans=await Promise.all(tabs.map(scanTab));
 let accessed=0,preferredCourse=null;
 for(const [i,tab] of tabs.entries()){
  const {skipped,frames}=scans[i];
  if(skipped){diagnostic[skipped]++;continue}
  const courses=new Set();
  try{
   for(const frame of frames){
    if(!frame.result)continue;
    diagnostic.frames++;
    diagnostic.samples.push(...(frame.result.diagnostic?.samples||[]).slice(0,2));
    for(const key of ['rows','missingEntry','ambiguous','angularMatched','angularUnavailable','listFailed','listPartial'])diagnostic[key]+=frame.result.diagnostic?.[key]||0;
    if(online(tab.url))for(const card of frame.result.courses||[]){
     if(!/^class:(?:[1-9]\d{0,14}|code:[A-Z0-9._-]{3,50})$/.test(card?.key)||typeof card.name!=='string'||!card.name.trim()||card.name.length>120)continue;
     courses.add(card.key);
     cards.set(card.key,{key:card.key,name:card.name});
    }
    for(const row of frame.result.replays||[]){
     const id=courseKey(row.source);
     if(id&&online(tab.url)===online(row.source)){
      courses.add(id);found.set(row.source,{source:row.source,title:String(row.title||'').slice(0,200)});
     }
    }
   }
   if(courses.size===1&&tab.lastAccessed>accessed){
    accessed=tab.lastAccessed;preferredCourse=[...courses][0];
   }
  }catch{diagnostic.failedPages++}
 }
 return {ok:true,courses:[...cards.values()],replays:[...found.values()],diagnostic,preferredCourse,accessed};
}
async function handle(m,s){
 const state=(await chrome.storage.session.get('state')).state||{jobs:{}};const save=()=>chrome.storage.session.set({state:{jobs:state.jobs}});
 if(school(s.url)){
  const job=state.jobs[s.tab?.id];if(!job||Date.now()-job.created>900000)return {};
  if(online(job.source)!==online(s.url))return {};
  if(courseKey(s.tab?.url)&&s.tab.url!==job.source)return {};
  if(/^https:\/\/(?:class|lms)\.xjtu\.edu\.cn\/course\//.test(s.url)&&courseKey(s.url)&&s.url!==job.source)return {};
  if(m.type==='context')return {mode:'media'};
  if(m.type==='capture'){for(const [route,url] of Object.entries(m.media||{}))if(['teacher','computer'].includes(route)&&validMedia(url))job.media[route]=url;await save();return {ok:true};}return {};
 }
 if(!s.url?.startsWith(LOCAL))return {};
 if(m.type==='close'){
  for(const [id,j] of Object.entries(state.jobs))if(j.owner===s.tab.id&&j.source===m.source){delete state.jobs[id];try{await chrome.tabs.remove(Number(id));}catch{}}
  await save();return {ok:true};
 }
 if(m.type==='open'){
  if(!activity(m.source))throw Error('无效的回放入口');const tab=await chrome.tabs.create({url:m.source});state.jobs[tab.id]={owner:s.tab.id,source:m.source,created:Date.now(),media:{}};await save();return {ok:true};
 }
 if(m.type==='poll'){const jobs=Object.values(state.jobs).filter(j=>j.owner===s.tab.id&&(!m.source||j.source===m.source)&&Date.now()-j.created<900000).sort((a,b)=>b.created-a.created);return {ok:true,media:jobs[0]?.media||{}};}return {};
}
chrome.tabs.onRemoved.addListener(id=>{serial=serial.then(async()=>{const {state}=await chrome.storage.session.get('state');if(!state)return;delete state.jobs[id];for(const key of Object.keys(state.jobs))if(state.jobs[key].owner===id)delete state.jobs[key];await chrome.storage.session.set({state:{jobs:state.jobs}});});});
