// Two simulated school tabs, the actual extension scripts and the local queue.
// Never contact school servers or an installed browser profile.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const vm=require('node:vm'),os=require('node:os'),{execFileSync}=require('node:child_process');
const {chromium}=require('playwright');
const project=path.resolve(__dirname,'..');
const read=f=>fs.readFileSync(path.join(project,f),'utf8');
const folder=fs.mkdtempSync(path.join(os.tmpdir(),'class-catalog-'));
const legacy='https://lms.xjtu.edu.cn',online='https://class.xjtu.edu.cn',local='http://127.0.0.1:18768';
const replay=(host,c,l)=>host+'/course/'+c+'/learning-activity#/'+l;
const awake=(id,url,lastAccessed)=>({id,url,lastAccessed});
const teacher='https://review-class.xjtu.edu.cn/room/0-room-time.mp4?test=video',computer=teacher.replace('/0-','/2-');
function queue(body){
 const cmd=[
  'import sys,json','sys.path.insert(0,"scripts")','from batch_queue import BatchQueue',
  'q=BatchQueue(sys.argv[1],{})','d=json.loads(sys.stdin.read())',
  'if d.get("action")=="courses": q.add_courses(d["courses"])',
  'if d.get("action")=="add": q.add(d["sources"],d.get("titles"))',
  'if d.get("review"): q.rows[0]["state"]="review"; q.save()',
  'print(json.dumps(q.snapshot()))'
 ].join('\n');
 return JSON.parse(execFileSync(process.env.PYTHON||'python',['-X','utf8','-c',cmd,folder],
  {cwd:project,input:JSON.stringify(body||{}),encoding:'utf8'}));
}
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.PW_CHROME||undefined});
 try{
 const context=await browser.newContext({viewport:{width:1370,height:920}});
 const school=await context.newPage(),batch=await context.newPage();
 const errors=[],calls=[];
 batch.setDefaultTimeout(6000);
 for(const p of [school,batch])p.on('pageerror',err=>errors.push(err.message));
 const list=online+'/course/30/lesson#/';
 const title='工程力学 东楼-101 2025-09-01 ';
 const early=title+'14:30:00-15:20:00',late=title+'15:30:00-16:20:00';
 const row=(label,id='')=>'<div class="learning-activity list-item" '+(id?'data-activity-id="'+id+'"':'')+'>'+
  '<div class="activity-summary"><div class="activity-title">'+label+'</div>'+
  '<div>课程时间 2025.09.01 影片长度 00:50:00 开始时间 2025-09-01</div></div></div>';
 let doc='',api=0,fail=false;
 await school.route('**/*',r=>{
  const url=new URL(r.request().url());
  if(url.origin!==online)return r.abort();
  if(url.pathname.startsWith('/api/')){
   assert.equal(url.pathname,'/api/course/30/coursewares');
   assert.equal(r.request().method(),'GET');
   assert.equal(JSON.parse(url.searchParams.get('conditions')).category,'lesson');
   api++;if(fail)return r.fulfill({status:403});
   const activity=(id,name)=>({id,type:'lesson',title:name,data:{duration:3000,lesson_resource_id:id}});
   const first=[activity(80,early),{...activity(44,late),type:'homework'}];
   const second=[activity(81,late),activity(84,'作业通知'),{...activity(45,late),course_id:57}];
   return r.fulfill({json:{page_size:2,total:4,activities:url.searchParams.get('page')==='1'?first:second}});
  }
  return r.fulfill({contentType:'text/html; charset=utf-8',body:'<!doctype html><body>'+doc+'</body>'});
 });
 const scan=async(url,html)=>{
  doc=html;await school.goto(url);
  await school.setContent('<!doctype html><body>'+doc+'</body>');
  return school.evaluate(read('extension/class-catalog.js'));
 };
 const dashboard=await scan(online+'/user/index#/courses',
  '<div class="course-card"><a href="/course/30/lesson#/">工程力学</a><div>课程代码: UNI302</div><div>开课: 2025-09-01 授课教师: IGNORE</div></div>'+
  '<div><div>语言学</div><span>课程代码:</span><span>UNI503</span><p>开课: 2025-09-01</p></div>'+
  '<div class="course-card"><a href="/course/7">地理学</a></div>'+
  '<div class="todos"><a href="/course/9">作业</a></div>'+
  '<a href="/course/9/learning-activity#/24">作业</a>');
 assert.deepEqual(dashboard.courses.map(c=>c.name).sort(),['工程力学','语言学','地理学'].sort());
 assert.ok(!JSON.stringify(dashboard).includes('IGNORE'));
 assert.equal(dashboard.replays.length,0);assert.equal(api,0);
 const playlist=await scan(list,row(early)+row(late)+row('作业待办 2025-09-01 18:00'));
 assert.deepEqual(playlist.replays.map(r=>r.source),[replay(online,30,80),replay(online,30,81)]);
 assert.equal(api,2);
 const direct=await scan(list,row(early,'80'));
 assert.equal(api,2);assert.deepEqual(direct.replays,[playlist.replays[0]]);
 const detail=await scan(replay(online,30,81),'<h2>'+late+'</h2><video></video>');
 assert.deepEqual(detail.replays,[playlist.replays[1]]);
 fail=true;const failed=await scan(list,row(early));assert.equal(failed.diagnostic.listFailed,1);
 assert.deepEqual(failed.replays,[]);
 const bound=await scan(list,row(early).replace('class="learning-activity','ng-repeat="activity in activities" class="learning-activity')
   .replace('class="activity-title"','class="activity-title" ng-click="openActivity(activity)"'));
 assert.equal(bound.needsBinding,true);
 await school.evaluate(()=>{window.angular={element:()=>({scope:()=>({activity:{id:80}})})}});
 const fallback=await school.evaluate(read('extension/catalog.js'));
 assert.deepEqual(fallback.replays,[playlist.replays[0]]);
 assert.equal(fallback.diagnostic.samples.length,0);
 assert.equal(await scan(online+'/login','<div>登录</div>'),null);
 console.log('PASS dashboard cards, course codes, direct and button-only lessons, pagination, login and partial failure');

 let listener,state,tabs=[],opened;
 const actualManifest=JSON.parse(read('extension/manifest.json'));
 const returned={1:{replays:[{source:replay(legacy,7,80),title:early}]},2:dashboard,3:playlist,4:failed,5:bound};
 const chrome={action:{onClicked:{addListener(){}}},storage:{session:{get:async()=>({state}),set:async v=>{state=structuredClone(v.state)}}},
  tabs:{query:async opts=>{assert.ok(opts.url.includes(online+'/*'));return tabs},
   create:async input=>{opened=input.url;return {id:9}},remove:async()=>{},onRemoved:{addListener(){}}},
  scripting:{executeScript:async({target,files,world})=>{
   if(target.tabId===5&&world==='MAIN'){
    assert.equal(files[0],'catalog.js');return [{result:fallback}];
   }
   assert.equal(files[0],target.tabId===1?'catalog.js':'class-catalog.js');
   return [{result:returned[target.tabId]}];
  }},runtime:{onMessage:{addListener:f=>{listener=f}},getManifest:()=>actualManifest}};
 vm.runInNewContext(read('extension/background.js'),{chrome,URL,Date,setTimeout,clearTimeout});
 const sender={tab:{id:99},url:local+'/batch.html'};
 const send=(m,s=sender)=>new Promise(resolve=>listener(m,s,resolve));
 tabs=[awake(5,list,150)];
 const recovered=await send({type:'catalog'});
 assert.deepEqual(recovered.replays.map(r=>r.source).join(),playlist.replays[0].source);
 assert.equal(recovered.diagnostic.missingEntry,0);
 await batch.route('**/*',r=>{
  const u=new URL(r.request().url());
  if(u.origin!==local)return r.abort();
  if(u.pathname==='/batch.html')return r.fulfill({contentType:'text/html',body:read('assets/batch.html')});
  if(u.pathname==='/api/session')return r.fulfill({json:{token:'mock'}});
  if(u.pathname==='/api/batch'){
   const body=r.request().postDataJSON();if(body)calls.push(body.action);
   return r.fulfill({json:queue(body)});
  }
  if(u.pathname==='/0/library.json')return r.fulfill({json:[{id:'80'}]});
  return r.abort();
 });
 await batch.exposeFunction('talk',m=>send(m));
 await batch.addInitScript(()=>{window.chrome={runtime:{sendMessage:m=>talk(m)}}});
 await batch.addInitScript({content:read('extension/bridge.js')});
 const old=awake(1,legacy+'/course/7/lesson#/',50),cards=awake(2,online+'/user/index#/',60),lessons=awake(3,list,80);
 tabs=[old,cards,awake(7,online+'/login',100)];
 await batch.goto(local+'/batch.html');
 const button=key=>batch.locator('[data-course="'+key+'"]');
 await button('class:7').waitFor();
 await batch.locator('#status').filter({hasText:'已收取'}).waitFor();
 assert.equal(await batch.locator('#course-count').innerText(),'3 门');
 await button('class:7').click();
 assert.equal(await batch.locator('#jobs .empty a').getAttribute('href'),online+'/course/7/lesson#/');
 assert.ok(await batch.locator('#select-all').isDisabled());
 queue({review:true});
 returned[1].replays.push({source:replay(legacy,7,82),title:late});
 tabs=[cards,lessons,old];
 const collect=async()=>{await batch.click('#sync');await batch.waitForSelector('#sync:enabled')};
 await collect();
 assert.equal(await batch.locator('#course-heading').innerText(),'工程力学');
 assert.equal(await batch.locator('#jobs .job').count(),2);
 assert.equal(await batch.locator('#jobs .job[data-state=finished] .jobmeta a').count(),3);
 const queuedLink=()=>batch.locator('#jobs .job[data-state=queued] .jobmeta a').first().getAttribute('href');
 assert.equal(await queuedLink(),replay(online,30,81));
 tabs=[old];await collect();
 assert.equal(await queuedLink(),replay(legacy,7,82));
 tabs=[lessons];await collect();
 assert.equal(await queuedLink(),replay(online,30,81));
 assert.equal(await batch.locator('#jobs input:checked').count(),0);
 await batch.click('#select-all');assert.equal(await batch.locator('#jobs input:checked').count(),1);
 tabs=[old];
 await collect();assert.equal(await batch.locator('#jobs input:checked').count(),1);
 assert.equal(await queuedLink(),replay(online,30,81));
 tabs=[awake(4,list,100)];await collect();
 assert.equal(await batch.locator('#jobs .job').count(),2);
 assert.match(await batch.locator('#status').innerText(),/未读全/);
 assert.equal(await batch.locator('#course-count').innerText(),'3 门');
 assert.equal(await batch.evaluate(()=>document.querySelector('aside').getBoundingClientRect().right<document.querySelector('main').getBoundingClientRect().left),true);
 assert.ok(calls.every(action=>['add','courses'].includes(action)));
 assert.deepEqual(errors,[]);
 console.log('PASS combined extension, Python queue and original two-column UI, links, selection, progress, partial sync');
 const source=replay(online,30,81);
 assert.ok((await send({type:'open',source:source+'?token=test'})).error);
 await send({type:'open',source});assert.equal(opened,source);
 const child=url=>({tab:{id:9},url});
 await send({type:'capture',media:{teacher}},child(replay(legacy,30,81)));
 await send({type:'capture',media:{teacher}},child(replay(online,30,80)));
 await send({type:'capture',media:{teacher}},{tab:{id:9,url:replay(online,30,80)},url:'https://class-rms.xjtu.edu.cn/player'});
 assert.deepEqual({...((await send({type:'poll',source})).media)},{});
 let tick;
 const player={runtime:{sendMessage:m=>send(m,child('https://class-rms.xjtu.edu.cn/player')),onMessage:{addListener(){}}}};
 const videos=[teacher,computer].map(src=>({src,getAttribute(){return null}}));
 vm.runInNewContext(read('extension/capture.js'),{chrome:player,document:{querySelectorAll:()=>videos},URL,setInterval:f=>{tick=f}});
 await tick();assert.deepEqual({...((await send({type:'poll',source})).media)},{teacher,computer});
 assert.ok(!fs.readFileSync(path.join(folder,'batch-queue.json'),'utf8').includes('test=video'));
 console.log('PASS playback route isolation, two cameras, no playback URLs in saved queue');

 const lesson=queue().jobs.find(job=>job.source===source).id;
 const elements={status:{}},win={};win.parent=win;
 let posted,buttonEl;
 const pair=['teacher','computer'].map(id=>elements[id]={id,readyState:1,currentTime:13,paused:true,
  duration:90,addEventListener(event,cb){if(event==='loadedmetadata')this.loaded=cb},
  load(){this.currentTime=0;this.loaded()}});
 const foot={append:b=>{buttonEl=b},querySelector:()=>({href:source})};
 const docMock={querySelector:()=>foot,getElementById:id=>elements[id],createElement:()=>({}),querySelectorAll:()=>pair};
 vm.runInNewContext(read('assets/video-refresh.js'),{
  window:win,document:docMock,location:{origin:local,pathname:'/'+lesson+'/index.html'},
  DATA:{has_computer:true,media_prefix:'/media/'+lesson},getComputedStyle:()=>({display:'block'}),
  readerBridge:async(action,url)=>{
   if(action==='ping')return {ok:true};
   assert.equal(url,source);return action==='poll'?{media:{teacher,computer}}:{};
  },setTimeout:cb=>cb(),fetch:async(url,options)=>{
   if(url==='/api/session')return {json:async()=>({token:'test'})};
   assert.equal(url,'/api/media');posted=JSON.parse(options.body);return {ok:true};
  }
 });
 await buttonEl.onclick();
 assert.notEqual(lesson,'81');assert.deepEqual(posted,{lesson,media:{teacher,computer}});
 for(const item of pair){
  assert.equal(item.src,'/media/'+lesson+'/'+item.id);
  assert.equal(item.currentTime,13);
 }
 console.log('PASS refresh opens the correct school lesson, updates only its local media, restores position');
 }finally{
  await browser.close();
  assert.equal(path.dirname(path.resolve(folder)),path.resolve(os.tmpdir()));
  assert.match(path.basename(folder),/^class-catalog-[a-zA-Z0-9]+$/);
  fs.rmSync(folder,{recursive:true,force:true});
 }
})().catch(e=>{console.error(e);process.exitCode=1});
