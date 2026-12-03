(()=>{
const foot=document.querySelector('.video-foot');if(!foot||document.getElementById('retry-video'))return;
const b=document.createElement('button');b.id='retry-video';b.textContent='更新视频';foot.append(b);const status=document.getElementById('status');
function ext(action,source){return new Promise((resolve,reject)=>{const id=crypto.randomUUID();const timer=setTimeout(()=>{window.removeEventListener('message',receive);reject(Error('未连接扩展，请在 Chrome / Edge 安装思源课堂回放连接后刷新页面。'));},4000);function receive(e){if(e.source===window&&e.origin===location.origin&&e.data?.type==='siyuan-result'&&e.data.id===id){clearTimeout(timer);window.removeEventListener('message',receive);e.data.error?reject(Error(e.data.error)):resolve(e.data);}}window.addEventListener('message',receive);window.postMessage({type:'siyuan-connect',id,action,source},location.origin);});}
b.onclick=async()=>{
const source=foot.querySelector('a').href,lesson=source.split('/').pop();
if(location.origin!=='http://127.0.0.1:18768'){status.textContent='请先启动课堂连接服务，然后打开连接版页面：';const a=document.createElement('a');a.href='http://127.0.0.1:18768/'+lesson+'/index.html';a.textContent='打开连接版';status.append(a);return;}
b.disabled=true;
try{
await ext('ping');const active=[...document.querySelectorAll('video')].find(v=>getComputedStyle(v).display!=='none'),playing=active&&!active.paused;
const times=Object.fromEntries([...document.querySelectorAll('video')].map(v=>[v.id,v.readyState>0?v.currentTime:(typeof position!=='undefined'?Math.max(0,position-(v.id==='computer'&&typeof DATA!=='undefined'?DATA.offset:0)):0)]));
await ext('open',source);status.textContent='请在新标签页登录并等待回放加载，本页会自动更新。';
const token=(await(await fetch('/api/session')).json()).token,applied=new Set(),deadline=Date.now()+180000;
while(Date.now()<deadline){
await new Promise(r=>setTimeout(r,1500));const result=await ext('poll'),fresh=Object.fromEntries(Object.entries(result.media||{}).filter(([id])=>!applied.has(id)));
if(Object.keys(fresh).length){const r=await fetch('/api/media',{method:'POST',headers:{'Content-Type':'application/json','X-Session':token},body:JSON.stringify({lesson,media:fresh})});if(!r.ok)throw Error('本机服务未接受视频源');
for(const id of Object.keys(fresh)){const v=document.getElementById(id);if(!v)continue;applied.add(id);v.addEventListener('loadedmetadata',()=>{v.currentTime=Math.min(times[id],v.duration);if(v===active){status.textContent='视频已更新，已恢复播放位置';if(playing)v.play().catch(()=>{});}},{once:true});v.src='/media/'+lesson+'/'+id;v.load();}}
if(applied.size===2||(typeof DATA!=='undefined'&&DATA.has_computer===false&&applied.has('teacher')))break;
}
if(!applied.has(active.id))throw Error('未取得当前路视频。请确认原回放已加载；若仍失败，此播放器尚需适配。');
}catch(e){status.textContent=e.message;}finally{b.disabled=false;}
};
document.querySelectorAll('video').forEach(v=>v.addEventListener('error',()=>{status.textContent='加载失败，请点击更新视频重新连接原回放。';}));
})();
