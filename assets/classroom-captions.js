(()=>{
if(document.getElementById('ai-captions-toggle'))return;
const head=document.querySelector('.video-head');if(!head)return;
const videos=[...document.querySelectorAll('video')],audio=document.getElementById('offline-audio');
const button=document.createElement('button');button.id='ai-captions-toggle';button.type='button';
button.title='根据带时间逐字稿生成，可能存在识别错误；不是实时语音识别';head.append(button);
const style=document.createElement('style');style.textContent=`
.video-head{flex-wrap:wrap}#ai-captions-toggle{margin-left:auto;font-size:12px;white-space:nowrap;min-height:36px;border:1px solid var(--line);border-radius:8px;padding:7px 10px}
video::cue{color:#fff;background:rgba(0,0,0,.8);font-family:system-ui,"Microsoft YaHei",sans-serif}
#ai-audio-caption{margin:14px 0 0;min-height:3em;padding:10px 14px;border-radius:8px;background:var(--callout,#273347);color:var(--text,#fff);font-size:clamp(16px,2vw,22px);line-height:1.6;text-align:center;white-space:pre-wrap;overflow-wrap:anywhere}
@media print{#ai-captions-toggle,#ai-audio-caption{display:none!important}}
`;document.head.append(style);
let enabled=true;try{enabled=localStorage.getItem('siyuan-ai-captions-v1')!=='off'}catch{}
const audioCaption=document.createElement('div');audioCaption.id='ai-audio-caption';
if(audio)audio.parentElement.append(audioCaption);
const tracks=new Map();for(const video of videos){if(typeof video.addTextTrack==='function')tracks.set(video,video.addTextTrack('subtitles','中文 · AI 字幕','zh-CN'))}
let previous=null,rows=[];
function computerAllowed(){return typeof DATA!=='undefined'&&DATA.offset_verified!==false&&Number.isFinite(DATA.offset)}
function source(){return typeof transcript!=='undefined'&&Array.isArray(transcript)?transcript:[]}
function rebuild(input){
 rows=input.filter(r=>Number.isFinite(r.start)&&Number.isFinite(r.end)&&r.start>=0&&r.end>r.start&&typeof r.text==='string'&&r.text.trim()).slice().sort((a,b)=>a.start-b.start);
 for(const [video,track] of tracks){
  track.mode='hidden';for(const cue of [...(track.cues||[])])track.removeCue(cue);
  if(video.id==='computer'&&!computerAllowed())continue;
  const offset=video.id==='computer'?DATA.offset:0;
  if(typeof VTTCue==='undefined')continue;
  for(const row of rows){const end=row.end-offset;if(end<=0)continue;const cue=new VTTCue(Math.max(0,row.start-offset),end,row.text.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;'));cue.line=-3;track.addCue(cue)}
 }
}
function draw(){
 const input=source();if(input!==previous){previous=input;rebuild(input)}
 for(const [video,track] of tracks)track.mode=enabled&&(video.id!=='computer'||computerAllowed())?'showing':'disabled';
 const computer=videos.find(v=>v.id==='computer'&&getComputedStyle(v).display!=='none');
 const unsupported=videos.length&&!tracks.size;
 button.textContent=!enabled?'AI 字幕：关':unsupported?'AI 字幕：浏览器不支持':!rows.length?'AI 字幕：等待转录':computer&&!computerAllowed()?'AI 字幕：电脑路待校准':'AI 字幕：开';
 button.setAttribute('aria-pressed',String(enabled));button.classList.toggle('active',enabled);
 if(audio){audioCaption.hidden=!enabled;const t=audio.currentTime;const row=rows.findLast(r=>r.start<=t&&t<r.end);audioCaption.textContent=row?row.text:rows.length?'（当前无字幕）':'等待带时间逐字稿';}
}
button.onclick=()=>{enabled=!enabled;try{localStorage.setItem('siyuan-ai-captions-v1',enabled?'on':'off')}catch{}draw()};
if(audio)for(const event of ['timeupdate','seeked','loadedmetadata'])audio.addEventListener(event,draw);
document.addEventListener('click',e=>{if(e.target.closest?.('[data-route]'))draw()});
draw();const timer=setInterval(draw,1000);window.addEventListener('pagehide',()=>clearInterval(timer),{once:true});
})();
