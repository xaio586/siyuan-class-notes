"""Upgrade checks use a private output directory and an ephemeral loopback port."""
import json
from pathlib import Path
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import patch, Mock

SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'
sys.path.insert(0, str(SCRIPTS))
import service_update as update


def legacy():
    return {'parallel_sync': 3, 'model_configured': True,
            'jobs': [{'id': '40', 'state': 'review', 'source': 'test'}]}


class MigrationTests(unittest.TestCase):
    def test_restart_keeps_chinese_paths_and_spaces(self):
        with TemporaryDirectory() as td:
            check = Path(td)/'课堂 服务.py'
            check.write_text('import json,sys,pathlib\npathlib.Path("args.json").write_text(json.dumps(sys.argv[1:]))',encoding='utf8')
            opts = ['--batch','--root',str(Path(td)/'课堂 笔记'),'--deps','a b','--model','model path']
            entry = ('import sys,pathlib;sys.path.insert(0,sys.argv[1]);import service_update as u;'
                     'u.SERVER=pathlib.Path(sys.argv[2]);u.restart(sys.argv[3:])')
            result = subprocess.run([sys.executable,'-c',entry,str(SCRIPTS),str(check),*opts],cwd=td,
                                    capture_output=True,timeout=10)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertEqual(json.loads((Path(td)/'args.json').read_text()),opts)

    def test_legacy_process_arguments_are_narrowly_scoped(self):
        base = [sys.executable, '-X', 'utf8', 'scripts/serve_lesson.py']
        opts = ['--root', 'work', '--model', 'auto', '--batch']
        folder, args = update._legacy_args(base + opts, SCRIPTS.parent)
        self.assertEqual(folder, SCRIPTS.parent / 'work')
        self.assertEqual(args, ['--batch', '--root', str(folder), '--model', 'auto'])
        for cmd in (base[:-1]+['other.py']+opts, base+opts+['--lesson', '9'],
                    base+opts+['--unknown'], base+opts[:-1], [sys.executable, '-c', 'pass']+opts):
            with self.assertRaises(update.UpdateError):
                update._legacy_args(cmd, SCRIPTS.parent)

    def test_never_migrate_different_process_or_busy_or_different_output(self):
        source = legacy()
        for state in ('ready', 'connecting', 'processing', 'unexpected'):
            source['jobs'][0]['state'] = state
            self.assertEqual(update.describe(source)['state'], 'busy')
            with patch.object(update, 'inspect_service', return_value=source), patch.object(update, 'migrate_legacy') as stop:
                with self.assertRaises(update.UpdateError):
                    update.apply_update(SCRIPTS)
                stop.assert_not_called()
        self.assertEqual(update.describe(None)['state'], 'offline')
        for invalid in ({}, {'jobs': [], 'parallel_sync': 3, 'model_configured': False, 'service': {'name':'other'}}):
            with patch.object(update, '_request', return_value=invalid), patch.object(update, 'migrate_legacy') as stop:
                with self.assertRaises(update.UpdateError):
                    update.apply_update()
                stop.assert_not_called()

    def test_verify_queue_and_recheck_immediately_before_migration(self):
        with TemporaryDirectory() as td:
            folder = Path(td).resolve()
            proc = Mock()
            proc.cmdline.return_value = [sys.executable, str(update.SERVER), '--batch', '--root', str(folder)]
            proc.cwd.return_value = str(SCRIPTS.parent)
            snapshot = legacy()
            fake_psutil = Mock(Error=OSError)
            with patch.dict(sys.modules, psutil=fake_psutil), patch.object(update, '_legacy_listener', return_value=proc) as owner, \
                 patch.object(update, 'validate_files') as validate, patch.object(update, 'inspect_service') as current:
                for root in (folder/'different', folder):
                    with self.assertRaises(update.UpdateError):
                        update.migrate_legacy(snapshot, root)
                proc.terminate.assert_not_called()
                (folder/'batch-queue.json').write_text(json.dumps(snapshot['jobs']), encoding='utf8')
                validate.side_effect = update.UpdateError('failed check')
                with self.assertRaises(update.UpdateError):
                    update.migrate_legacy(snapshot)
                validate.side_effect = None
                current.return_value = legacy()
                current.return_value['jobs'][0]['state'] = 'ready'
                with self.assertRaises(update.UpdateError):
                    update.migrate_legacy(snapshot)
                current.return_value = legacy()
                owner.side_effect = [proc, Mock()]
                with self.assertRaises(update.UpdateError):
                    update.migrate_legacy(snapshot)
                owner.side_effect = None
                proc.terminate.assert_not_called()
                params = update.migrate_legacy(snapshot)
                self.assertEqual(params, ['--batch', '--root', str(folder)])
                proc.terminate.assert_called_once()
                proc.wait.assert_called_once()

    def test_version_match_and_package_conflict(self):
        data = legacy()
        data['service'] = update.ServiceVersion(SCRIPTS, True).info()
        self.assertEqual(update.describe(data)['state'], 'current')
        self.assertEqual(update.describe(data, SCRIPTS.parent)['state'], 'other')
        with patch.object(update, 'inspect_service', return_value=data):
            with self.assertRaises(update.UpdateError):
                update.apply_update(SCRIPTS.parent)


