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
        p = subprocess.run([sys.executable, '-X', 'utf8', str(SCRIPT), *map(str,args)], capture_output=True, text=True, encoding='utf8')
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
                for f in ['SKILL.md','INSTALL.md','scripts/platform_setup.py','scripts/setup_desktop.py',
                          'desktop/transcriber/app.pyw','desktop/transcriber/theme.py','desktop/transcriber/chrome_driver.py',
                          'references/local-assistant.md','assets/classroom-themes.js','extension/manifest.json']:
                    self.assertIn('siyuan-class-notes/'+f,names)
                self.assertFalse(any('/output/' in n or n.endswith(('.ogg','.mp4','.env')) for n in names))
                self.assertFalse(any('/transcriber/data/' in n or '/transcriber/vendor/' in n or '/transcriber/models/' in n for n in names))

if __name__ == '__main__':
    unittest.main()
