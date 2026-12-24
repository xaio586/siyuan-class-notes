// Optional integration test. Requires Playwright and Chromium. All LMS and HTTP responses are fixtures.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const {chromium}=require('playwright');
const source=(c,id)=>'https://lms.xjtu.edu.cn/course/'+c+'/learning-activity#/'+id;
function replay(c,n,name,date='2026-11-09',room='北楼-108'){
 return {id:String(n),source:source(c,n),title:name+' '+room+' '+date+' 10:00:00-10:50:00',state:'queued',message:'等待连接'};
}
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.PW_CHROME||undefined});
 try{
 const html=fs.readFileSync(path.join(__dirname,'../assets/batch.html'),'utf8');
 const page=await browser.newPage({viewport:{width:1450,height:900}}),errors=[];
 page.on('pageerror',e=>errors.push(e.message));page.setDefaultTimeout(4500);
 const jobs=[replay(81,121,'动力学','2026-12-12'),replay(81,122,'动力学','2026-12-14')];
 const item=replay(89,200,'材料力学','2026-10-10');
 const calls=[],published=[];
 await page.route('**/*',r=>{
  const p=new URL(r.request().url()).pathname;
  if(p==='/batch.html')return r.fulfill({contentType:'text/html',body:html});
  if(p==='/0/library.json')return r.fulfill({json:published});
  if(p==='/api/session')return r.fulfill({json:{token:'test'}});
  if(p!=='/api/batch')return r.abort();
  if(r.request().method()==='POST'){
   const data=r.request().postDataJSON();calls.push(data.action);
   if(data.action==='transcribe'){
    const row=jobs.find(job=>job.id===data.lesson);
    assert.ok(row.can_transcribe);
    Object.assign(row,{state:'ready',message:'等待用本地音频补转录',can_transcribe:false});
   }
   if(data.action==='add')for(const url of data.sources){
    if(!jobs.some(j=>j.source===url))jobs.push({source:url,id:url.split('/').at(-1),title:data.titles[url],state:'queued',message:'等待连接'});
   }
  }
  return r.fulfill({json:{jobs,parallel_sync:3}});
 });
 await page.addInitScript(first=>{
  window.catalog={replays:[first]};window.reads=0;
  window.addEventListener('message',e=>{
   if(e.data?.type!=='siyuan-connect')return;
   const {action,id}=e.data;
   if(action==='catalog')window.reads++;
   window.postMessage({type:'siyuan-result',id,...(action==='ping'?{catalog:true}:window.catalog)},location.origin);
  });
 },item);
 await page.goto('http://localhost:49876/batch.html');
 const waitName=v=>page.waitForFunction(t=>document.querySelector('#course-heading').textContent===t,v);
 const scan=async c=>{await page.evaluate(next=>{window.catalog=next},c);await page.click('#sync');await page.waitForSelector('#sync:enabled')};
 const button=id=>page.locator('[data-course="'+id+'"]');
 const visible=()=>page.locator('#jobs .job').count();
 const all=page.locator('#select-all'),checked=page.locator('#jobs .job input:checked');
 const checkSelection=async (n,state)=>{
  assert.equal(await checked.count(),n);
  assert.equal(await page.locator('#selection').textContent(),'已选 '+n+' 节');
  assert.equal(await all.getAttribute('data-state'),state);
  assert.equal(await all.textContent(),state==='all'?'取消全选':'全选');
 };
 await waitName('材料力学');assert.equal(await visible(),1);assert.equal(await page.locator('.job input:checked').count(),0);
 await button(81).click();assert.equal(await visible(),2);
 await checkSelection(0,'none');
 await all.click();await checkSelection(2,'all');
 assert.match(await page.locator('.job').first().textContent(),/12-14/);
 await page.selectOption('#sort-order','asc');assert.match(await page.locator('.job').first().textContent(),/12-12/);
 await checkSelection(2,'all');
 await checked.first().uncheck();await checkSelection(1,'some');
 await all.click();await checkSelection(2,'all');
 await all.click();await checkSelection(0,'none');
 await page.locator('.job input').first().check();await button(89).click();await button(81).click();
 assert.equal(await page.locator('.job input:checked').count(),0);
 const other=replay(89,201,'材料力学','2026-11-02','东校区-212');
 await scan({replays:[item,other,item]});await waitName('材料力学');assert.equal(await visible(),2);
 const third=replay(909,1800,'Advanced English III');
 await page.evaluate(r=>{window.catalog=r;window.dispatchEvent(new Event('focus'))},{replays:[item,third],preferredCourse:'909',accessed:19});
 await waitName('Advanced English III');assert.equal(await visible(),1);
 await page.locator('.job input').check();
 const another=replay(777,3000,'材料力学');
 await page.evaluate(r=>{window.catalog=r;window.dispatchEvent(new Event('focus'))},{replays:[another],preferredCourse:'777',accessed:27});
 await button(777).waitFor();assert.equal(await page.locator('.job input:checked').count(),1);
 assert.match(await button(777).textContent(),/材料力学 · 777/);
 await page.locator('#start').click({trial:true});
 await scan({replays:[]});assert.equal(await visible(),1);
 await page.uncheck('#auto');const reads=await page.evaluate(()=>window.reads);
 await page.evaluate(()=>window.dispatchEvent(new Event('focus')));await page.waitForTimeout(600);
 assert.equal(await page.evaluate(()=>window.reads),reads);
 await scan({replays:Array.from({length:119},(_,i)=>replay(9123,i+4000,'近代光学'))});
 assert.equal(await visible(),119);
 await all.click();await checkSelection(119,'all');
 await button('all').click();assert.equal(await visible(),125);await checkSelection(0,'none');
 await all.click();await checkSelection(125,'all');
 assert.equal(await page.locator('#open-reader').isVisible(),false);
 jobs[0].state='review';jobs[1].state='review';
 published.push({id:jobs[0].id});
 await page.evaluate(()=>refresh());
 assert.equal(await page.locator('#open-reader').getAttribute('href'),'/0/library.html#121');
 assert.equal(await page.locator('.job[data-state="finished"] .read-note').count(),1);
 assert.equal(await page.locator('.job[data-state="review"] .read-note').count(),0);
 const entry=page.locator('.job[data-state="finished"] a.state');
 assert.equal(await entry.textContent(),'已整理 · 可阅读');
 assert.equal(await page.locator('.job[data-state="review"] a.state').count(),0);
 await page.context().route('**/0/library.html',r=>r.fulfill({contentType:'text/html',body:'<title>笔记</title>'}));
 const [reader]=await Promise.all([page.waitForEvent('popup'),entry.click()]);
 await reader.waitForURL('http://localhost:49876/0/library.html#121');
 await reader.close();
 await checkSelection(123,'all');
 await all.click();await checkSelection(0,'none');
 await all.click();await checkSelection(123,'all');
 assert.equal(await page.locator('#jobs input:disabled:checked').count(),0);
 await button(81).click();await checkSelection(0,'none');assert.ok(await all.isDisabled());
 await button(9123).click();await all.click();await checkSelection(119,'all');
 jobs.push(replay(9123,5000,'近代光学'));
 await page.evaluate(()=>refresh());await checkSelection(119,'some');
 await all.click();await checkSelection(120,'all');
 await page.setViewportSize({width:440,height:800});
 assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
 await all.click();await checkSelection(0,'none');
 assert.ok(calls.every(action=>action==='add'));assert.deepEqual(errors,[]);
 Object.assign(jobs.at(-1),{state:'failed',message:'转录模型下载失败',can_transcribe:true,elapsed:{audio:179.9,frames:82.8}});
 await page.evaluate(()=>refresh());
 const failed=page.locator('#jobs [data-state="failed"]');
 assert.match(await failed.textContent(),/音频耗时 179.9 秒 · 抽帧耗时 82.8 秒/);
 const pos=calls.length;
 await failed.getByText('仅补转录').click();
 await page.getByText('等待用本地音频补转录').waitFor();
 assert.deepEqual(calls.slice(pos),['transcribe']);assert.deepEqual(errors,[]);
 assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
 console.log('PASS: stage timings and local transcription retry without school video');
 console.log('PASS: scoped select all, clear, partial selection, disabled rows and new arrivals');
 console.log('PASS: automatic collection, variable course IDs, paging, recent tab, same name, hidden selections, sorting, empty response, opt-out, 119-row import, mobile, no automatic starts.');
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
