import argparse
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from subprocess import CompletedProcess

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
import setup_desktop as setup


class DesktopProvisionTests(unittest.TestCase):
    def args(self, folder):
        return argparse.Namespace(app_dir=str(folder/'app'), desktop_dir=str(folder/'desktop'),
            python=sys.executable, reuse_config=None, apply=False, ffmpeg=None, ffprobe=None,
            ego=None, chrome=None, browser=None, sense_model=None, whisper_model=None, deps=None, output=None)

    def test_preview_install_update_keep_task_data(self):
        with tempfile.TemporaryDirectory() as temp:
            args=self.args(Path(temp))
            with patch.object(setup, 'inspect', return_value=(Path(sys.executable).with_name('pythonw.exe'), [])):
                result=setup.provision(args)
                self.assertEqual(result['status'], 'ready_to_install')
                self.assertFalse(Path(args.app_dir).exists())
                args.apply=True
                installed=setup.provision(args)
                self.assertTrue((Path(args.app_dir)/'gui.py').is_file())
                self.assertIn('pythonw.exe',Path(installed['desktop_entry']).read_text(encoding='utf16'))
                queue=Path(args.app_dir)/'data/queue.json'
                queue.write_text('[{"status":"paused"}]',encoding='utf8')
                config=Path(args.app_dir)/'data/config.json'
                value=json.loads(config.read_text(encoding='utf8'));value['route']='1'
                config.write_text(json.dumps(value),encoding='utf8')
                setup.provision(args)
                self.assertEqual(queue.read_text(), '[{"status":"paused"}]')
                self.assertEqual(json.loads(config.read_text(encoding='utf8'))['route'],'1')
                self.assertFalse(installed['end_to_end_verified'])

    def test_refuses_unmanaged_directory_and_foreign_launcher(self):
        with tempfile.TemporaryDirectory() as temp:
            args=self.args(Path(temp));target=Path(args.app_dir)
            target.mkdir();(target/'keep.txt').write_text('keep')
            with self.assertRaises(ValueError):setup.provision(args)
            self.assertEqual((target/'keep.txt').read_text(),'keep')
            args.app_dir=str(Path(temp)/'other');args.apply=True
            desktop=Path(args.desktop_dir);desktop.mkdir()
            entry=desktop/'思源学堂课堂转录助手.vbs';entry.write_text('private',encoding='utf16')
            with patch.object(setup,'inspect',return_value=(Path('pythonw.exe'), [])):
                with self.assertRaises(ValueError):setup.provision(args)
            self.assertEqual(entry.read_text(encoding='utf16'),'private')

    def test_missing_resources_do_not_create_half_install(self):
        with tempfile.TemporaryDirectory() as temp:
            args=self.args(Path(temp));args.apply=True
            with patch.object(setup,'inspect',return_value=(Path('pythonw.exe'), ['missing model'])):
                with self.assertRaisesRegex(ValueError,'missing model'):setup.provision(args)
            self.assertFalse(Path(args.app_dir).exists())

    def test_chrome_default_does_not_require_ego(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);args=self.args(root);args.python=str(root/'python.exe')
            for name in ('pythonw.exe','ffmpeg.exe','ffprobe.exe','chrome.exe'):(root/name).touch()
            model=root/'sense';model.mkdir();(model/'model.int8.onnx').touch();(model/'tokens.txt').touch()
            config={'browser':'chrome','chrome':str(root/'chrome.exe'),'ego':'missing-ego.exe',
                    'ffmpeg':str(root/'ffmpeg.exe'),'ffprobe':str(root/'ffprobe.exe'),
                    'sense_model':str(model),'engine':'auto'}
            with patch.object(setup.subprocess,'run',return_value=CompletedProcess([],0,'{"python_ok":true}','')):
                _,missing=setup.inspect(args,config)
            self.assertFalse(any('ego' in s.lower() for s in missing))
            config['browser']='ego'
            with patch.object(setup.subprocess,'run',return_value=CompletedProcess([],0,'{"python_ok":true}','')):
                _,missing=setup.inspect(args,config)
            self.assertTrue(any('ego' in s.lower() for s in missing))


if __name__=='__main__':unittest.main()
