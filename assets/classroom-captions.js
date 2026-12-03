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
const positionKey='siyuan-caption-position-v1',defaults={x:50,y:85};let placement={...defaults};
function clamp(v,fallback,min=10,max=90){return Number.isFinite(v)?Math.max(min,Math.min(max,v)):fallback}
try{const saved=JSON.parse(localStorage.getItem(positionKey));if(saved)placement={x:clamp(saved.x,50),y:clamp(saved.y,85,0,100)}}catch{}
function place(cue){cue.snapToLines=false;cue.line=placement.y;cue.lineAlign=placement.y===0?'start':placement.y===100?'end':'center';cue.position=placement.x;cue.positionAlign='center';cue.size=Math.min(90,2*Math.min(placement.x,100-placement.x));cue.align='center'}
function move(){for(const track of tracks.values())for(const cue of [...(track.cues||[])])place(cue);try{localStorage.setItem(positionKey,JSON.stringify(placement))}catch{}}
if(videos.length){
 const controls=document.createElement('details');controls.id='ai-caption-position';const summary=document.createElement('summary');summary.textContent='字幕位置';controls.append(summary);
 const panel=document.createElement('div');panel.className='caption-position-panel';const inputs=[];
 for(const [axis,label] of [['y','上下'],['x','左右']]){const row=document.createElement('label'),text=document.createElement('span'),input=document.createElement('input'),value=document.createElement('output');text.textContent=label;input.type='range';input.min=axis==='y'?'0':'10';input.max=axis==='y'?'100':'90';input.step='1';input.value=placement[axis];input.setAttribute('aria-label','字幕'+label+'位置');value.textContent=placement[axis]+'%';input.oninput=()=>{placement[axis]=clamp(Number(input.value),defaults[axis],axis==='y'?0:10,axis==='y'?100:90);value.textContent=placement[axis]+'%';move()};row.append(text,input,value);panel.append(row);inputs.push({axis,input,value})}
 const note=document.createElement('small');note.textContent='上下：0% 顶部，100% 底部；播放器控制条显示时可能自动避让。';panel.append(note);
 const reset=document.createElement('button');reset.type='button';reset.textContent='恢复默认位置';reset.onclick=()=>{placement={...defaults};for(const {axis,input,value} of inputs){input.value=placement[axis];value.textContent=placement[axis]+'%'}move()};panel.append(reset);controls.append(panel);head.append(controls);
 style.textContent+=`@media screen{#ai-caption-position{font-size:12px;color:var(--text,#e5ebf5)}#ai-caption-position summary{cursor:pointer;min-height:36px;padding:8px 10px;border:1px solid var(--line,#343d4b);border-radius:8px;list-style:none}#ai-caption-position[open]{flex-basis:100%}.caption-position-panel{display:flex;align-items:center;flex-wrap:wrap;gap:12px;padding:12px;border:1px solid var(--line,#343d4b);border-radius:8px;margin-top:6px;background:var(--panel,#20252d)}.caption-position-panel label{display:flex;align-items:center;gap:8px}.caption-position-panel input{width:130px;accent-color:var(--blue,#9cbfff)}.caption-position-panel output{min-width:35px;font-variant-numeric:tabular-nums}.caption-position-panel small{max-width:260px}.caption-position-panel button{padding:6px 10px}}@media print{#ai-caption-position{display:none!important}}`;
}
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
  for(const row of rows){const end=row.end-offset;if(end<=0)continue;const cue=new VTTCue(Math.max(0,row.start-offset),end,row.text.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;'));place(cue);track.addCue(cue)}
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
