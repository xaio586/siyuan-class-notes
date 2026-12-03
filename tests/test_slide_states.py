import json
from pathlib import Path
import sys
import tempfile
import unittest
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from slide_states import StableStates,changed,thumbnail
from refresh_slides import apply_selection

class AnimationTests(unittest.TestCase):
    def states(self,frames):
        result=[]
        detector=StableStates(lambda image,start,end,count: result.append((image.copy(),start,end,count)))
        for i,f in enumerate(frames):detector.push(f,i*.5)
        detector.flush()
        return result

    def test_small_footer_formula_and_final_state(self):
        first=np.full((360,640,3),255,dtype=np.uint8)
        complete=first.copy();complete[305:310,300:350]=0
        self.assertLess(np.abs(first.astype(float)-complete.astype(float)).mean(),5)
        states=self.states([first]*4+[complete]*5)
        self.assertEqual(len(states),2)
        self.assertTrue(np.array_equal(states[-1][0],complete))
        self.assertEqual(states[-1][1:3],(2,4))

    def test_replacement_states_are_not_merged(self):
        first=np.full((360,640,3),255,dtype=np.uint8);first[120:140,100:200]=0
        second=np.full_like(first,255);second[220:240,200:300]=0
        states=self.states([first]*3+[second]*3+[first]*3)
        self.assertEqual(len(states),3)

    def test_clock_noise_does_not_block_stability(self):
        frames=[]
        for t in range(6):
            f=np.full((360,640,3),255,dtype=np.uint8);f[2:8,10+t*5:14+t*5]=0;frames.append(f)
        states=self.states(frames)
        self.assertEqual(len(states),1)
        self.assertTrue(np.array_equal(states[0][0],frames[-1]))

    def test_transient_frame_not_selected(self):
        blank=np.full((360,640,3),255,dtype=np.uint8);flash=np.zeros_like(blank)
        states=self.states([blank]*3+[flash]+[blank]*3)
        self.assertEqual(len(states),2)
        self.assertTrue(all(np.array_equal(s[0],blank) for s in states))

    def test_selection_keeps_candidates_and_rejects_unreviewed(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);(root/'frames').mkdir();(root/'frames/final.png').write_bytes(b'fixture')
            original='{"slides": []}';(root/'lesson.json').write_text(original)
            candidates=json.dumps([{'image':'frames/final.png','t':2,'capture_t':4}]);(root/'slides.json').write_text(candidates)
            selection=[{'id':'one','image':'frames/final.png','t':10,'title':'page'}];sel=root/'selection.json';sel.write_text(json.dumps(selection))
            with self.assertRaises(ValueError):apply_selection(root,sel)
            self.assertEqual((root/'lesson.json').read_text(),original)
            selection[0].update(animation_review='complete',review_note='compared all states');sel.write_text(json.dumps(selection));apply_selection(root,sel)
            self.assertEqual((root/'slides.json').read_text(),candidates)
            self.assertEqual(json.loads((root/'lesson.json').read_text())['slides'][0]['capture_computer_t'],4)
            self.assertEqual(len(list(root.glob('lesson-before-slide-review-*.json'))),1)

if __name__=='__main__':unittest.main()
