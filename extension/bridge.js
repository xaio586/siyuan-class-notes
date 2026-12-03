window.addEventListener('message',async e=>{
 if(e.source!==window||e.origin!==location.origin||e.data?.type!=='siyuan-connect')return;
 const id=e.data.id;
 try {const result=await chrome.runtime.sendMessage({type:e.data.action,source:e.data.source});window.postMessage({type:'siyuan-result',id,...result},location.origin);}catch{window.postMessage({type:'siyuan-result',id,error:'浏览器连接已断开，请刷新页面。'},location.origin);}
});
