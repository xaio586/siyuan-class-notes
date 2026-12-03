let busy=false;
function routeOf(v){
 const text=[v.currentSrc,v.src,v.id,v.className,v.getAttribute('aria-label'),v.getAttribute('title')].join(' ').toLowerCase();
 if(/instructor|teacher|老师路|教师路/.test(text))return 'teacher';
 if(/encoder|computer|电脑路|课件路/.test(text))return 'computer';
 return null;
}
setInterval(async()=>{if(busy)return;busy=true;try{
 const ctx=await chrome.runtime.sendMessage({type:'context'});if(!ctx?.mode)return;
 const media={},candidates=[];
 for(const v of document.querySelectorAll('video')){const url=v.currentSrc||v.src;if(!url?.startsWith('https://'))continue;let route=routeOf(v);if(route)media[route]=url;candidates.push({url,route,label:v.getAttribute('aria-label')||v.title||v.id||'未识别路',duration:Number.isFinite(v.duration)?v.duration:null});}
 if(candidates.length)await chrome.runtime.sendMessage({type:'capture',media,candidates});

}catch{}finally{busy=false;}},1800);
