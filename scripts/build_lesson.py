"""Build the reviewed AI lesson from extracted frames, preserving the reusable layout."""
import json,re,html,argparse
from pathlib import Path
from reader_library import register, with_video_zoom
from export_highlights import build_highlights
from lesson_quality import formula_notes, math_assets, corrected_rows
p=argparse.ArgumentParser();p.add_argument('--out',required=True);args=p.parse_args()
ROOT=Path(args.out).resolve()
TEMPLATE=Path(__file__).resolve().parents[1]/'assets'/'classroom.html'
data=json.loads((ROOT/'lesson.json').read_text(encoding='utf8'))
audio_status = ROOT / 'audio-status.json'
if audio_status.exists():
    audio = json.loads(audio_status.read_text(encoding='utf8'))
    if audio.get('complete') and audio.get('source') == 'computer':
        data.update(screen_audio=True, has_computer=True, offset=0, offset_verified=True)
        data.pop('computer_audio_end', None)
if ROOT.name.isdigit():
    data.setdefault('media_prefix','/media/'+ROOT.name)
s=TEMPLATE.read_text(encoding='utf8');style=re.search(r'<style>([\s\S]*?)</style>',s).group(1)
page='''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>__PAGE_TITLE__</title><style>'''+style+'''
.right{grid-template-rows:minmax(0,1fr) minmax(0,1fr)}.right>.panel:first-child{display:flex;flex-direction:column}.screen{flex:1;min-height:0;aspect-ratio:auto}.formula{font-size:28px}.formula-label{display:block;margin-top:5px}.formula-focus{padding:22px}.equation{font:clamp(28px,2.2vw,34px)/1.8 "Cambria Math",Georgia,serif;color:#f2f6ff;padding:18px 0;overflow-x:auto}.equation>div{white-space:nowrap}.equation-indent{padding-left:2em}.symbol-list{display:grid;grid-template-columns:150px 1fr;gap:9px 16px}.symbol-list dt{color:#adcaff;font:19px/1.6 "Cambria Math",Georgia,serif}.symbol-list dd{margin:0}.formula-focus summary{cursor:pointer;color:#a7c7ff}.slide-img{width:100%;border-radius:8px;display:block}.note-section{scroll-margin-top:16px}.find{background:#191c22;color:#eee;border:1px solid #414955;border-radius:6px;padding:9px;width:100%;margin:12px 0}.transcript{display:none}.error{color:#ecc391}.paper p{line-height:1.9}video{object-fit:contain}.tabs{flex-shrink:0}.video-foot a{white-space:nowrap} .transcript .playing{background:#303c52}
</style><header><div><h1>__LESSON_TITLE__</h1><small>__LESSON_META__　·　真实课堂回放</small></div><span class="badge">在线双路 · 本地学习资料</span></header><main>
<section class="panel left"><nav class="tabs"><button class="active" data-tab="notes">课堂纪要</button><button data-tab="transcript">逐字稿</button><button data-tab="slides">课件原图</button></nav>
<article class="paper" id="notes"><small>CLASS NOTES / 强化学习</small><h2>让机器从奖励中学习决策</h2><p>本节课从自主决策的应用与演示出发，介绍强化学习的基本概念、智能体与环境的交互，以及 Actor–Critic、Q-learning 和 DQN 的框架。</p>
<div class="callout"><b>本节知识重点 · 根据课件归纳</b><p>理解动作、状态、奖励和策略在学习过程中的作用。</p><p>区分 Actor 的策略选择与 Critic 的价值评价。</p><p>理解 Q-learning 与深度 Q 网络的关系。</p><small>这是课件内容归纳；老师口述要求须以转录证据核对，不能直接等同于考试重点。</small></div>
<h3>重点公式</h3><p class="muted">已收录页面以概念和架构为主，暂不补写课件中未出现的更新公式。</p>
<h3>例题与演示</h3><p>课件包含自主决策与强化学习演示视频。暂未确认有完整题目与解答过程的例题，演示不冒充例题。</p><button class="stamp" data-time="783.7">13:03 · 自主决策演示 ↗</button><button class="stamp" data-time="1411.7">23:31 · 什么是强化学习 ↗</button>
<div id="spoken-notes"><h3>老师讲解整理</h3><p class="muted">本地转录处理中，完成后将补入有时间依据的讲解整理。</p></div>
<h3>课件索引</h3><div id="slide-index"></div><h3>资料说明</h3><p class="muted">课件截图已去除桌面、无信号画面和演示视频的连续帧，合并了主要动画展开状态。按每秒取样筛选并人工检查，快速闪过的内容可能遗漏。黑板手写内容未提取。</p></article>
<article class="paper transcript" id="transcript"><h2>课堂逐字稿</h2><p id="transcript-status" class="muted">正在读取本地转录进度…</p><input class="find" id="search" placeholder="搜索老师讲过的内容" aria-label="搜索逐字稿"><div id="utterances"></div></article>
<article class="paper" id="slides" style="display:none"><h2>课件原图 · 11 页</h2><p class="muted">点击时间回到讲解。保留电脑路原始画面，未重绘公式。</p><div id="slide-pages"></div></article></section>
<aside class="right"><section class="panel"><div class="video-head"><div><button class="active" data-route="computer">电脑路</button><button data-route="teacher">老师路</button></div><span class="badge" id="route-label">课件画面</span></div><div class="screen"><video id="computer" src="/media/computer" controls preload="metadata" style="display:block"></video><video id="teacher" src="/media/teacher" controls preload="metadata"></video></div><div class="video-foot"><span id="status" role="status">在线播放 · 不保存完整视频</span><a href="__LESSON_SOURCE__" target="_blank" rel="noopener">原始回放 ↗</a></div></section><section class="panel timeline"><div class="timeline-head"><h3>课堂时间轴 <small id="clock" style="float:right">00:00</small></h3><small>统一以老师路起点计时 · 电脑路偏移约 02:50</small><div class="filters"><button class="active" data-filter="全部">全部</button><button data-filter="课件">课件</button><button data-filter="演示">演示</button></div></div><div id="events" class="events"></div></section></aside></main>
<script>
const DATA=__DATA__;const $=id=>document.getElementById(id);const fmt=t=>`${Math.floor(t/60).toString().padStart(2,'0')}:${Math.floor(t%60).toString().padStart(2,'0')}`;let route=DATA.has_computer===false?'teacher':'computer',position=DATA.has_computer===false?0:DATA.offset,filter='全部',transcript=[],signature='',activeEvent=-1;
const events=[...DATA.slides.map(s=>({...s,kind:'课件'})),...(DATA.events||[])].sort((a,b)=>a.t-b.t);
function tab(name){document.querySelectorAll('[data-tab]').forEach(b=>b.classList.toggle('active',b.dataset.tab===name));['notes','transcript','slides'].forEach(id=>$(id).style.display=id===name?'block':'none')}
function renderEvents(){const current=events.filter(e=>e.t<=position).at(-1);$('clock').textContent=fmt(position);$('events').replaceChildren(...events.filter(e=>filter==='全部'||e.kind===filter).map(e=>{const b=document.createElement('button');b.className='event'+(e===current?' current':'');const time=document.createElement('time');time.textContent=fmt(e.t);const span=document.createElement('span'),strong=document.createElement('strong'),small=document.createElement('small');strong.textContent=e.title;small.textContent=e.kind+' · 点击定位回放';span.append(strong,small);b.append(time,span);b.onclick=()=>seek(e.t);return b}))}
function seek(t){position=t;const v=$(route),offset=route==='computer'?DATA.offset:0,target=t-offset;if(target<0){$('status').textContent='该时刻电脑路尚未开始，已切换老师路';switchRoute('teacher',false);return}if(v.readyState===0){v.addEventListener('loadedmetadata',()=>seek(t),{once:true});$('status').textContent='正在读取媒体…';return}if(target>v.duration){$('status').textContent='该时刻超出当前路覆盖范围';return}v.currentTime=target;$('status').textContent='已定位 '+fmt(t);renderEvents()}
function switchRoute(next,resume=true){const old=$(route),playing=!old.paused;old.pause();old.style.display='none';route=next;const v=$(route);v.style.display='block';document.querySelectorAll('[data-route]').forEach(b=>b.classList.toggle('active',b.dataset.route===route));$('route-label').textContent=route==='computer'?'课件画面':'老师画面';seek(position);if(resume&&playing)v.play().catch(()=>$('status').textContent='点击播放继续')}
document.querySelectorAll('[data-tab]').forEach(b=>b.onclick=()=>tab(b.dataset.tab));document.querySelectorAll('[data-route]').forEach(b=>b.onclick=()=>switchRoute(b.dataset.route));document.addEventListener('click',e=>{const b=e.target.closest('[data-time]');if(b)seek(+b.dataset.time)});document.querySelectorAll('[data-filter]').forEach(b=>b.onclick=()=>{filter=b.dataset.filter;document.querySelectorAll('[data-filter]').forEach(n=>n.classList.toggle('active',n===b));renderEvents()});
for(const s of DATA.slides){const section=document.createElement('section');section.className='note-section';section.id=s.id;const h=document.createElement('h3');h.textContent=s.title;const b=document.createElement('button');b.className='stamp';b.textContent=fmt(s.t)+' · 回到讲解 ↗';b.onclick=()=>seek(s.t);const img=document.createElement('img');img.className='slide-img';img.loading='lazy';img.src=s.image;img.alt=s.title;section.append(h,b,img);$('slide-pages').append(section);const link=document.createElement('button');link.className='event';link.textContent=fmt(s.t)+'　'+s.title+' ↗';link.onclick=()=>{tab('slides');section.scrollIntoView({block:'start'});seek(s.t)};$('slide-index')?.append(link)}
function drawTranscript(){const query=$('search').value.trim();$('utterances').replaceChildren(...transcript.filter(s=>!query||s.text.includes(query)).map(s=>{const d=document.createElement('div');d.className='utterance';const b=document.createElement('button');b.className='stamp';b.textContent=fmt(s.start)+' ↗';b.onclick=()=>seek(s.start);const p=document.createElement('p');p.textContent=s.text;d.append(b,p);if(s.timing_note){const note=document.createElement('small');note.textContent=s.timing_note;note.className='error';d.append(note)}return d}))}
$('search').oninput=drawTranscript;
async function refresh(){try{let r=await fetch('transcript-reviewed.json',{cache:'no-store'});if(!r.ok)r=await fetch('transcript.json',{cache:'no-store'});if(!r.ok)throw 0;const rows=await r.json();const sig=JSON.stringify(rows);if(sig!==signature){signature=sig;transcript=rows;drawTranscript()}let complete=false;const st=await fetch('transcript-status.json',{cache:'no-store'});if(st.ok)complete=(await st.json()).complete;$('transcript-status').textContent=(complete?'完整音频已机器转录':'转录进行中')+' · 已覆盖至 '+fmt(rows.at(-1)?.end||0)+' · 机器转录，专业术语及数字请结合原声核对';}catch{$('transcript-status').textContent='本地转录处理中，稍后自动更新'}if(!$('spoken-notes')||$('spoken-notes').querySelector('.note-section'))return;try{const n=await fetch('spoken-notes.html',{cache:'no-store'});if(n.ok)$('spoken-notes').innerHTML=await n.text()}catch{}}
['teacher','computer'].filter(id=>$(id)).forEach(id=>{$(id).ontimeupdate=()=>{if(id!==route)return;position=$(id).currentTime+(id==='computer'?DATA.offset:0);$('clock').textContent=fmt(position);const i=events.findLastIndex(e=>e.t<=position);if(i!==activeEvent){activeEvent=i;renderEvents()}};$(id).onerror=()=>{if(id!==route)return;$('status').textContent='媒体连接失败，请点击更新视频。'}});if(DATA.has_computer===false){$('computer').removeAttribute('src');document.querySelector('[data-route=computer]').disabled=true;document.querySelector('[data-route=computer]').textContent='无电脑路';switchRoute('teacher',false)}renderEvents();refresh();setInterval(refresh,15000);
</script></html>'''
notes=ROOT/'notes.html'
if not notes.exists(): raise ValueError('Create evidence-grounded notes.html before building')
rendered_notes=formula_notes(ROOT,data,notes.read_text(encoding='utf8'))
if data.get('caption_terms'):
    page=page.replace('机器转录，专业术语及数字请结合原声核对','已按指定时段校正术语，仍需核对数字及原声')
    rows=corrected_rows(ROOT,data)
    (ROOT/'transcript-corrected.json').write_text(json.dumps(rows,ensure_ascii=False),encoding='utf8')
    page=page.replace("fetch('transcript-reviewed.json'", "fetch('transcript-corrected.json'")
