// Runs in an isolated world on the user's open online learning tab. Never
// visit other courses, start players, read authentication fields or return raw HTML.
(async()=>{
 const origin='https://class.xjtu.edu.cn';
 if(location.origin!==origin||/^\/(?:auth|login|logout|sso)(?:\/|$)/i.test(location.pathname))return null;
 const stats={rows:0,missingEntry:0,ambiguous:0,listFailed:0,listPartial:0};
 const courses=new Map(),replays=new Map();
 const key='[1-9][0-9]{0,14}',number=new RegExp('^'+key+'$');
 const here=location.pathname.match(new RegExp('^/course/('+key+')(?:/|$)'))?.[1];
 const lessonPage=!!here&&/^\/course\/\d+\/lesson\/?$/.test(location.pathname);
 const urlFor=(course,id)=>origin+'/course/'+course+'/learning-activity#/'+id;
 const asUrl=raw=>{
  if(!raw||!raw.trim())return;
  try{
   const u=new URL(raw,location.href);
   if(u.origin===origin&&!u.username&&!u.password)return u;
  }catch{}
 };
 const text=node=>(node?.innerText||'').trim();
 const clean=s=>String(s||'').replace(/\s+/g,' ').trim();
 const skip=/作业|通知|测验|考试截止|待提交|问卷|提交截止|待办|尚未开始|直播中|未开播|暂无回放|未生成回放/;
 const stamp=/\d{4}[-/.年]\d{1,2}[-/.月]\d{1,2}日?\s+\d{1,2}:\d{2}/;
 function course(id,name){
  name=clean(name);
  if(!(number.test(id)||/^code:[A-Z0-9._-]{3,50}$/.test(id))||!name||name.length>120||skip.test(name)||stamp.test(name)
    ||/^(?:我的课程|课程|课程首页|课程详情|课程列表|进入课程|查看课程|录播教材|首页|课程回放|教学活动|更多|在线学习平台|学习活动|课程学习|查看详情|学习进度|课件|章节|作业|资料|公告|课程信息|课程大纲)$/.test(name)
    ||/https?:\/\/|(?:token|ticket|signature)=/i.test(name))return;
  courses.set(id,{key:'class:'+id,name});
 }
 const cardTitle='[data-course-name],.course-name,.course-title,.course-card-title,.course-item-title,[class*="courseName"],[class*="courseTitle"]';
 const cardBox='.course-card,.course-item,.course-box,[data-course-id],[class*="course-card"],[class*="course-item"]';
 const nameOf=node=>node?.getAttribute('data-course-name')||node?.getAttribute('title')||text(node).split('\n')[0];
 // Record visible dashboard cards independently of lessons. Do not turn course
 // links, recommendations, or task feeds into playable queue entries.
 for(const el of document.querySelectorAll('a[href*="/course/"],[data-course-id]')){
  if(!el.getClientRects().length||el.closest('nav,.todos,.todo-list,.notification,.announcement,.activity-summary,.recommended-courses,[hidden],[aria-hidden="true"]'))continue;
  const u=asUrl(el.getAttribute('href'));
  const id=u?.pathname.match(/^\/course\/([1-9]\d{0,14})(?:\/(?:lesson|content|home|overview|activities|learning-activity))?\/?$/)?.[1]
    ||(!el.hasAttribute('href')&&el.getAttribute('data-course-id'));
  if(!id||!number.test(id)||u?.hash.match(/^#\/\d+/))continue;
  const box=el.closest(cardBox)||el;
  if(skip.test(text(box)))continue;
  const title=box.querySelector(cardTitle);
  if(here&&!title&&box===el)continue;
  const name=nameOf(title)||box.getAttribute('data-course-name')||nameOf(el);
  course(id,name);
 }
 // The "我的课程" table can render a button instead of a link. A teaching
 // code identifies the card but is NOT the numeric ID of a page or video.
 if(!here){
  const walker=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);
  const label=/课程代[码碼]\s*[:：]?\s*([A-Za-z0-9._-]{3,50})/;
  for(let node;node=walker.nextNode();){
   if(!/课程代[码碼]/.test(node.data))continue;
   let box=node.parentElement;
   if(!box.getClientRects().length||box.closest('nav,header,script,style,[hidden],[aria-hidden="true"]'))continue;
   for(let i=0;box&&i<7&&box!==document.body;i++,box=box.parentElement){
    const body=text(box),match=body.match(label);
    if(body.length>1000||(body.match(/课程代[码碼]/g)||[]).length>1)break;
    if(!match||!/开课|授课教师|必选修别|第\s*\d+\s*学期/.test(body))continue;
    const prefix=body.slice(0,match.index).trim().split('\n').map(clean).filter(Boolean);
    const name=nameOf(box.querySelector(cardTitle))||prefix.filter(x=>!/^更多$|学期$/.test(x)).at(-1);
    if(!name)continue;
    const linked=new Set();
    for(const item of [box,...box.querySelectorAll('a[href],[data-course-id],[data-href]')]){
     const u=asUrl(item.getAttribute('href')||item.getAttribute('data-href'));
     const id=u?.pathname.match(/^\/course\/(\d+)(?:\/|$)/)?.[1]||item.getAttribute('data-course-id');
     if(number.test(id))linked.add(id);
    }
    if(linked.size===1)course([...linked][0],name);
    else if(!linked.size)course('code:'+match[1].toUpperCase(),name);
    break;
   }
  }
 }
 if(here){
  const top=document.querySelector('.course-header .course-name,.course-header .course-title,.course-navigation .course-name,.course-info .course-name,h1.course-name,h1.course-title,.course-header [data-course-name],.course-page-header .course-name');
  if(top)course(here,nameOf(top));
 }
 const visible=[];
 const isoTime=value=>{
  if(!value||!/^\d{4}-\d\d-\d\dT.*(?:Z|[+-]\d\d:\d\d)$/.test(value))return '';
  const ms=Date.parse(value);
  if(!Number.isFinite(ms))return '';
  return new Date(ms+8*3600000).toISOString().slice(0,16).replace('T',' ');
 };
 function add(id,title,start=''){
  if(!here||!number.test(String(id))||skip.test(title)||/https?:\/\/|(?:token|ticket|signature)=/i.test(title))return;
  let label=clean(title);
  if(!stamp.test(label)&&start)label=clean(label+' '+start);
  if(!courses.has(here)&&stamp.test(label)){
   course(here,label.split(stamp)[0].trim().replace(/\s+\S*[-－]\S*\d+\S*$/u,''));
  }
  const source=urlFor(here,id);
  replays.set(source,{source,title:label.slice(0,200)||'课堂回放'});
 }
 if(here&&/^\/course\/\d+\/learning-activity(?:\/full-screen)?\/?$/.test(location.pathname)){
  const active=location.hash.match(/^#\/([1-9]\d{0,14})$/)?.[1];
  if(active&&document.querySelector('video,iframe[src*="class-rms.xjtu.edu.cn"]')){
   const headings=[...document.querySelectorAll('.activity-title,.activity-name,h1,h2,h3,.title')].map(text);
   const title=headings.find(s=>stamp.test(s)&&s.length<200);
   if(title)add(active,title);
  }
 }
 if(here){
  const candidates=[...document.querySelectorAll('.activity-summary,.learning-activity,.lesson-item,[data-activity-id],a[href*="/learning-activity"]')];
  const seen=new Set();
  for(const node of candidates){
   const row=node.closest('.activity-summary')||node.querySelector('.activity-summary')||node.closest('.learning-activity,.lesson-item,[data-activity-id]')||node;
   if(seen.has(row)||!row.getClientRects().length)continue;
   seen.add(row);
   const body=text(row);
   if(!body||body.length>1700||skip.test(body))continue;
   const title=clean(text(row.querySelector('.activity-title,.lesson-title,[data-lesson-title]'))||body.split('\n')[0]);
   const evidence=/(?:影片长度|录播时长|视频时长|回放时长|课堂回放|观看回放|录播回放|已录制)/.test(body);
   if(!evidence&&!(lessonPage&&stamp.test(title)))continue;
   const ids=new Set();
   for(const el of [row,...row.querySelectorAll('a[href],[data-href],[data-activity-id],[data-learning-activity-id]'),row.closest('.learning-activity,[data-activity-id],[data-learning-activity-id]')]){
    if(!el)continue;
    const u=asUrl(el.getAttribute('href')||el.getAttribute('data-href'));
    if(u&&u.pathname.replace(/\/full-screen\/?$|\/$/,'')==='/course/'+here+'/learning-activity'){
     const hit=u.hash.match(/^#\/([1-9]\d{0,14})(?:\?|$)/);if(hit)ids.add(hit[1]);
    }
    const value=el.getAttribute('data-activity-id')||el.getAttribute('data-learning-activity-id');
    if(number.test(value))ids.add(value);
   }
   if(ids.size>1){stats.ambiguous++;continue}
   const id=[...ids][0];
   visible.push({id,title});
   if(id)add(id,title,body.match(stamp)?.[0]);
  }
 }
 // Some versions have button-only rows. On the course's recording tab read
 // its own lesson metadata to resolve activity IDs. Never query the whole school.
 if(lessonPage&&(!visible.length||visible.some(r=>!r.id))){
  const conditions=JSON.stringify({category:'lesson',class_ids:[],itemsSortBy:{predicate:'chapter',reverse:false}});
  const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),3500);
  const items=new Map();
  try{
   for(let page=1;page<=10;page++){
    const query=new URLSearchParams({conditions,page:String(page),page_size:'50'});
    const res=await fetch(origin+'/api/course/'+here+'/coursewares?'+query,{
     method:'GET',mode:'same-origin',credentials:'same-origin',redirect:'error',cache:'no-store',
     signal:controller.signal,headers:{Accept:'application/json'}
    });
    if(!res.ok)throw Error();
    const data=await res.json();
    if(!Array.isArray(data.activities))throw Error();
    const before=items.size;
    for(const item of data.activities){
     if(item?.type!=='lesson'||!number.test(String(item.id))||item.course_id!=null&&String(item.course_id)!==here)continue;
     const meta=item.data||{};
     if(!(Number(meta.duration)>0)||skip.test(item.title)||Date.parse(meta.lesson_start)>Date.now())continue;
     items.set(String(item.id),{title:clean(item.title),start:isoTime(meta.lesson_start)});
    }
    const size=Number(data.page_size)||50;
    if(!data.activities.length||page*size>=data.total||data.activities.length<size)break;
    if(page===10||(before&&items.size===before)){stats.listPartial++;break}
   }
  }catch{stats.listFailed++}
  finally{clearTimeout(timer)}
  if(visible.length){
   const byName=new Map();
   for(const [id,item] of items)byName.set(item.title,byName.has(item.title)?null:id);
   for(const row of visible){
    if(row.id)continue;
    const id=byName.get(row.title);
    if(id)add(id,row.title,items.get(id).start);
    else if(id===null)stats.ambiguous++;
    else stats.missingEntry++;
   }
  }else if(!stats.ambiguous){
   for(const [id,item] of items)add(id,item.title,item.start);
  }
 }
 stats.rows=replays.size+stats.missingEntry+stats.ambiguous;
 const needsBinding=lessonPage&&(!replays.size||stats.missingEntry>0)&&
  !!document.querySelector('.learning-activity.list-item[ng-repeat]');
 return {courses:[...courses.values()],replays:[...replays.values()],diagnostic:stats,needsBinding};
})()
