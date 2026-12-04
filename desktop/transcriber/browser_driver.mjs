// Deterministic local browser automation. No AI client, API key, or Agent process.
const fs = await import('node:fs/promises');
const path = await import('node:path');
const {fileURLToPath} = await import('node:url');
const root = path.dirname(fileURLToPath(import.meta.url));
const req = JSON.parse(await fs.readFile(path.join(root, 'data/browser-request.json'), 'utf8'));
const sessionFile = path.join(root, 'data/browser-session.json');
let saved = {};
try { saved = JSON.parse(await fs.readFile(sessionFile, 'utf8')); } catch {}
const validMedia = value => {try { const u = new URL(value); return u.protocol === 'https:' && (u.hostname === 'xjtu.edu.cn' || u.hostname.endsWith('.xjtu.edu.cn')) && !u.username && !u.password && !u.port; } catch { return false; }};
let task;
const result = data => console.log('SIYUAN_APP_RESULT:' + JSON.stringify(data));
try {
  const entry = saved.id ? (await listTaskSpaces()).find(s => s.id === saved.id && s.name === saved.name) : null;
  if (req.action === 'close' && !entry) { result({ok:true}); }
  else {
    task = !entry ? await taskSpace('思源课堂转录助手-' + req.client_id) :
      entry.ownership === 'user' ? await claimTaskSpace(entry.id) :
      entry.ownership === 'agentDelegatedToUser' ? await takeOverTaskSpace(entry.id) : await taskSpace(entry.id);
    saved = {id:task.spaceId, name:task.name};
    await fs.writeFile(sessionFile, JSON.stringify(saved));
    const p = (await task.pages())[0] ?? await task.adopt((await task.tabs())[0].page);
    if (req.action === 'close') {
      await task.finish({keep:[]});
      await fs.writeFile(sessionFile, '{}');
      result({ok:true});
    } else if (req.action === 'courses') {
      let needsLogin = false;
      await p.goto('https://lms.xjtu.edu.cn/user/courses');
      try { await p.waitForFunction(() => [...document.querySelectorAll('a')].some(a => /\/course\/\d+\/index/.test(a.href)), undefined, {timeout:20000}); }
      catch {
        needsLogin = true;
        await task.handOff();
        result({ok:false, needs_login:true, error:'请在 Ego 浏览器完成学校登录，然后点击“登录 / 刷新课程”。'});
        process.exitCode = 0;
      }
      if (!needsLogin) {
        const courses = await p.evaluate(() => [...document.querySelectorAll('a')].filter(a => /\/course\/\d+\/index/.test(a.href)).map(a => ({id:a.href.match(/\/course\/(\d+)/)[1],title:a.textContent.trim()})));
        result({ok:true, courses:[...new Map(courses.map(c=>[c.id,c])).values()]});
      }
    } else if (req.action === 'recordings') {
      if (!/^\d+$/.test(req.course_id)) throw new Error('课程编号无效');
      await p.goto('https://lms.xjtu.edu.cn/course/' + req.course_id + '/lesson');
      const items = [];
      for (let pageIndex=0;pageIndex<50;pageIndex++) {
        await p.waitForFunction(() => document.querySelector('a[ng-bind="activity.title"]') || /暂无内容|暂无数据/.test(document.body.innerText), undefined, {timeout:25000});
        const rows = await p.evaluate(() => [...document.querySelectorAll('a[ng-bind="activity.title"]')].map(a => {
          const activity = window.angular?.element(a).scope()?.activity;
          return {id:activity?.id ? String(activity.id) : null,title:a.textContent.trim(),context:a.parentElement.parentElement.innerText};
        }));
        if (rows.some(r=>!r.id)) throw new Error('学校页面未提供回放编号，请使用“粘贴回放链接”。');
        items.push(...rows);
        const next = await p.evaluate(() => [...document.querySelectorAll('a')].some(a=>/下一页/.test(a.textContent) && a.getClientRects().length>0 && getComputedStyle(a).visibility!=='hidden' && !a.closest('.disabled') && a.getAttribute('aria-disabled')!=='true'));
        if (!next || !rows.length) break;
        const first = rows[0].title;
        await p.click('text="下一页 >"');
        await p.waitForFunction(before => document.querySelector('a[ng-bind="activity.title"]')?.textContent.trim() !== before, first, {timeout:20000});
      }
      const lessons = [...new Map(items.map(r=>[r.id,r])).values()].map(row=> {
        const stamp = row.title.match(/(\d{4})[-.](\d{2})[-.](\d{2})\s+(\d{2}:\d{2})/);
        return {id:row.id,course_id:req.course_id,course:req.course_title,title:row.title,
          date:stamp ? stamp.slice(1,4).join('-') : '未标日期',time:stamp?.[4] || '00:00',
          source:'https://lms.xjtu.edu.cn/course/'+req.course_id+'/learning-activity#/'+row.id};
      });
      result({ok:true,lessons});
    } else if (req.action === 'resolve' || req.action === 'inspect') {
      const match = req.source.match(/^https:\/\/lms\.xjtu\.edu\.cn\/course\/(\d+)\/learning-activity\/?#\/(\d+)(?:\?[^#]*)?$/);
      if (!match) throw new Error('回放入口无效');
      await p.goto(req.source);
      await p.waitForSelector('iframe');
      const metadata = await p.evaluate(() => {
        const lines=document.body.innerText.split('\n').map(x=>x.trim());
        return {title:lines.find(x=>/\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}-/.test(x))||'',course:document.title.replace(/\s*-\s*思源学堂.*$/,'')};
      });
      const stamp = metadata.title.match(/(\d{4}-\d{2}-\d{2})\s+(\d{2}:\d{2})/);
      const lesson={id:match[2],course_id:match[1],course:metadata.course||'未命名课程',title:metadata.title||metadata.course,date:stamp?.[1]||'未标日期',time:stamp?.[2]||'00:00',source:req.source};
      if (req.action === 'inspect') result({ok:true,lesson});
      else {
        const frame=await p.evaluate(()=>document.querySelector('iframe').src);
        if (!/^https:\/\/rms-v5\.xjtu\.edu\.cn\//.test(frame)) throw new Error('未识别的学校播放器');
        await p.goto(frame);
        await p.waitForFunction(()=>[...document.querySelectorAll('video')].some(v=>v.currentSrc?.startsWith('https:')),undefined,{timeout:30000});
        const videos=await p.evaluate(()=>[...document.querySelectorAll('video')].map((v,index)=>({
          index,url:v.currentSrc||v.src,duration:Number.isFinite(v.duration)?v.duration:null,
          width:v.videoWidth,height:v.videoHeight,label:[v.id,v.title,v.getAttribute('aria-label'),v.className].join(' ')
        })));
        const media=[];
        for (const video of videos.filter(v=>validMedia(v.url))) {
          const response=await fetch(video.url,{headers:{Range:'bytes=0-0',Referer:'https://rms-v5.xjtu.edu.cn/'},signal:AbortSignal.timeout(20000)});
          if (![200,206].includes(response.status) || !validMedia(response.url)) { await response.body?.cancel(); continue; }
          media.push({...video,url:response.url});await response.body?.cancel();
        }
        if (!media.length) throw new Error('未能取得可处理的音轨，请确认回放可以播放后重试。');
        await p.goto('about:blank');
        result({ok:true,lesson,media});
      }
    } else throw new Error('未知操作');
  }
} catch (error) {
  const raw=String(error.message||error);
  let login=false;
  if (task) {
    try {
      const current=(await task.pages())[0];
      login=/login|passport|\/cas\/|sso|oauth|authserver/i.test(await current.url());
      if (login) await task.handOff();
    } catch {}
  }
  result({ok:false,needs_login:login,error:login?'请在 Ego 浏览器完成学校登录，然后重新点击“登录 / 刷新课程”。':/control|ownership|inactive|user-owned/i.test(raw)?'浏览器控制已交给你，请完成操作后重新点击刷新。':
    /timeout|timed out/i.test(raw)?'学校页面加载超时，请确认登录和网络后重试。':raw.replace(/https?:\/\/[^\s"']+/g,'[学校临时链接已隐藏]').split('last URL')[0].slice(0,240)});
}
