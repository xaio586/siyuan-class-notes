"""Export a credential-free, single-file tablet reader with optional offline audio."""
import argparse,base64,html,json,re,subprocess
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--out',required=True);args=p.parse_args();root=Path(args.out)
data=json.loads((root/'lesson.json').read_text(encoding='utf8'))
transcript_path=root/'transcript-reviewed.json'
if not transcript_path.exists(): transcript_path=root/'transcript.json'
rows=json.loads(transcript_path.read_text(encoding='utf8'))
page=(root/'index.html').read_text(encoding='utf8')
page=re.sub(r'<script id="video-refresh-script">[\s\S]*?</script>','',page)
page=re.sub(r'<a class="badge" href="tablet.html"[^>]*>.*?</a>','',page)
css='''
html,body{width:100%;height:100%;overflow:hidden}header{min-height:94px;height:auto;gap:10px}header>div{min-width:0}header h1{font-size:clamp(17px,2.2vw,23px)}header .badge{flex-shrink:0}main{height:calc(100dvh - 108px);grid-template-columns:minmax(0,53fr) minmax(0,47fr)}.left,.right,.paper,.screen{min-width:0;min-height:0}.left{max-height:none}.paper{overscroll-behavior:contain;-webkit-overflow-scrolling:touch}.right{grid-template-rows:minmax(200px,42fr) minmax(0,58fr)}.equation{font-size:clamp(22px,2.5vw,30px);overflow-x:auto}.filters{flex-wrap:wrap}.tabs button,.filters button,.stamp{min-height:44px}.offline-player{width:100%;padding:16px;text-align:center}.offline-player audio{width:100%;margin-top:20px}.offline-player p{font-size:13px;color:#b5c2d8}.video-head{flex-wrap:wrap}.video-foot{flex-wrap:wrap}.events{overscroll-behavior:contain}
@media(min-width:700px){body{display:grid;grid-template-rows:auto minmax(0,1fr)}main{height:100%;min-height:0}header{flex-wrap:wrap}}
@media(min-width:700px) and (max-width:1050px){header{padding:12px 16px}.paper{padding:18px}.tabs{padding:10px;gap:2px}.tabs button{padding:7px 10px}main{gap:9px;padding:0 9px 9px}.timeline-head{padding:12px}.events{padding:0 8px 12px}.event{gap:8px;padding:12px 8px}.callout,.card{padding:14px}.right{grid-template-rows:minmax(230px,38fr) minmax(0,62fr)}}
@media(max-width:699px){html,body{height:auto;overflow:auto}header{padding:14px;flex-wrap:wrap}main{height:auto;display:flex;flex-direction:column;padding:0 10px 16px}.left{height:65dvh;min-height:360px}.right{height:70dvh;min-height:550px;grid-template-rows:240px 1fr}.paper{padding:18px}.equation{font-size:23px}}
@media print{html,body{height:auto;overflow:visible;background:white;color:black}header,.right,.tabs,#transcript,#slides,#spoken-notes{display:none!important}main{display:block;height:auto}.left,.paper{height:auto;overflow:visible;background:white;color:black;max-height:none}.callout,.card{background:white;color:black;break-inside:avoid}.equation{color:black}.stamp{color:#333;background:white}}
'''
page=page.replace('</style>',css+'</style>',1)
page=re.sub(r'<a href="\.\./dsp-[^"/]+\.html"[^>]*>.*?</a>','',page)
page=re.sub(r'<a class="badge" href="highlights.html#print"[^>]*>.*?</a>','<button class="badge" id="print-local">打印重点 / PDF</button>',page)
page=re.sub(r'<p>清晰音轨（可独立回听）：</p><audio[\s\S]*?</audio>','',page)
page=re.sub(r'<a class="badge" href="slides.pptx"[^>]*>.*?</a>','',page)
audio=root/'audio-tablet.mp3'
audio_source=root/'audio-clear.ogg'
if not audio_source.exists(): audio_source=root/'audio.ogg'
if not audio.exists():subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-i',str(audio_source),'-ac','1','-ar','24000','-codec:a','libmp3lame','-b:a','32k','-y',str(audio)],check=True)
encoded=base64.b64encode(audio.read_bytes()).decode()
player='<div class="screen"><div class="offline-player"><strong>课堂原声 · 离线回听</strong><p>已包含整节压缩音频。点击笔记或时间轴定位。<br>原视频请通过下方思源学堂入口登录观看。</p><audio id="offline-audio" controls preload="metadata" src="data:audio/mpeg;base64,'+encoded+'"></audio></div></div>'
page=re.sub(r'<div class="screen">[\s\S]*?</div><div class="video-foot">',lambda m:player+'<div class="video-foot">',page,count=1)
page=re.sub(r'<div class="video-head">[\s\S]*?</div><div class="screen">','<div class="video-head"><strong>课堂回听</strong><span class="badge">平板离线版</span></div><div class="screen">',page,count=1)
js='''
const DATA=__DATA__,transcript=__ROWS__,$=id=>document.getElementById(id),audio=$('offline-audio');let position=0,filter='全部',pending=null;
const fmt=t=>`${Math.floor(t/60).toString().padStart(2,'0')}:${Math.floor(t%60).toString().padStart(2,'0')}`;
const events=[...(DATA.slides||[]).map(s=>({...s,kind:'课件'})),...(DATA.events||[])].sort((a,b)=>a.t-b.t);
function tab(name){document.querySelectorAll('[data-tab]').forEach(b=>b.classList.toggle('active',b.dataset.tab===name));['notes','transcript','slides'].forEach(id=>$(id).style.display=id===name?'block':'none')}
function render(){const current=events.filter(e=>e.t<=position).at(-1);$('clock').textContent=fmt(position);$('events').replaceChildren(...events.filter(e=>filter==='全部'||e.kind===filter).map(e=>{const b=document.createElement('button');b.className='event'+(e===current?' current':'');const time=document.createElement('time'),span=document.createElement('span'),title=document.createElement('strong'),small=document.createElement('small');time.textContent=fmt(e.t);title.textContent=e.title;small.textContent=e.kind+' · 点击回听';span.append(title,small);b.append(time,span);b.onclick=()=>seek(e.t);return b}))}
function seek(t){position=t;pending=t;if(audio.readyState>0){audio.currentTime=t;pending=null}$('status').textContent='已定位 '+fmt(t)+' · 点击音频播放';render()}
audio.onloadedmetadata=()=>{if(pending!==null){audio.currentTime=pending;pending=null}};audio.ontimeupdate=()=>{position=audio.currentTime;render()};audio.onerror=()=>$('status').textContent='当前查看器不支持音频，请用浏览器打开此 HTML';
document.querySelectorAll('[data-tab]').forEach(b=>b.onclick=()=>tab(b.dataset.tab));document.addEventListener('click',e=>{const b=e.target.closest('[data-time]');if(b)seek(+b.dataset.time)});document.querySelectorAll('[data-filter]').forEach(b=>b.onclick=()=>{filter=b.dataset.filter;document.querySelectorAll('[data-filter]').forEach(n=>n.classList.toggle('active',n===b));render()});
function drawTranscript(){const q=$('search').value.trim();$('utterances').replaceChildren(...transcript.filter(s=>!q||s.text.includes(q)).map(s=>{const d=document.createElement('div'),b=document.createElement('button'),p=document.createElement('p');d.className='utterance';b.className='stamp';b.textContent=fmt(s.start)+' ↗';b.onclick=()=>seek(s.start);p.textContent=s.text;d.append(b,p);return d}))}
for(const s of DATA.slides||[]){const section=document.createElement('section');section.className='note-section';section.id=s.id;const h=document.createElement('h3');h.textContent=s.title;const b=document.createElement('button');b.className='stamp';b.textContent=fmt(s.t)+' · 回听';b.onclick=()=>seek(s.t);const img=document.createElement('img');img.className='slide-img';img.src=s.image;img.alt=s.title;img.loading='lazy';section.append(h,b,img);$('slide-pages').append(section);const link=document.createElement('button');link.className='event';link.textContent=fmt(s.t)+' '+s.title;link.onclick=()=>{tab('slides');section.scrollIntoView({block:'start'});seek(s.t)};document.getElementById('slide-index')?.append(link)}
$('search').oninput=drawTranscript;$('transcript-status').textContent='完整音频已机器转录 · 未逐句校对，术语及数字请结合纪要与原声核对';$('status').textContent='离线音频已内置 · 原视频需登录思源学堂';$('print-local').onclick=()=>{tab('notes');window.print()};drawTranscript();render();
'''
# Build an offline-only payload: no media endpoints or authentication fields.
offline_data={k:data[k] for k in ('title','date','has_computer','offset','events') if k in data}
offline_data['slides']=[]
for slide in data.get('slides',[]):
    image=(root/slide['image']).resolve()
    if not image.is_relative_to(root.resolve()) or not image.is_file():
        raise ValueError('课件原图缺失或越界，不能生成不完整的离线文件')
    mime='image/png' if image.suffix.lower()=='.png' else 'image/jpeg'
    item={k:slide[k] for k in ('id','t','title')}
    item['image']='data:'+mime+';base64,'+base64.b64encode(image.read_bytes()).decode()
    offline_data['slides'].append(item)