page=re.sub(r'(<article class="paper" id="notes">)[\s\S]*?(</article>)',lambda m:m[1]+rendered_notes+m[2],page,count=1)
page=page.replace('__LESSON_TITLE__',html.escape(data['title'])).replace('__PAGE_TITLE__',html.escape(data['title']))
page=page.replace('__LESSON_META__',html.escape(data['date']+'　'+data.get('instructor','')))
page=page.replace('__LESSON_SOURCE__',html.escape(data['source'],quote=True))
page=page.replace('课件原图 · 11 页','课件原图 · '+str(len(data['slides']))+' 页')
page=page.replace('电脑路偏移约 02:50','电脑路偏移 '+str(round(data['offset'],1))+' 秒')
public_data={k:v for k,v in data.items() if k not in ('caption_terms','formulas','vocabulary')}
if data.get('audio_quality')=='limited':
    page=page.replace("完整音频已机器转录", "音质受限，部分语句识别不完整")
page=page.replace('__DATA__',json.dumps(public_data,ensure_ascii=False).replace('<','\\u003c'))
if data.get('media_prefix'):
    page=page.replace('/media/teacher',html.escape(data['media_prefix'],quote=True)+'/teacher').replace('/media/computer',html.escape(data['media_prefix'],quote=True)+'/computer')
