import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts/platform_setup.py'

class InstallationTests(unittest.TestCase):
    def call(self, *args, ok=True):
        # Installation tests must not query a real user's running service.
        isolated = ('import sys,runpy,pathlib;sys.path.insert(0,str(pathlib.Path(sys.argv[1]).parent));'
                    'import service_update;service_update.inspect_service=lambda:None;'
                    'sys.argv=sys.argv[1:];runpy.run_path(sys.argv[0],run_name="__main__")')
        p = subprocess.run([sys.executable, '-X', 'utf8', '-c',isolated,str(SCRIPT), *map(str,args)], capture_output=True, text=True, encoding='utf8')
        self.assertEqual(p.returncode == 0, ok, p.stderr)
        return json.loads(p.stdout) if ok else p.stderr

    def test_targets_dry_run_install_and_backup(self):
        targets={'codex':'.codex','cursor':'.cursor','kimi':'.kimi-code',
                 'deepseek-harness':'.dsh','qwenwork':'.qwenworkcn','generic':'.agents'}
        with tempfile.TemporaryDirectory() as home:
            for platform, folder in targets.items():
                args=['install','--platform',platform,'--home',home]
                target=Path(home)/folder/'skills/siyuan-class-notes'
                self.assertEqual(Path(self.call(*args)['path']),target.resolve())
                self.assertFalse(target.exists())
                self.call(*args,'--apply')
                self.assertTrue((target/'assets/classroom-themes.js').exists())
                self.assertEqual(json.loads((target/'platform.json').read_text())['platform'],platform)
                self.call(*args,'--apply',ok=False)
                (target/'user-note.txt').write_text('preserve')
                updated=self.call(*args,'--apply','--update')
                self.assertEqual(Path(updated['service_check'][-1]),target/'scripts/service_update.py')
                self.assertEqual((Path(updated['backup'])/'user-note.txt').read_text(),'preserve')

    def test_unknown_directory_is_not_guessed(self):
        self.call('install','--platform','doubao',ok=False)
        self.call('install','--platform','chatgpt',ok=False)

    def test_pack_assets_and_excludes_private_outputs(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/'skill.zip'
            self.call('pack','--platform','doubao','--out',out)
            with zipfile.ZipFile(out) as z:
                names=z.namelist()
                self.assertIn('siyuan-class-notes/scripts/service_update.py',names)
                self.assertIn('siyuan-class-notes/update-service.cmd',names)
                for f in ['SKILL.md','INSTALL.md','scripts/platform_setup.py','scripts/asr_models.py','scripts/replay_errors.py','scripts/school_catalog.py','assets/classroom-themes.js','assets/classroom-zoom.js','extension/manifest.json','extension/class-catalog.js']:
                    self.assertIn('siyuan-class-notes/'+f,names)
                self.assertFalse(any('/output/' in n or n.endswith(('.ogg','.mp4','.env')) for n in names))

if __name__ == '__main__':
    unittest.main()
