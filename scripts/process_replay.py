"""Stream audio and slide candidates without saving video; transcribe locally."""
import os,sys,json,subprocess,argparse,html,uuid,shutil
from pathlib import Path
from school_catalog import player_origin
from replay_errors import Failure, ReplayError, MESSAGES, classify
p=argparse.ArgumentParser();p.add_argument('mode',choices=['audio','frames','transcribe']);p.add_argument('--out',required=True);p.add_argument('--deps');p.add_argument('--model');p.add_argument('--resume',action='store_true');p.add_argument('--sample-fps',type=float,default=2);a=p.parse_args()
if not 0.2<=a.sample_fps<=10:p.error('--sample-fps must be between 0.2 and 10')
out=Path(a.out)
if a.deps: sys.path.insert(0,a.deps)
def save(name,data):
    tmp=out/(name+'.tmp');tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8');tmp.replace(out/name)
def ffinput(route):
    url=os.environ['SIYUAN_'+route]
    return ['ffmpeg','-hide_banner','-loglevel','error',*http_options(url),'-i',url]

def http_options(url):
    agent='SiyuanClassWorker' if url.startswith('http://127.0.0.1:18768/media/') else 'Mozilla/5.0'
    return ['-referer',player_origin(url),'-user_agent',agent]
def audio():
    save('audio-status.json',{'complete':False})
    subprocess.run(ffinput('TEACHER')+['-vn','-af','aresample=16000:async=1:first_pts=0','-ac','1','-ar','16000','-c:a','libopus','-b:a','24k','-y',str(out/'audio.ogg')],check=True)
    save('audio-status.json',{'complete':True})
    print('Audio ready',flush=True)
