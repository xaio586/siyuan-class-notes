"""Offline fixtures served like the batch queue's loopback media proxy."""
import functools
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'
sys.path.insert(0, str(SCRIPTS))
from replay_errors import Failure


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


@unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'), 'requires FFmpeg')
class AudioTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        server = ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Quiet, directory=temp.name))
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.base = 'http://127.0.0.1:%d/' % server.server_port

    def run_audio(self, with_audio, dual=False):
        args = ['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=size=64x64:rate=5']
        if with_audio:
            args += ['-f', 'lavfi', '-i', 'sine=frequency=440']
        subprocess.run(args + ['-t', '1', '-c:v', 'mpeg4', str(self.root/'screen.mp4')], check=True)
        env = os.environ.copy()
        env.pop('SIYUAN_TEACHER', None)
        key = 'SIYUAN_TEACHER' if dual else 'SIYUAN_COMPUTER'
        env[key] = self.base + 'screen.mp4?test=sentinel'
        if dual:
            env['SIYUAN_COMPUTER'] = self.base + 'missing'
        proc = subprocess.run([sys.executable, str(SCRIPTS/'process_replay.py'), 'audio',
                               '--out', str(self.root)], env=env, capture_output=True, timeout=30)
        self.assertNotIn(b'sentinel', proc.stdout + proc.stderr)
        status = json.loads((self.root/'audio-status.json').read_text(encoding='utf8'))
        return proc.returncode, status

    def test_screen_audio(self):
        self.assertEqual(self.run_audio(True), (0, {'complete': True, 'source': 'computer'}))
        subprocess.run(['ffmpeg', '-v', 'error', '-i', str(self.root/'audio.ogg'),
                        '-map', '0:a:0', '-f', 'null', '-'], check=True)

    def test_teacher_preferred(self):
        self.assertEqual(self.run_audio(True, dual=True), (0, {'complete': True, 'source': 'teacher'}))

    def test_video_only_preserves_previous_audio(self):
        audio = self.root/'audio.ogg'
        audio.write_bytes(b'prior')
        self.assertEqual(self.run_audio(False), (Failure.NO_AUDIO, {'complete': False}))
        self.assertEqual(audio.read_bytes(), b'prior')


class ReaderTests(unittest.TestCase):
    def test_screen_only_reader(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            data = dict(title='示例课', date='2026-01-01', offset=99, slides=[], events=[],
                        source='https://lms.xjtu.edu.cn/course/1/learning-activity#/42')
            (root/'lesson.json').write_text(json.dumps(data), encoding='utf8')
            (root/'notes.html').write_text('<p>Example</p>', encoding='utf8')
            (root/'audio-status.json').write_text('{"complete":true,"source":"computer"}')
            subprocess.run([sys.executable, str(SCRIPTS/'build_lesson.py'), '--out', td], check=True)
            page = (root/'index.html').read_text(encoding='utf8')
            self.assertIn('电脑路画面与原声共用时间轴', page)
            self.assertNotIn('<video id="teacher"', page)
            self.assertIn('<video id="computer"', page)
            self.assertIn('id="classroom-zoom"', page)


class ApiTests(unittest.TestCase):
    def test_map_only_recognized_school_media(self):
        from replay_api import replay_routes
        screen = 'https://media.xjtu.edu.cn/screen'
        teacher = 'https://media.xjtu.edu.cn/teacher'
        single = [{'label': 'ENCODER', 'play_url': screen}]
        self.assertEqual(replay_routes(single), {'computer': screen})
        with self.assertRaises(ValueError):
            replay_routes([dict(single[0], mute=True)])
        dual = single + [{'label': 'INSTRUCTOR', 'download_url': teacher}]
        self.assertEqual(replay_routes(dual), {'teacher': teacher, 'computer': screen})
        for url in ('https://media.xjtu.edu.cn.example.org/a', 'http://media.xjtu.edu.cn/a',
                    'https://example.org@media.xjtu.edu.cn/a', 'https://media.xjtu.edu.cn:8443/a'):
            with self.assertRaises(ValueError):
                replay_routes([{'label': 'ENCODER', 'play_url': url}])
        with self.assertRaises(ValueError):
            replay_routes([{'label': 'UNKNOWN', 'play_url': teacher}])

    def test_submit_to_existing_local_queue(self):
        from unittest.mock import patch
        from replay_api import submit_replay
        with patch('replay_api.HTTPConnection') as http:
            conn = http.return_value
            response = conn.getresponse.return_value
            response.status = 200
            response.read.side_effect = [b'{"token":"fixture"}', b'', b'', b'']
            videos = [{'label': 'ENCODER', 'play_url': 'https://media.xjtu.edu.cn/screen'}]
            self.assertEqual(submit_replay(42, videos), ['computer'])
            calls = conn.request.call_args_list
            self.assertEqual([c.args[1] for c in calls],
                             ['/api/session', '/api/batch', '/api/media', '/api/batch'])
            self.assertEqual(json.loads(calls[2].args[2])['media'], {'computer': videos[0]['play_url']})
            self.assertEqual(json.loads(calls[3].args[2])['action'], 'ready')