# Server and update client both run on a temporary port. Simulate a disk upgrade
# via a marker; intercept the final exec so tests never leave a background server.
BOOT = """
import sys,pathlib
sys.path.insert(0,sys.argv.pop(1))
import service_update as u, serve_lesson
u.ADDRESS=('127.0.0.1', int(sys.argv.pop(1)))
u.ORIGIN='http://%s:%d'%u.ADDRESS
marker=pathlib.Path(sys.argv.pop(1))
u.build_id=lambda: 'new' if marker.exists() else 'old'
u.restart=lambda args: print('restart confirmed', flush=True)
serve_lesson.main()
"""


class ServiceTests(unittest.TestCase):
    def test_service_upgrade_and_duplicate_launch_protect_active_jobs(self):
        with TemporaryDirectory() as tmp, socket.socket() as probe:
            probe.bind(('127.0.0.1', 0))
            addr = probe.getsockname()
            probe.close()
            root = Path(tmp)
            marker = root/'changed'
            command = [sys.executable, '-X','utf8','-c',BOOT,str(SCRIPTS),str(addr[1]),str(marker),
                       '--batch','--root',tmp,'--model','none']
            with patch.object(update,'ADDRESS',addr),patch.object(update,'ORIGIN','http://%s:%d'%addr):
                proc = subprocess.Popen(command,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
                try:
                    for _ in range(80):
                        if proc.poll() is not None:
                            self.fail(proc.stderr.read().decode())
                        if update.inspect_service():
                            break
                        time.sleep(0.05)
                    self.assertEqual(update.report()['state'],'current')
                    reuse = subprocess.run(command, capture_output=True,timeout=10)
                    self.assertEqual(reuse.returncode,0,reuse.stderr)
                    token = update._request('/api/session')['token']
                    def post(payload, token=token, path='/api/batch'):
                        conn = update.http.client.HTTPConnection(*addr, timeout=5)
                        try:
                            conn.request('POST', path, json.dumps(payload), {'Origin':update.ORIGIN,'X-Session':token})
                            res=conn.getresponse()
                            res.read()
                            return res.status
                        finally:
                            conn.close()
                    reload_path = '/api/service/reload'
                    self.assertEqual(post({},path=reload_path),409)
                    self.assertEqual(post({'action':'add','sources':['https://lms.xjtu.edu.cn/course/1/learning-activity#/40']}),200)
                    self.assertEqual(post({'action':'claim','lesson':'40'}),200)
                    marker.touch()
                    self.assertEqual(update.report()['state'],'busy')
                    self.assertEqual(post({},path=reload_path),409)
                    queue = root/'batch-queue.json'
                    before = queue.read_bytes()
                    duplicate = subprocess.run(command, capture_output=True,timeout=10)
                    self.assertNotEqual(duplicate.returncode,0)
                    self.assertIn('未改动原队列',duplicate.stderr.decode('utf8'))
                    self.assertEqual(queue.read_bytes(),before)
                    self.assertEqual(post({'action':'failed','lesson':'40'}),200)
                    self.assertEqual(update.report()['state'],'available')
                    self.assertEqual(post({},token='no',path=reload_path),403)
                    self.assertEqual(post({'path':'test'},path=reload_path),400)
                    self.assertEqual(post({},path=reload_path),200)
                    stdout,err=proc.communicate(timeout=10)
                    self.assertIn(b'restart confirmed',stdout,err)
                    self.assertEqual(json.loads(queue.read_text(encoding='utf8'))[0]['state'],'failed')
                finally:
                    if proc.poll() is None:
                        proc.terminate()
                    proc.communicate(timeout=5)


if __name__ == '__main__':
    unittest.main()
