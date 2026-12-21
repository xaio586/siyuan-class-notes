// Mock a stale backend under a fresh HTML page; never call an installed service.
const assert=require('node:assert/strict');
const path=require('node:path'),fs=require('node:fs');
const {chromium}=require('playwright');
const pageHTML=fs.readFileSync(path.join(__dirname,'../assets/batch.html'),'utf8');
const origin='http://127.0.0.1:18768';
const old='https://lms.xjtu.edu.cn/course/72/learning-activity#/24';
const online='https://class.xjtu.edu.cn/course/91/learning-activity#/50';
const lesson=source=>({source,title:(source===old?'微积分':'机械设计')+' 北楼-103 2025-12-02 09:00'});
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.PW_CHROME||undefined});
 try{
  const p=await browser.newPage({viewport:{width:420,height:820}});
  p.setDefaultTimeout(7000);
  let service=null,restarts=0,session=1,scans=0;
  let offline=false,failOnce=false,reads=0;
  const jobs=[],errors=[],actions=[];
  p.on('pageerror',e=>errors.push(e.message));
  await p.route('**/*',route=>{
   const req=route.request(),url=new URL(req.url());
   if(url.origin!==origin)return route.abort();
   const send=json=>route.fulfill({json});
   if(url.pathname==='/batch.html')return route.fulfill({body:pageHTML,contentType:'text/html'});
   if(url.pathname==='/api/session')return send({token:String(session)});
   if(url.pathname==='/0/library.json')return send([]);
   if(req.method()==='POST'&&req.headers()['x-session']!==String(session))return route.fulfill({status:403});
   if(url.pathname==='/api/service/reload'){
    assert.equal(req.method(),'POST');assert.deepEqual(req.postDataJSON(),{});
    restarts++;session++;
    service={...service,update_available:false,build:'after',version:'1.4.2'};
    return send({restarting:true});
   }
   if(url.pathname!=='/api/batch')return route.abort();
   if(req.method()==='GET'){
    reads++;
    if(offline||failOnce){failOnce=false;return route.abort('connectionrefused')}
   }
   if(req.method()==='POST'){
    const body=req.postDataJSON();actions.push(body.action);
    if(body.action==='claim')return route.abort('connectionreset');
    assert.equal(body.action,'add');
    for(const source of body.sources){
     if(!service)assert.equal(source,old);
     jobs.push({id:source===old?'24':'9000000000000050',state:'queued',message:'等待连接',...lesson(source)});
    }
   }
   return send({jobs,parallel_sync:3,...(service?{service,courses:{}}:{})});
  });
  await p.exposeFunction('readCatalog',()=>{scans++;return {replays:[lesson(old),lesson(online)]}});
  await p.addInitScript(()=>{
   window.addEventListener('message',async e=>{
    if(e.data.type!=='siyuan-connect')return;
    const info=e.data.action==='ping'?{batch:true,catalog:true,classCatalog:true,version:'1.4.0'}:await window.readCatalog();
    window.postMessage({type:'siyuan-result',id:e.data.id,...info},location.origin);
   });
  });
  await p.goto(origin+'/batch.html');
  const notice=p.locator('#update-notice'),button=p.locator('#apply-update');
  await p.locator('#status').filter({hasText:'已识别在线学习平台'}).waitFor();
  assert.equal(jobs.length,1);
  assert.match(await notice.innerText(),/旧版课堂服务/);
  assert.match(await button.innerText(),/复制升级指令/);
  assert.equal(await p.locator('#update-copy').isVisible(),false);
  assert.equal(await p.evaluate(()=>document.body.scrollWidth<=innerWidth),true);
  service={name:'siyuan-class-notes',version:'1.4.1',build:'before',output:'same',package:'same',update_available:false};
  session++;
  await p.evaluate(()=>refresh());
  await p.locator('[data-course="class:91"]').waitFor();
  assert.equal(jobs.length,2);assert.ok(scans>=2);
  assert.equal(await notice.isVisible(),false);
  await p.uncheck('#auto');
  service.update_available=true;
  jobs[0].state='processing';
  await p.evaluate(()=>refresh());
  assert.ok(await button.isDisabled());
  jobs[0].state='queued';
  await p.evaluate(()=>refresh());
  await p.locator('.job input').first().check();
  assert.equal(restarts,0);
  await button.click();
  await p.locator('#status').filter({hasText:'新版服务已连接'}).waitFor();
  assert.equal(restarts,1);assert.equal(await notice.isVisible(),false);
  assert.equal(await p.locator('.job input:checked').count(),1);
  assert.deepEqual(errors,[]);assert.deepEqual(actions,['add','add']);
  console.log('PASS stale service notice, LMS partial sync, recovery, busy guard, local update and selection preservation');
  const hint=p.locator('#service-help'),version=p.locator('#service-version');
  const lastScans=scans,priorReads=reads;
  failOnce=true;
  await p.evaluate(()=>refresh());
  assert.ok(reads>=priorReads+2);assert.ok(await hint.isHidden());
  offline=true;
  await p.evaluate(()=>pollService());
  await hint.waitFor();
  assert.match(await version.innerText(),/未连接/);
  assert.match(await p.locator('#connection').innerText(),/扩展已连接/);
  assert.ok(await p.locator('#start').isDisabled());
  assert.ok(await p.locator('#status').isHidden());
  offline=false;session++;
  await p.click('#service-retry');
  await hint.waitFor({state:'hidden'});
  assert.match(await version.innerText(),/1\.4\.2/);
  assert.match(await p.locator('#status').innerText(),/已恢复/);
  assert.ok(await p.locator('#start').isEnabled());
  assert.equal(scans,lastScans);
  // Restore with automatic collection enabled. Never start lessons on reconnect.
  offline=true;
  await p.evaluate(()=>pollService());
  await p.check('#auto');
  await p.evaluate(()=>clearTimeout(timer));
  offline=false;
  await hint.waitFor({state:'hidden',timeout:8500});
  await p.locator('#status').filter({hasText:'已收取'}).waitFor();
  assert.ok(scans>lastScans);
  assert.equal(await p.locator('.job input:checked').count(),1);
  assert.deepEqual(actions,['add','add']);assert.deepEqual(errors,[]);
  console.log('PASS transient read retry, offline vs extension, manual and automatic recovery without duplicate actions');
  await p.click('#start');
  await p.locator('#status').filter({hasText:'未收到操作结果'}).waitFor();
  await p.locator('#start:enabled').waitFor();
  assert.deepEqual(actions,['add','add','claim']);assert.deepEqual(errors,[]);
  console.log('PASS lost claim response pauses the batch without replaying the request');
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