js=js.replace('__DATA__',json.dumps(offline_data,ensure_ascii=False).replace('<','\\u003c')).replace('__ROWS__',json.dumps(rows,ensure_ascii=False).replace('<','\\u003c'))
page=re.sub(r'<script>[\s\S]*?</script>',lambda m:'<script>'+js+'</script>',page,count=1)
assert 'previewToken' not in page and 'fetch(' not in page and '/media/' not in re.sub(r'const DATA=.*?;', '',page)
def inline_image(match):
    name=match.group(1)
    if not name.startswith('frames/'):return match.group(0)
    image=(root/name).resolve()
    if not image.is_relative_to(root.resolve()) or not image.is_file():return match.group(0)
    mime='image/png' if image.suffix.lower()=='.png' else 'image/jpeg'
    return 'src="data:'+mime+';base64,'+base64.b64encode(image.read_bytes()).decode()+'"'
page=re.sub(r'src="(frames/[^"<>]+)"',inline_image,page)
target=root/'tablet.html';target.write_text(page,encoding='utf8')
online=(root/'index.html').read_text(encoding='utf8')
online=re.sub(r'<a class="badge" href="tablet.html"[^>]*>.*?</a>','',online)
# Do not append tablet-only CSS to the live desktop reader.
online=online.replace('<a class="badge" href="highlights.html#print"','<a class="badge" href="tablet.html" download="'+html.escape(re.sub(r'[\\/:*?"<>|]', '-',data['date']+'-'+data['title'])+'-平板.html',quote=True)+'">导出平板网页</a><a class="badge" href="highlights.html#print"')
(root/'index.html').write_text(online,encoding='utf8')
print(target,round(target.stat().st_size/1024/1024,1),'MB')