def frames():
    import cv2,numpy as np
    (out/'frames').mkdir(exist_ok=True)
    from slide_states import StableStates,save_png
    run=uuid.uuid4().hex[:10]
    if (out/'slides.json').exists():(out/f'slides-before-{run}.json').write_bytes((out/'slides.json').read_bytes())
    save('frames-status.json',{'complete':False,'review':'pending animation-state extraction'})
    url=os.environ['SIYUAN_COMPUTER']
    probe=subprocess.check_output(['ffprobe','-v','error',*http_options(url),'-select_streams','v:0','-show_entries','stream=width,height','-of','json',url])
    dimensions=json.loads(probe)['streams'][0];width=dimensions['width'];height=dimensions['height']
    proc=subprocess.Popen(ffinput('COMPUTER')+['-an','-vf',f'fps={a.sample_fps}','-f','rawvideo','-pix_fmt','bgr24','pipe:1'],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
    size=width*height*3;records=[];t=0
    def emit(frame,start,end,count):
        name=f'frames/state-{run}-{len(records):05d}.png'
        save_png(out/name,frame)
        records.append({'state_index':len(records)+1,'t':start,'end_t':end,'capture_t':end,'image':name,'stable_seconds':round(end-start,3),'stable_samples':count,'animation_review':'pending'})
    detector=StableStates(emit)
    try:
        while True:
            buf=bytearray()
            while len(buf)<size:
                chunk=proc.stdout.read(size-len(buf))
                if not chunk:break
                buf.extend(chunk)
            if not buf:break
            if len(buf)!=size:raise RuntimeError('Incomplete decoded video frame')
            detector.push(np.frombuffer(buf,np.uint8).reshape(height,width,3),t/a.sample_fps)
            t+=1
            if t%max(1,int(300*a.sample_fps))==0:
                save('slides.json',records);print(f'Frames processed: {t/a.sample_fps:.1f}s, animation states: {len(records)}',flush=True)
        if proc.wait()!=0:raise RuntimeError('Frame stream failed')
        detector.flush()
    finally:
        if proc.poll() is None:proc.kill();proc.wait()
        save('slides.json',records)
    if not t:raise RuntimeError('Empty frame stream')
    cards=[]
    for state in records:
        cards.append('<figure><a href="'+html.escape(state['image'],quote=True)+'"><img loading="lazy" src="'+html.escape(state['image'],quote=True)+'"></a><figcaption>状态 '+str(state['state_index'])+' · '+str(round(state['t'],2))+'–'+str(round(state['end_t'],2))+' 秒（电脑路）</figcaption></figure>')
    (out/'slide-states.html').write_text('<!doctype html><meta charset="utf-8"><title>动画阶段审核</title><style>body{font:16px system-ui;background:#f5f5f5;padding:24px}main{display:grid;grid-template-columns:repeat(auto-fit,minmax(360px,1fr));gap:16px}figure{margin:0;background:white;padding:12px}img{width:100%}</style><h1>动画阶段对照 · 未审核候选</h1><p>依次核对同页展开过程。累加动画优先完整状态；替换/隐藏动画保留多个必要阶段。不能按最后一帧自动认定完整。</p><main>'+''.join(cards)+'</main>',encoding='utf8')
    save('frames-status.json',{'complete':True,'processed_seconds':t/a.sample_fps,'candidates':len(records),'sampling_fps':a.sample_fps,'algorithm':'stable-animation-states-v2','review':'pending; candidates are not complete slides','ignored_clock_region':'640x360 thumbnail: x0:240 y0:14 and x176:236 y18:30'})
    print(f'Frames ready: {t/a.sample_fps:.1f}s, {len(records)} states; review slide-states.html',flush=True)

def transcription():
    # Reuse the host's CUDA 11 libraries when running the compatible local backend.
    import site
    dll_handles=[]
    for folder in site.getsitepackages():
        lib=Path(folder)/'torch'/'lib'
        if os.name=='nt' and lib.exists():
            os.environ['PATH']=str(lib)+os.pathsep+os.environ['PATH']
            dll_handles.append(os.add_dll_directory(str(lib)))
    from lesson_quality import choose_model
    from asr_models import resolve_model
    from faster_whisper import WhisperModel
    from faster_whisper.utils import download_model
    import ctranslate2
    mode=os.environ.get('SIYUAN_USE_CUDA','auto').lower()
    try:
        gpu=mode not in ('0','false','off') and ctranslate2.get_cuda_device_count()>0
    except RuntimeError:
        gpu=False
    rows=json.loads((out/'transcript.json').read_text(encoding='utf8')) if a.resume and (out/'transcript.json').exists() else []
    hints=[]
    if (out/'lesson.json').exists():
        lesson=json.loads((out/'lesson.json').read_text(encoding='utf8'))
        hints=list(dict.fromkeys(lesson.get('vocabulary',[])+[r['to'] for r in lesson.get('caption_terms',[])]))
    def transcribe(device):
        selected=choose_model(a.model,device)
        model_name=Path(selected).name
        print(f'Transcribing with {model_name} on {device}',flush=True)
        def report(phase):
            save('transcript-status.json',{'complete':False,'phase':phase,'device':device,'model':model_name,'segments':len(rows)})
        report('cache')
        model_dir=resolve_model(selected,download_model,report)
        report('loading')
        try:
            model=WhisperModel(model_dir,local_files_only=True,device=device,compute_type='float16' if device=='cuda' else 'int8',cpu_threads=int(os.environ.get('SIYUAN_CPU_THREADS','8')))
        except (RuntimeError,OSError,ValueError) as exc:
            if classify(exc) or (device=='cuda' and gpu_error(exc)):
                raise
            raise ReplayError(Failure.MODEL_LOAD) from exc
        report('recognizing')
        start=rows[-1]['end'] if rows else 0
        options={'clip_timestamps':str(start)} if start else {'vad_filter':True}
        if hints: options['initial_prompt']='、'.join(hints)[:180]
        segments,info=model.transcribe(str(out/'audio.ogg'),language='zh',beam_size=int(os.environ.get('SIYUAN_BEAM_SIZE','1')),condition_on_previous_text=False,**options)
        for s in segments:
            begin=max(s.start,rows[-1]['end'] if rows else 0)
            if s.end<=begin or not s.text.strip():
                continue
            rows.append({'start':begin,'end':s.end,'text':s.text,'avg_logprob':s.avg_logprob,'no_speech_prob':s.no_speech_prob})
            save('transcript.json',rows)
            if len(rows)%30==0:
                save('transcript-status.json',{'complete':False,'device':device,'model':model_name,'processed_seconds':s.end,'duration':info.duration})
            if len(rows)%30==0:print(f'Transcribed through {s.end:.0f}s',flush=True)
        save('transcript.json',rows)
        save('transcript-status.json',{'duration':info.duration,'segments':len(rows),'device':device,'model':model_name,'complete':True,'review':'machine transcript, uncorrected'})
    def gpu_error(exc):
        return any(k in str(exc).lower() for k in ('cuda','cublas','cudnn','float16','out of memory','nvidia','gpu'))
    try:
        transcribe('cuda' if gpu else 'cpu')
    except (RuntimeError,OSError,ValueError) as exc:
        if not gpu or not gpu_error(exc):
            raise
        print('GPU unavailable, resuming on CPU',flush=True)
        fallback=True
    else:
        fallback=False
    if fallback:
        transcribe('cpu')
    print('Transcription complete',flush=True)

try:
    out.mkdir(parents=True,exist_ok=True)
    if a.mode != 'transcribe' and (not shutil.which('ffmpeg') or (a.mode=='frames' and not shutil.which('ffprobe'))):
        raise ReplayError(Failure.FFMPEG)
    {'audio': audio, 'frames': frames, 'transcribe': transcription}[a.mode]()
except Exception as exc:
    code = classify(exc)
    if code is None:
        print(f'{a.mode} failed ({type(exc).__name__})', file=sys.stderr)
        sys.exit(1)
    print(MESSAGES[code],file=sys.stderr)
    sys.exit(int(code))
