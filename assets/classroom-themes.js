(()=>{
if(document.getElementById('classroom-theme-picker'))return;
const palettes={
 night:['深海蓝','dark','#171a20','#20252d','#222832','#e5ebf5','#a4afbf','#9cbfff','#343d4b','#273347','#30415d'],
 paper:['纸白','light','#f0f3f8','#ffffff','#f7f9fc','#223149','#56657c','#2459a6','#d6deea','#edf3fd','#dce8fb'],
 sand:['暖米','light','#f2ede3','#fffaf0','#f7f0e3','#44372b','#746452','#87531e','#ded1bc','#f5e8d2','#eed9b9'],
 forest:['墨绿','dark','#111e1b','#1b2d27','#20352e','#e1f0e8','#a3beb0','#9bd8ba','#355247','#253e32','#315640'],
 lilac:['浅紫','light','#f2eff8','#fdfbff','#f7f3fc','#372c4c','#6f607f','#7345a1','#dfd4ea','#f0e7f8','#e5d5f3']
};
const vars=['scheme','bg','panel','surface','text','muted','blue','line','callout','active'];
const key='siyuan-classroom-theme-v1',root=document.documentElement;
const style=document.createElement('style');style.id='classroom-theme-style';style.textContent=`
@media screen {
html[data-classroom-theme] {color-scheme:var(--scheme)}
body{background:var(--bg);color:var(--text)}
.panel,.paper{background:var(--panel);color:var(--text);border-color:var(--line)}
.tabs,.video-head,.video-foot,dialog{background:var(--surface);color:var(--text);border-color:var(--line)}
small,.muted,header small,.timeline-head>small,.event small,.video-foot>#status,.paper>small:first-child{color:var(--muted)}
a,.stamp,.event time,.callout b,.formula-focus b{color:var(--blue)}
button{color:var(--muted)}
header>.badge,.badge,.stamp,.video-foot>a,.video-foot>button{background:var(--callout);color:var(--blue);border-color:var(--line)}
button.active,.event.current,button:hover,header>.badge:hover,.video-foot>a:hover,.video-foot>button:hover{background:var(--active);color:var(--blue);border-color:var(--blue)}
.callout,.card{background:var(--callout);border-color:var(--line);border-left-color:var(--blue);color:var(--text)}
.equation,.formula,.symbol-list dt{color:var(--text)}
.find{background:var(--surface);color:var(--text);border-color:var(--line)}
.event,.slide-img{border-color:var(--line)}
.paper,.events{scrollbar-color:var(--line) transparent}
.layout-handle::after{background:var(--line)}
button:focus-visible,a:focus-visible{outline-color:var(--blue)}
#classroom-theme-picker{display:flex;align-items:center;gap:7px;flex-wrap:wrap;padding:6px 10px;border:1px solid var(--line);border-radius:10px;background:var(--panel);margin:0}
#classroom-theme-picker .theme-label{font-size:12px;color:var(--muted);margin-right:3px}
#classroom-theme-picker button{width:28px;height:28px;min-height:28px;min-width:28px;padding:0;border-radius:50%;border:2px solid var(--line);background:var(--swatch);position:relative}
#classroom-theme-picker button[aria-pressed=true]{outline:2px solid var(--blue);outline-offset:2px}
#classroom-theme-picker button[aria-pressed=true]::after{content:'✓';color:var(--swatch-ink);font-size:16px;font-weight:700}
@media(max-width:699px){#classroom-theme-picker button{width:36px;height:36px}}
}
@media print{#classroom-theme-picker{display:none!important}}
`;document.head.append(style);
const picker=document.createElement('div');picker.id='classroom-theme-picker';picker.setAttribute('role','group');picker.setAttribute('aria-label','页面配色');
const label=document.createElement('span');label.className='theme-label';label.textContent='配色';picker.append(label);
function apply(id,persist=true){const colors=palettes[id]||palettes.night;id=palettes[id]?id:'night';root.dataset.classroomTheme=id;vars.forEach((v,i)=>root.style.setProperty('--'+v,colors[i+1]));picker.querySelectorAll('button').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.theme===id)));if(persist)try{localStorage.setItem(key,id)}catch{}}
for(const [id,p] of Object.entries(palettes)){const b=document.createElement('button');b.type='button';b.dataset.theme=id;b.title=p[0];b.setAttribute('aria-label',p[0]);b.style.setProperty('--swatch',p[4]);b.style.setProperty('--swatch-ink',p[5]);b.onclick=()=>apply(id);picker.append(b)}
document.querySelector('header')?.append(picker);let saved='night';try{saved=localStorage.getItem(key)||saved}catch{}apply(saved,false);
window.addEventListener('storage',e=>{if(e.key===key)apply(e.newValue,false)});
})();
