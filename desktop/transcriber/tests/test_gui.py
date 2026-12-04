"""Real Tk widget checks with isolated synthetic data; no school/browser access."""
import os
from pathlib import Path
import sys
import tempfile
import tkinter as tk
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import gui
from common import atomic_json
from theme import COLORS


@unittest.skipUnless(os.name == 'nt', 'Windows desktop layout')
class DesktopTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        folder = Path(self.temp.name)
        self.lesson = dict(id='1', course_id='1', course='界面测试课程', title='界面测试课程 课堂回放',
                           date='2026-10-17', time='08:00', source='https://lms.xjtu.edu.cn/course/1/learning-activity#/1')
        atomic_json(folder/'queue.json', [{**self.lesson, 'status':'pending', 'stage':'等待开始', 'outputs':[]}])
        self.root = tk.Tk()
        self.root.withdraw()
        self.patches = [patch.object(gui, 'DATA', folder), patch.object(gui, 'Browser', return_value=Mock()),
                        patch.object(gui, 'load_config', return_value={'output':str(folder/'outputs')})]
        for item in self.patches: item.start()
        self.app = gui.Application(self.root)
        self.app.lessons = [self.lesson]
        self.app.refresh_lessons()
        self.root.deiconify()
        self.root.update()

    def tearDown(self):
        self.app.close()
        for item in reversed(self.patches): item.stop()
        self.temp.cleanup()

    def test_small_and_large_layout_preserve_actions(self):
        for width, height in [(1080, 780), (1180, 840), (1600, 950)]:
            self.root.geometry(f'{width}x{height}')
            self.root.update()
            for widget in (self.app.start_button, self.app.pause_button, self.app.paste_button,
                           self.app.bar, self.app.course_box, self.app.lesson_tree, self.app.queue_tree):
                self.assertTrue(widget.winfo_ismapped())
                right = widget.winfo_rootx() - self.root.winfo_rootx() + widget.winfo_width()
                bottom = widget.winfo_rooty() - self.root.winfo_rooty() + widget.winfo_height()
                self.assertLessEqual(right, width)
                self.assertLessEqual(bottom, height)
            self.assertGreaterEqual(self.app.lesson_tree.winfo_height(), 100)
            self.assertGreaterEqual(self.app.queue_tree.winfo_height(), 70)
        self.assertEqual(self.app.style.lookup('Accent.TButton', 'background'), COLORS['accent'])

    def test_selection_filter_and_duplicate_queue(self):
        self.app.select_all()
        self.assertEqual(self.app.checked, {'1'})
        self.app.add_selected()
        self.assertEqual(len(self.app.tasks), 1)
        self.app.filter_var.set('不存在')
        self.assertEqual(self.app.lesson_tree.get_children(), ())
        self.app.filter_var.set('10-17')
        self.assertEqual(self.app.lesson_tree.get_children(), ('1',))
        self.assertEqual(self.app.queue_tree.selection(), ('1',))


if __name__ == '__main__':
    unittest.main(verbosity=2)
