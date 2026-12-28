import io
import os
import sys
import unittest
from email.message import Message
from pathlib import Path
from urllib.error import HTTPError, URLError
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
with patch.dict(os.environ, {'SIYUAN_OUTPUT': '.', 'SIYUAN_MEDIA': '{}'}):
    import serve_collection as relay


class MediaRelay(unittest.TestCase):
    def setUp(self):
        self.url = 'https://media.xjtu.edu.cn/video?token=SECRET'
        self.handler = Mock(path='/media/10/teacher', media_errors={},
                            headers={'User-Agent': 'SiyuanClassWorker', 'Range': 'bytes=0-3'})
        self.handler.wfile = io.BytesIO()
        self.src = io.BytesIO(b'data')
        self.src.headers = Message()
        self.src.headers['Content-Type'] = 'video/mp4'
        self.src.status = 206
        self.addCleanup(self.src.close)

    def request(self, responses):
        with patch.dict(relay.MEDIA, {'10': {'teacher': self.url}}), \
             patch.object(relay.urllib.request, 'urlopen', side_effect=responses) as opened, \
             patch.object(relay.time, 'sleep'):
            relay.Handler.do_GET(self.handler)
            return opened

    def test_transient_reset_then_success(self):
        opened = self.request([URLError(ConnectionResetError()), self.src])
        self.assertEqual(opened.call_count, 2)
        self.assertEqual(opened.call_args.args[0].get_header('Range'), 'bytes=0-3')
        self.assertEqual(self.handler.wfile.getvalue(), b'data')
        self.assertFalse(self.handler.media_errors)

    def test_forbidden_redacts_source_and_does_not_retry(self):
        opened = self.request([HTTPError(self.url, 403, self.url, {}, io.BytesIO())])
        self.assertEqual(opened.call_count, 1)
        message = self.handler.media_errors[('10', 'teacher')]
        self.assertIn('403', message)
        self.assertNotIn('SECRET', message)

    def test_html_login_page_is_not_passed_to_ffmpeg(self):
        self.src.headers.replace_header('Content-Type', 'text/html')
        self.request([self.src])
        self.assertIn('网页', self.handler.media_errors[('10', 'teacher')])
        self.assertEqual(self.handler.wfile.getvalue(), b'')
