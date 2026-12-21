// Read visible recording rows and their Angular activity IDs; no clicks or credentials.
(()=>{
 const result={replays:[],diagnostic:{rows:0,missingEntry:0,ambiguous:0,angularMatched:0,angularUnavailable:0,samples:[]}};
 const course=location.pathname.match(/\/course\/(\d+)/)?.[1];
 const origin=location.hostname==='class.xjtu.edu.cn'?'https://class.xjtu.edu.cn':'https://lms.xjtu.edu.cn';
 const found=new Map();
 const evidence=t=>/(?:影片[长長]度|视频时长|錄影長度|录播时长)\s*[:：]?\s*\d{1,2}:\d{2}(?::\d{2})?/.test(t)&&/课程时间|課程時間|开始时间|授课时间/.test(t);
 function canonical(raw){try{const u=new URL(raw,location.href);if(u.origin===origin&&/^\/course\/\d+\/learning-activity\/?$/.test(u.pathname)&&/^#\/\d+$/.test(u.hash))return u.origin+u.pathname.replace(/\/$/,'')+u.hash;}catch{}return null}
 const candidates=[...document.querySelectorAll('body *')].filter(el=>evidence(el.innerText||'')&&(el.innerText||'').length<2200);
 const rows=candidates.filter(el=>![...el.children].some(child=>evidence(child.innerText||'')));
 for(const leaf of rows){
  let row=leaf;
  const activityRow=leaf.closest?.('.learning-activity.list-item');
  for(let n=0;n<3&&row.parentElement&&row!==activityRow;n++){
   const parent=row.parentElement;
   if((parent.innerText||'').length>2200||rows.some(other=>other!==leaf&&parent.contains(other)))break;
   row=parent;
  }
  const text=row.innerText||'';if(/待提交|提交截止|作业|测验|通知/.test(text))continue;
  result.diagnostic.rows++;
  if(location.hostname!=='class.xjtu.edu.cn'&&result.diagnostic.samples.length<2){
   const describe=el=>({tag:el.tagName,attributes:[...(el.attributes||[])].map(a=>{
    let value='[omitted]';
    if(/^(class|role|ng-click|v-on:click|@click|onclick|ui-sref|ng-repeat|data-activity-id|data-learning-activity-id|data-lesson-id)$/.test(a.name))value=a.value.replace(/https?:[^\s"']+/g,'[url]').replace(/(["']).*?\1/g,'[string]').slice(0,240);
    return {name:a.name,value};
   })});
   const parents=[];let parent=row.parentElement;for(let n=0;parent&&n<4;n++,parent=parent.parentElement)parents.push(describe(parent));
   result.diagnostic.samples.push({nodes:[row,...row.querySelectorAll('*')].slice(0,70).map(describe),parents});
  }
  const sources=new Set();
  // The observed legacy page binds each .learning-activity row to activity.
  // Read only that row's activity.id, never evaluate ng-click or enumerate scopes.
  const container=row.closest?.('.learning-activity.list-item');
  if(container&&course&&/^activity\s+in\s+activities\b/.test(container.getAttribute('ng-repeat')||'')&&container.querySelector?.('[ng-click^="openActivity(activity"]')){
   let activityId=null;
   try{
    const wrapped=typeof window!=='undefined'&&window.angular?.element(container);
    const scope=wrapped?.scope?.();
    const value=scope?.activity?.id;
    if((typeof value==='number'&&Number.isSafeInteger(value)&&value>0)||(typeof value==='string'&&/^[1-9]\d*$/.test(value)))activityId=String(value);
   }catch{}
   if(activityId){sources.add(origin+'/course/'+course+'/learning-activity#/'+activityId);result.diagnostic.angularMatched++;}
   else result.diagnostic.angularUnavailable++;
  }

  for(const el of [row,...row.querySelectorAll('*')]){
   for(const attr of ['href','data-href','data-url','ng-href']){const source=canonical(el.getAttribute(attr));if(source)sources.add(source)}
   // Only explicitly named activity identifiers, never arbitrary DOM IDs.
   for(const attr of ['data-activity-id','data-learning-activity-id']){const id=el.getAttribute(attr);if(course&&/^\d+$/.test(id||''))sources.add(origin+'/course/'+course+'/learning-activity#/'+id)}
  }
  if(sources.size!==1){result.diagnostic[sources.size?'ambiguous':'missingEntry']++;continue}
  const source=[...sources][0];found.set(source,{source,title:text.split('\n').map(x=>x.trim()).find(Boolean)?.slice(0,200)||'课堂回放'});
 }
 result.replays=[...found.values()];return result;
})()
