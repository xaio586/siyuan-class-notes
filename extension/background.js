const LOCAL='http://127.0.0.1:18768/';
const school=u=>/^https:\/\/(lms|rms-v5)\.xjtu\.edu\.cn\//.test(u||'');
const activity=u=>/^https:\/\/lms\.xjtu\.edu\.cn\/course\/\d+\/learning-activity#\/\d+$/.test(u||'');
const validMedia=u=>{try{const x=new URL(u);return x.protocol==='https:'&&x.hostname.endsWith('.xjtu.edu.cn')&&!x.username&&!x.password&&!x.port;}catch{return false;}};
let serial=Promise.resolve();
chrome.runtime.onMessage.addListener((m,s,reply)=>{serial=serial.catch(()=>{}).then(async()=>{try{reply(await handle(m,s));}catch(e){reply({error:e.message});}});return true;});
async function handle(m,s){
 const state=(await chrome.storage.session.get('state')).state||{jobs:{}};const save=()=>chrome.storage.session.set({state:{jobs:state.jobs}});
 if(school(s.url)){
  const job=state.jobs[s.tab?.id];if(!job||Date.now()-job.created>900000)return {};
  if(m.type==='context')return {mode:'media'};
  if(m.type==='capture'){for(const [route,url] of Object.entries(m.media||{}))if(['teacher','computer'].includes(route)&&validMedia(url))job.media[route]=url;await save();return {ok:true};}return {};
 }
 if(!s.url?.startsWith(LOCAL))return {};
 if(m.type==='ping')return {ok:true,version:'1.0.0'};
 if(m.type==='open'){
  if(!activity(m.source))throw Error('无效的回放入口');const tab=await chrome.tabs.create({url:m.source});state.jobs[tab.id]={owner:s.tab.id,created:Date.now(),media:{}};await save();return {ok:true};
 }
 if(m.type==='poll'){const jobs=Object.values(state.jobs).filter(j=>j.owner===s.tab.id&&Date.now()-j.created<900000).sort((a,b)=>b.created-a.created);return {ok:true,media:jobs[0]?.media||{}};}return {};
}
chrome.tabs.onRemoved.addListener(id=>{serial=serial.then(async()=>{const {state}=await chrome.storage.session.get('state');if(!state)return;delete state.jobs[id];for(const key of Object.keys(state.jobs))if(state.jobs[key].owner===id)delete state.jobs[key];await chrome.storage.session.set({state:{jobs:state.jobs}});});});