if data.get('screen_audio'):
    page = page.replace('<button data-route="teacher">老师路</button>', '')
    page = re.sub(r'<video id="teacher"[^>]*></video>', '', page)
    page = page.replace('统一以老师路起点计时 · 电脑路偏移 0 秒', '电脑路画面与原声共用时间轴')
if data.get('has_computer') is False:
    page=page.replace('统一以老师路起点计时 · 电脑路偏移 '+str(round(data['offset'],1))+' 秒','以回放起点计时 · 本节不提取课件')
    page=page.replace('<button data-tab="slides">课件原图</button>','')
if data.get('offset_verified') is False and data.get('has_computer'):
    page=page.replace('function seek(t){position=t;',"function seek(t){position=t;if(route==='computer'){switchRoute('teacher',false);return;}")
    page=page.replace('seek(position);if(resume',"if(next==='computer'){$('status').textContent='电脑路独立播放；双路起点尚未校准，笔记跳转将使用老师路'}else{seek(position)};if(resume")
    page=page.replace('电脑路偏移 '+str(round(data['offset'],1))+' 秒','电脑路独立播放 · 双路起点尚未校准')
build_highlights(ROOT,data,rendered_notes)
page=page.replace('<span class="badge">在线双路 · 本地学习资料</span>', '<a class="badge" href="highlights.html#print" target="_blank" rel="noopener" style="text-decoration:none">导出重点 PDF</a>')
def asset(name):
    return (TEMPLATE.parent/name).read_text(encoding='utf-8-sig')
