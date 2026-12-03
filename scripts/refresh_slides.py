"""Apply reviewed animation states; never replace slides using a fixed delay."""
import argparse,datetime,json,math
from pathlib import Path

def apply_selection(root, selection):
    root=Path(root).resolve();path=root/'lesson.json';original=path.read_text(encoding='utf8');data=json.loads(original)
    candidates=json.loads((root/'slides.json').read_text(encoding='utf8'));lookup={c['image']:c for c in candidates}
    chosen=json.loads(Path(selection).read_text(encoding='utf8'))
    if not isinstance(chosen,list) or not chosen:raise ValueError('Selection must be a nonempty list')
    ids=set()
    for slide in chosen:
        candidate=lookup.get(slide.get('image'));image=(root/slide.get('image','')).resolve()
        if not candidate or not image.is_relative_to(root) or not image.is_file():raise ValueError('Selection must reference an existing candidate')
        if not slide.get('id') or slide['id'] in ids or not slide.get('title'):raise ValueError('A unique id and title are required')
        ids.add(slide['id'])
        if slide.get('animation_review') not in ('complete','partial','multi-state') or not slide.get('review_note'):raise ValueError('Record animation_review and evidence in review_note')
        if not isinstance(slide.get('t'),(int,float)) or not math.isfinite(slide['t']) or slide['t']<0:raise ValueError('A valid classroom timestamp is required')
        slide['computer_t']=candidate['t'];slide['capture_computer_t']=candidate['capture_t'];slide['state_end_computer_t']=candidate.get('end_t',candidate['capture_t'])
    data['slides']=chosen
    stamp=datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f');(root/f'lesson-before-slide-review-{stamp}.json').write_text(original,encoding='utf8')
    temp=root/'lesson.review.tmp';temp.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8');temp.replace(path)
    # Keep slides.json intact: it is the candidate history, not the selection.
    return len(chosen)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',required=True);p.add_argument('--selection',required=True);a=p.parse_args()
    print('Reviewed states applied:',apply_selection(a.out,a.selection))
