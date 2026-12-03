"""Export captured slide images as a lossless image-based PowerPoint deck."""
import argparse,json,sys
from pathlib import Path

def export(root,deps=None):
 if deps:sys.path.insert(0,str(Path(deps).resolve()))
 from pptx import Presentation
 from pptx.util import Inches
 from PIL import Image
 root=Path(root).resolve();data=json.loads((root/'lesson.json').read_text(encoding='utf8'))
 slides=data.get('slides',[]);reviewed=bool(slides)
 if not slides and (root/'slides.json').exists():slides=json.loads((root/'slides.json').read_text(encoding='utf8'))
 selected=[];seen=set()
 for slide in slides:
  image=(root/slide['image']).resolve()
  if not image.is_relative_to(root) or not image.is_file():raise ValueError('Missing or invalid slide image: '+slide['image'])
  if image not in seen:selected.append((slide,image));seen.add(image)
 if not selected:return None
 deck=Presentation();w,h=Image.open(selected[0][1]).size;deck.slide_width=Inches(13.333);deck.slide_height=int(deck.slide_width*h/w)
 for record,image in selected:
  slide=deck.slides.add_slide(deck.slide_layouts[6]);iw,ih=Image.open(image).size
  factor=min(deck.slide_width/iw,deck.slide_height/ih);width=int(iw*factor);height=int(ih*factor)
  slide.shapes.add_picture(str(image),int((deck.slide_width-width)/2),int((deck.slide_height-height)/2),width=width,height=height)
  slide.notes_slide.notes_text_frame.text='课件截图（图片型，非原始可编辑 PPT）\n'+str(record.get('title','课件候选图'))+'\n课堂时间：'+str(record.get('t','未校准'))+' 秒\n电脑路截图时间：'+str(record.get('capture_computer_t',record.get('capture_t',record.get('computer_t','未记录'))))+' 秒\n'+('已选课件原图' if reviewed else '候选帧，尚未逐页核查')
 dest=root/'slides.pptx';temporary=root/'slides.tmp.pptx';deck.save(temporary);temporary.replace(dest)
 manifest={'pages':len(selected),'image_based':True,'selection':'lesson.slides' if reviewed else 'unreviewed_candidates'}
 (root/'slides-export.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf8')
 return manifest
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--out',required=True);p.add_argument('--deps');a=p.parse_args();result=export(a.out,a.deps);print(json.dumps(result,ensure_ascii=False) if result else 'No captured slides; no deck exported.')