page=page.replace('</html>', '<script id="video-refresh-script">'+asset('reader-bridge.js')+'\n'+asset('video-refresh.js')+'</script></html>')
if (ROOT/'tablet.html').exists():
    page=page.replace('</header>', '<a class="badge" href="tablet.html" download>导出平板网页</a></header>',1)
if (ROOT/'slides.pptx').exists():
    page=page.replace('</header>', '<a class="badge" href="slides.pptx" download title="按抓取画面导出图片型 PPTX">导出课件 PPT</a></header>',1)
page=page.replace('</style>', '</style><style id="classroom-polish">'+(Path(__file__).resolve().parent.parent/'assets/classroom-polish.css').read_text(encoding='utf-8-sig')+'</style>',1)
page=page.replace('</html>', '<script id="classroom-resize">'+(Path(__file__).resolve().parent.parent/'assets/classroom-resize.js').read_text(encoding='utf-8-sig')+'</script></html>')
page=page.replace('</html>', '<script id="classroom-themes">'+(Path(__file__).resolve().parent.parent/'assets/classroom-themes.js').read_text(encoding='utf-8-sig')+'</script></html>')
page=page.replace('</html>', '<script id="classroom-captions">'+(Path(__file__).resolve().parent.parent/'assets/classroom-captions.js').read_text(encoding='utf-8-sig')+'</script></html>')
desktop='<style id="classroom-desktop">'+asset('classroom-desktop.css')+'</style>'
page=page.replace('<header>',desktop+'<header>',1)
page=page.replace('</html>', '<script id="desktop-controls">'+asset('classroom-desktop.js')+'</script></html>')
(ROOT/'index.html').write_text(with_video_zoom(math_assets(page)),encoding='utf8')
register(ROOT,data)
print(ROOT/'index.html')
