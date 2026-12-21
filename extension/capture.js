let busy=false;
function routeOf(v){
 try{
  const src=new URL(v.currentSrc||v.src);
  if(src.hostname==='review-class.xjtu.edu.cn'){
   const track=src.pathname.match(/\/([02])-[^/]*\.mp4$/i)?.[1];
   if(track)return track==='0'?'teacher':'computer';
  }
 }catch{}
 const text=[v.currentSrc,v.src,v.id,v.className,v.getAttribute('aria-label'),v.getAttribute('title')].join(' ').toLowerCase();
 if(/instructor|teacher|老师路|教师路|教师画面|老师画面/.test(text))return 'teacher';
 if(/encoder|computer|电脑路|课件路|课件画面|电脑画面/.test(text))return 'computer';
 return null;
}
setInterval(async()=>{if(busy)return;busy=true;try{
 const ctx=await chrome.runtime.sendMessage({type:'context'});if(!ctx?.mode)return;
 const media={},candidates=[];
 for(const v of document.querySelectorAll('video')){const url=v.currentSrc||v.src;if(!url?.startsWith('https://'))continue;let route=routeOf(v);if(route)media[route]=url;candidates.push({url,route,label:v.getAttribute('aria-label')||v.title||v.id||'未识别路',duration:Number.isFinite(v.duration)?v.duration:null});}
 if(candidates.length)await chrome.runtime.sendMessage({type:'capture',media,candidates});

}catch{}finally{busy=false;}},1800);

// Read only replay rows with duration evidence; never infer recordings from notices.
chrome.runtime.onMessage.addListener((message,sender,reply)=>{
 if(message.type!=='scan-replays'||location.hostname!=='lms.xjtu.edu.cn')return;
 const found=new Map();
 for(const a of document.querySelectorAll('a[href]')){
  let u;try{u=new URL(a.getAttribute('href'),location.href)}catch{continue}
  if(u.origin!=='https://lms.xjtu.edu.cn'||!/^\/course\/\d+\/learning-activity$/.test(u.pathname)||!/^#\/\d+$/.test(u.hash))continue;
  let node=a,row=null;
  for(let depth=0;node&&depth<7;depth++,node=node.parentElement){
   const text=node.innerText||'';
   if(text.length>1800)break;
   if(/影片[长長]度\s*[:：]?\s*\d{1,2}:\d{2}:\d{2}/.test(text)&&/课程时间|課程時間|开始时间/.test(text)){row=node;break}
  }
  if(!row||/提交截止|待提交|作业|测验|通知/.test(row.innerText))continue;
  const source=u.origin+u.pathname+u.hash;
  found.set(source,{source,title:(a.innerText||row.innerText.split('\n')[0]).trim().slice(0,200)});
 }
 reply({replays:[...found.values()]});
});
