"""Re-capture reviewed static slides after animations; never alter source pixels."""
import argparse,json,os,subprocess
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--out',required=True);p.add_argument('--delay',type=float,default=6);a=p.parse_args()
root=Path(a.out);data=json.loads((root/'lesson.json').read_text(encoding='utf8'))
for slide in data['slides']:
    if '视频演示页' in slide['title']:continue
    t=slide['computer_t']+a.delay
    dest=f"frames/stable-{slide['id']}.png"
    subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-ss',str(t),'-referer','https://rms-v5.xjtu.edu.cn/','-user_agent','Mozilla/5.0','-i',os.environ['SIYUAN_COMPUTER'],'-frames:v','1','-y',str(root/dest)],check=True)
    slide.update(image=dest,capture_computer_t=t)
    print(slide['id'],flush=True)
for name in ['lesson.json','slides.json']:
    (root/name).write_text(json.dumps(data if name=='lesson.json' else data['slides'],ensure_ascii=False,indent=2),encoding='utf8')
