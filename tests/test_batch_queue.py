import json, sys, tempfile, unittest
from unittest.mock import patch
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from batch_queue import BatchQueue
from replay_errors import Failure

def source(ident):
    return f'https://lms.xjtu.edu.cn/course/32333/learning-activity#/{ident}'

class QueueTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.media = {}
        self.calls = []
        self.q = BatchQueue(self.root, self.media, 'test-model', runner=lambda mode, out:self.calls.append(mode))
    def tearDown(self):
        self.temp.cleanup()
    def test_catalog_upgrades_manual_title_without_resetting_task(self):
        url = source(26)
        title = '示例课 南楼-302 2026-10-10 14:00'
        self.q.add([url, url])
        self.q.action('claim', '26')
        self.q.add([url], {url: title})
        self.q.add([url], {url: '另一标题'})
        jobs = self.q.snapshot()['jobs']
        self.assertEqual(len(jobs), 1)
        self.assertEqual((jobs[0]['title'], jobs[0]['state']), (title, 'connecting'))

    def connect(self, ident='10'):
        self.q.add([source(ident)])
        self.q.action('claim', ident)
        self.media[ident] = {'teacher': 'https://media.xjtu.edu.cn/private?token=SECRET'}
        self.q.action('ready', ident)
    def test_atomic_validation_and_dedup(self):
        with self.assertRaises(ValueError):self.q.add([source('10'), 'https://evil.test/'])
        self.assertEqual(self.q.rows, [])
        self.q.add([source('10'),source('10')])
        self.assertEqual(len(self.q.rows),1)
        with self.assertRaises(ValueError):self.q.add(['https://lms-new.xjtu.edu.cn/zh-Hans/course/1/activity/lesson/2'])
    def test_no_media_not_ready(self):
        self.q.add([source('10')]);self.q.action('claim','10')
        with self.assertRaises(ValueError):self.q.action('ready','10')
    def test_teacher_only_remains_unknown_and_secret_not_saved(self):
        self.connect();self.q.step()
        self.assertEqual(self.calls,['audio','transcribe'])
        self.assertEqual(self.q.rows[0]['computer'],'unknown')
        self.assertEqual(self.q.rows[0]['state'],'review')
        self.assertNotIn('SECRET',self.q.file.read_text(encoding='utf8'))
    def test_computer_only_uses_local_proxy_without_inherited_teacher(self):
        self.q.add([source('10')])
        self.q.action('claim', '10')
        self.media['10'] = {'computer': 'https://media.xjtu.edu.cn/SECRET'}
        self.q.action('ready', '10')
        with patch.dict('os.environ', SIYUAN_TEACHER='stale'), patch('subprocess.run') as run:
            run.return_value.returncode = 0
            self.q.run_stage('audio', self.root / '10')
            env = run.call_args.kwargs['env']
            self.assertNotIn('SIYUAN_TEACHER', env)
            self.assertEqual(env['SIYUAN_COMPUTER'], 'http://127.0.0.1:18768/media/10/computer')
        self.q.step()
        self.assertEqual(self.calls, ['audio', 'frames', 'transcribe'])
        self.assertNotIn('SECRET', self.q.file.read_text(encoding='utf8'))

    def test_dual_and_resume(self):
        self.connect();self.media['10']['computer']='https://media.xjtu.edu.cn/computer'
        folder=self.root/'10'
        for name in ('audio-status.json','transcript-status.json'):(folder/name).write_text('{"complete":true}')
        self.q.step();self.assertEqual(self.calls,['frames'])

    def test_local_failure_does_not_reopen_video(self):
        self.connect()
        self.q.runner=self.q.run_stage
        self.media['10']['computer']='https://media.xjtu.edu.cn/computer'
        (self.root/'10/audio-status.json').write_text('{"complete":true}')
        with patch('batch_queue.subprocess.run') as run:
            run.return_value.returncode=int(Failure.PERMISSION)
            self.q.step()
        row=self.q.snapshot()['jobs'][0]
        self.assertEqual((row['state'],row['failed_stage']),('failed','frames'))
        self.assertIn('文件被占用',row['message'])
        self.assertNotIn('SECRET',self.q.file.read_text(encoding='utf8'))
        self.assertFalse(row['can_transcribe'])
        with self.assertRaises(ValueError):
            self.q.action('transcribe','10')

    def test_resume_only_transcript_after_restart(self):
        self.connect()
        self.q.rows[0]['computer']='present'
        folder=self.root/'10'
        for name in ('audio-status.json','frames-status.json'):
            (folder/name).write_text('{"complete":true}')
        (folder/'audio.ogg').write_bytes(b'fixture')
        (folder/'slides.json').write_text('[]')
        self.q.runner=self.q.run_stage
        with patch('batch_queue.subprocess.run') as run:
            run.return_value.returncode=int(Failure.MODEL_DOWNLOAD)
            self.q.step()
        row=self.q.snapshot()['jobs'][0]
        self.assertIn('模型下载失败',row['message'])
        self.assertTrue(row['can_transcribe'])
        # Older queues didn't store a stage. Keep these eligible if dual inputs exist.
        self.q.rows[0].pop('failed_stage')
        self.q.save()
        q=BatchQueue(self.root,{},'test-model',runner=lambda mode,out:self.calls.append(mode))
        self.assertTrue(q.snapshot()['jobs'][0]['can_transcribe'])
        q.action('retry','10')
        self.assertTrue(q.snapshot()['jobs'][0]['can_transcribe'])
        q.action('transcribe','10')
        with self.assertRaises(ValueError):
            q.action('transcribe','10')
        q.step()
        self.assertEqual(self.calls,['transcribe'])
        self.assertEqual(q.rows[0]['state'],'review')
        self.assertEqual(q.rows[0]['computer'],'present')
        self.assertEqual(q.media,{})

    def test_local_resume_rechecks_files_and_model(self):
        self.connect()
        row=self.q.rows[0]
        row.update(state='failed',failed_stage='transcribe')
        (self.root/'10/audio-status.json').write_text('{"complete":true}')
        self.assertFalse(self.q.can_transcribe(row))
        path=self.root/'10/audio.ogg'
        path.write_bytes(b'fixture')
        self.assertTrue(self.q.can_transcribe(row))
        self.q.model=None
        self.assertFalse(self.q.can_transcribe(row))
        self.q.model='test-model'
        self.q.action('transcribe','10')
        path.unlink()
        self.q.step()
        self.assertEqual(self.calls,[])
        self.assertEqual(row['state'],'failed')
    def test_failure_isolated(self):
        self.connect();self.q.add([source('11')])
        self.q.runner=lambda *args: (_ for _ in ()).throw(RuntimeError('secret url'))
        self.q.step();self.assertEqual(self.q.rows[0]['state'],'queued')
        self.assertEqual(self.q.rows[1]['state'],'queued')
        self.assertNotIn('secret url',self.q.file.read_text(encoding='utf8'))
    def test_three_connections_and_restart(self):
        self.q.add([source('10'),source('11'),source('12'),source('13')]);self.q.action('claim','10')
        self.q.action('claim','11');self.q.action('claim','12')
        with self.assertRaises(ValueError):self.q.action('claim','13')
        q=BatchQueue(self.root,{},'test-model');self.assertEqual(q.rows[0]['state'],'queued')

    def test_processing_does_not_block_connections(self):
        self.connect('10');self.q.active='10';self.q.rows[0]['state']='processing'
        self.q.add([source('11')]);self.q.action('claim','11')
        self.assertEqual(self.q.rows[1]['state'],'connecting')
    def test_refresh_bounded(self):
        self.connect();self.q.runner=lambda *args: (_ for _ in ()).throw(RuntimeError())
        self.q.step();self.assertEqual(self.q.rows[0]['state'],'queued')
        self.q.action('claim','10');self.assertNotIn('10',self.media)
        self.media['10']={'teacher':'https://media.xjtu.edu.cn/new'}
        self.q.action('ready','10');self.q.step()
        self.assertEqual(self.q.rows[0]['state'],'failed')

if __name__=='__main__':unittest.main()
