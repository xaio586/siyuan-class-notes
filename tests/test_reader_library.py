import json
import sys
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from reader_library import register, rebuild, with_video_zoom


class ReaderLibrary(unittest.TestCase):
    def test_upgrade_only_desktop_players_once(self):
        player = ('<html><div class="video-head"></div><video id="teacher"></video>'
                  '<script id="video-refresh-script"></script></html>')
        result = with_video_zoom(player)
        self.assertIn('id="classroom-zoom"', result)
        self.assertEqual(with_video_zoom(result), result)
        self.assertIn('id="classroom-zoom"', with_video_zoom(player.replace('teacher', 'computer')))
        audio = player.replace('<video id="teacher"></video>', '<audio id="offline-audio"></audio>')
        self.assertEqual(with_video_zoom(audio), audio)

    def test_group_order_rebuild_and_privacy(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            (root/'batch-queue.json').write_text(json.dumps([
                {'id': '42', 'title': '工程 数学 教3-401 2026-01-01 11:10:00-12:00:00'}
            ]), encoding='utf8')
            for uid, course, date in [('42', '77', '11:10'), ('43', '78', '09:10'),
                                      ('44', '77', '10:10'), ('45', '77', '08:00')]:
                folder = root/uid
                folder.mkdir()
                (folder/'index.html').write_text('lesson', encoding='utf8')
                if uid == '45':  # connection page, no published entry
                    continue
                data = {'source': 'https://lms.xjtu.edu.cn/course/'+course+'/learning-activity#/'+uid,
                        'date': '2026-01-01 '+date, 'title': '工程 数学 · 复习' if uid != '42' else '积分',
                        'private': 'exclude-me', 'slides': [{'image': 'private.png'}]}
                register(folder, data)
                register(folder, data)
            reader = root/'0'
            raw = (reader/'library.json').read_text(encoding='utf8')
            rows = json.loads(raw)
            self.assertEqual([r['id'] for r in rows], ['43','44','42'])
            self.assertEqual([r['course_id'] for r in rows], ['78','77','77'])
            self.assertEqual({r['course'] for r in rows}, {'工程 数学'})
            self.assertTrue(all(r['pages'] == 1 for r in rows))
            self.assertNotIn('exclude-me',raw)
            self.assertNotIn('private.png',raw)
            self.assertNotIn('https:',raw)
            self.assertIn('function readerBridge', (reader/'library.html').read_text(encoding='utf8'))
            (root/'43/index.html').unlink()
            (root/'42/reader-entry.json').write_text('{',encoding='utf8')
            self.assertEqual([r['id'] for r in rebuild(root)], ['44'])

    def test_start_with_a_new_output_root(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / 'new'
            self.assertEqual(rebuild(root), [])
            self.assertTrue((root / '0' / 'library.html').is_file())

    def test_unchanged_and_locked_reader_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rebuild(root)
            with patch('reader_library.os.replace') as replace:
                self.assertEqual(rebuild(root), [])
                replace.assert_not_called()
            shell = root/'0/library.html'
            shell.write_text('older')
            with patch('reader_library.os.replace', side_effect=PermissionError()), patch('reader_library.time.sleep'):
                with self.assertWarnsRegex(UserWarning, 'library.html'):
                    self.assertEqual(rebuild(root), [])
                self.assertEqual(shell.read_text(), 'older')
                folder = root/'12'
                folder.mkdir()
                with self.assertRaises(PermissionError):
                    register(folder, {'title':'test', 'date':'today'})
            self.assertEqual(len(list((root/'0').iterdir())), 2)
            rebuild(root)
            self.assertIn('readerBridge', shell.read_text(encoding='utf8'))

    def test_unrelated_output_is_not_registered(self):
        with tempfile.TemporaryDirectory() as tmp:
            register(Path(tmp)/'sample', {})
            self.assertFalse((Path(tmp)/'0').exists())


if __name__ == '__main__':
    unittest.main()
