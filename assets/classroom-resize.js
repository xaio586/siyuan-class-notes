(()=>{
if(document.getElementById('resize-columns'))return;
const main=document.querySelector('main'),left=document.querySelector('.left'),right=document.querySelector('.right'),head=document.querySelector('header');
if(!main||!left||!right||right.children.length!==2)return;
const key='siyuan-classroom-layout-v1',defaults={left:53,top:50};let sizes={...defaults},drag=null;
try{const x=JSON.parse(localStorage.getItem(key));if(x&&Number.isFinite(x.left)&&Number.isFinite(x.top))sizes={left:x.left,top:x.top};}catch{}
const style=document.createElement('style');style.textContent=`
@media screen and (min-width:700px){
main.resize-layout{display:grid!important;gap:0!important;min-height:420px}.resize-layout>.left{max-height:none!important;min-height:0}.resize-layout>.right{display:grid!important;gap:0!important;min-height:0;height:100%!important}
.resize-layout .screen{min-height:0!important;max-height:none!important;height:auto!important;aspect-ratio:auto!important}.resize-layout .right>.panel:first-child{display:flex;flex-direction:column;min-height:0}.resize-layout .right>.panel:first-child .screen{flex:1}
.layout-handle{position:relative;display:block;touch-action:none;outline:none;border-radius:8px;z-index:2}.layout-handle::after{content:'';position:absolute;border-radius:6px;background:#52627b;opacity:.5;transition:background .15s,opacity .15s}#resize-columns{cursor:col-resize}#resize-columns::after{width:3px;height:48px;left:50%;top:50%;transform:translate(-50%,-50%)}#resize-rows{cursor:row-resize}#resize-rows::after{height:3px;width:48px;left:50%;top:50%;transform:translate(-50%,-50%)}.layout-handle:hover::after,.layout-handle:focus-visible::after{background:#a7c9ff;opacity:1}.layout-handle:focus-visible{box-shadow:inset 0 0 0 2px #8db9ff}body.layout-dragging{user-select:none}body.layout-dragging iframe,body.layout-dragging video{pointer-events:none}
}
@media(max-width:699px),print{.layout-handle{display:none!important}}
@media print{#reset-layout{display:none!important}}
`;
document.head.append(style);main.classList.add('resize-layout');
function make(id,axis,label){const h=document.createElement('div');h.id=id;h.className='layout-handle';h.tabIndex=0;h.setAttribute('role','separator');h.setAttribute('aria-orientation',axis==='left'?'vertical':'horizontal');h.setAttribute('aria-label',label);h.title=label+'；方向键微调，双击恢复默认';h.onpointerdown=e=>{if(e.button!==0||innerWidth<700)return;e.preventDefault();drag={axis,id:e.pointerId,handle:h};h.setPointerCapture(e.pointerId);document.body.classList.add('layout-dragging');};h.onpointermove=e=>{if(!drag||drag.handle!==h||drag.id!==e.pointerId)return;const box=(axis==='left'?main:right).getBoundingClientRect();const cs=getComputedStyle(axis==='left'?main:right);const start=axis==='left'?box.left+parseFloat(cs.paddingLeft||0):box.top;const extent=axis==='left'?box.width-parseFloat(cs.paddingLeft||0)-parseFloat(cs.paddingRight||0)-14:box.height-14;sizes[axis]=100*((axis==='left'?e.clientX:e.clientY)-start-7)/extent;apply();};h.onpointerup=h.onpointercancel=h.onlostpointercapture=()=>{if(!drag||drag.handle!==h)return;drag=null;document.body.classList.remove('layout-dragging');save();};h.onkeydown=e=>{const delta=(e.key==='ArrowLeft'||e.key==='ArrowUp')?-2:(e.key==='ArrowRight'||e.key==='ArrowDown')?2:0;if(delta){e.preventDefault();sizes[axis]+=delta;apply();save();}if(e.key==='Home'){e.preventDefault();sizes[axis]=defaults[axis];apply();save();}};h.ondblclick=()=>{sizes[axis]=defaults[axis];apply();save();};return h;}
const columns=make('resize-columns','left','调整纪要与右侧卡片宽度'),rows=make('resize-rows','top','调整视频与时间轴高度');main.insertBefore(columns,right);right.insertBefore(rows,right.children[1]);
const reset=document.createElement('button');reset.id='reset-layout';reset.className='badge';reset.textContent='重置布局';reset.onclick=()=>{sizes={...defaults};apply();save();};head?.append(reset);
function save(){try{localStorage.setItem(key,JSON.stringify(sizes));}catch{}}
function bound(value,total,min){const limit=Math.min(45,min/Math.max(total,1)*100);return Math.max(limit,Math.min(100-limit,value));}
function apply(){
 if(innerWidth<700){main.style.removeProperty('grid-template-columns');main.style.removeProperty('height');right.style.removeProperty('grid-template-rows');return;}
 const cs=getComputedStyle(main),width=main.getBoundingClientRect().width-parseFloat(cs.paddingLeft||0)-parseFloat(cs.paddingRight||0)-14;
 sizes.left=bound(sizes.left,width,250);main.style.gridTemplateColumns=`minmax(0,${sizes.left}fr) 14px minmax(0,${100-sizes.left}fr)`;
 main.style.height=Math.max(420,innerHeight-(head?.getBoundingClientRect().height||94))+'px';
 sizes.top=bound(sizes.top,right.getBoundingClientRect().height-14,170);right.style.gridTemplateRows=`minmax(0,${sizes.top}fr) 14px minmax(0,${100-sizes.top}fr)`;
 for(const [h,v] of [[columns,sizes.left],[rows,sizes.top]]){h.setAttribute('aria-valuenow',Math.round(v));h.setAttribute('aria-valuemin','0');h.setAttribute('aria-valuemax','100');}
}
window.addEventListener('resize',apply);if(head&&typeof ResizeObserver!=='undefined')new ResizeObserver(apply).observe(head);apply();
})();
