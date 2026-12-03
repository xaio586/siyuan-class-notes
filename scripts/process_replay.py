"""Stream audio and slide candidates without saving video; transcribe locally."""
import os,sys,json,subprocess,argparse
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('mode',choices=['audio','frames','transcribe']);p.add_argument('--out',required=True);p.add_argument('--deps');p.add_argument('--model');p.add_argument('--resume',action='store_true');a=p.parse_args()
out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
if a.deps: sys.path.insert(0,a.deps)
def save(name,data):
    tmp=out/(name+'.tmp');tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8');tmp.replace(out/name)
def ffinput(route):
    return ['ffmpeg','-hide_banner','-loglevel','error','-referer','https://rms-v5.xjtu.edu.cn/','-user_agent','Mozilla/5.0','-i',os.environ['SIYUAN_'+route]]
if a.mode=='audio':
    subprocess.run(ffinput('TEACHER')+['-vn','-ac','1','-ar','16000','-c:a','libopus','-b:a','24k','-y',str(out/'audio.ogg')],check=True)
    print('Audio ready',flush=True)
elif a.mode=='frames':
    import cv2,numpy as np
    (out/'frames').mkdir(exist_ok=True)
    # Full sequential stream, sampled once per second. Keep candidates; no claim of exhaustive slide recovery.
    probe=subprocess.check_output(['ffprobe','-v','error','-referer','https://rms-v5.xjtu.edu.cn/','-user_agent','Mozilla/5.0','-select_streams','v:0','-show_entries','stream=width,height','-of','json',os.environ['SIYUAN_COMPUTER']])
    dimensions=json.loads(probe)['streams'][0];width=dimensions['width'];height=dimensions['height']
    proc=subprocess.Popen(ffinput('COMPUTER')+['-an','-vf','fps=1','-f','rawvideo','-pix_fmt','bgr24','pipe:1'],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
    size=width*height*3;last=None;previous=None;stable=0;onset=0;records=[];t=0
    while True:
        buf=bytearray()
        while len(buf)<size:
            chunk=proc.stdout.read(size-len(buf))
            if not chunk: break
            buf.extend(chunk)
        if len(buf)!=size: break
        frame=np.frombuffer(buf,np.uint8).reshape(height,width,3)
        small=cv2.resize(cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY),(320,180))
        delta=255 if last is None else float(np.mean(cv2.absdiff(small,last)))
        adjacent=255 if previous is None else float(np.mean(cv2.absdiff(small,previous)))
        if adjacent<0.6:stable+=1
        else:stable=0;onset=t
        if delta>5 and stable>=3:
            name=f'frames/{t:05d}.png';cv2.imwrite(str(out/name),frame);records.append({'t':onset,'capture_t':t,'image':name,'delta':round(delta,2),'stable_seconds':stable})
            last=small.copy()
        previous=small.copy()
        t+=1
        if t%300==0: save('slides.json',records);print(f'Frames processed: {t}s, candidates: {len(records)}',flush=True)
    if proc.wait()!=0: raise RuntimeError('Frame stream failed')
    save('slides.json',records);save('frames-status.json',{'processed_seconds':t,'candidates':len(records),'sampling_fps':1,'review':'pending'})
    print(f'Frames ready: {t}s, {len(records)} candidates',flush=True)
else:
    # Reuse the host's CUDA 11 libraries when running the compatible local backend.
    import site
    dll_handles=[]
    for folder in site.getsitepackages():
        lib=Path(folder)/'torch'/'lib'
        if os.name=='nt' and lib.exists():
            os.environ['PATH']=str(lib)+os.pathsep+os.environ['PATH']
            dll_handles.append(os.add_dll_directory(str(lib)))
    from faster_whisper import WhisperModel
    import ctranslate2
    gpu=os.environ.get('SIYUAN_USE_CUDA')=='1' and ctranslate2.get_cuda_device_count()>0
    model=WhisperModel(a.model,device='cuda' if gpu else 'cpu',compute_type='float16' if gpu else 'int8',cpu_threads=int(os.environ.get('SIYUAN_CPU_THREADS','8')))
    rows=json.loads((out/'transcript.json').read_text(encoding='utf8')) if a.resume and (out/'transcript.json').exists() else []
    start=str(rows[-1]['end']) if rows else '0'
    segments,info=model.transcribe(str(out/'audio.ogg'),language='zh',beam_size=int(os.environ.get('SIYUAN_BEAM_SIZE','1')),vad_filter=True,condition_on_previous_text=False,clip_timestamps=start)
    for s in segments:
        rows.append({'start':s.start,'end':s.end,'text':s.text,'avg_logprob':s.avg_logprob,'no_speech_prob':s.no_speech_prob});save('transcript.json',rows)
        if len(rows)%30==0:print(f'Transcribed through {s.end:.0f}s',flush=True)
    save('transcript-status.json',{'duration':info.duration,'segments':len(rows),'complete':True,'review':'machine transcript, uncorrected'})
    print('Transcription complete',flush=True)
