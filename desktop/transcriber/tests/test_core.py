import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import atomic_json, media_allowed, safe_name, source_ids, timestamp, redact, find_media_binary
from exports import export_files
from processes import Job, hidden_options


class CoreTests(unittest.TestCase):
    def test_source_and_media_scope(self):
        self.assertEqual(source_ids('https://lms.xjtu.edu.cn/course/1/learning-activity#/2'),('1','2'))
        for value in ('https://evil.test/','file:///C:/secret','https://lms.xjtu.edu.cn.evil.test/course/1/learning-activity#/2'):
            with self.assertRaises(ValueError):source_ids(value)
        self.assertTrue(media_allowed('https://review-class.xjtu.edu.cn/a.mp4?token=temporary'))
        for value in ('http://127.0.0.1/','https://evilxjtu.edu.cn/a','https://lms.xjtu.edu.cn:8888/a','https://user:pass@lms.xjtu.edu.cn/a'):
            self.assertFalse(media_allowed(value))

    def test_names_times_and_redaction(self):
        self.assertEqual(safe_name('CON'),'_CON')
        self.assertNotIn('/',safe_name('课程/一:二'))
        self.assertEqual(timestamp(3600.123,True),'01:00:00,123')
        self.assertNotIn('secret',redact('failed https://rms-v5.xjtu.edu.cn/a?token=secret'))
        with patch('common.shutil.which', return_value=sys.executable):
            self.assertEqual(find_media_binary('ffmpeg'), sys.executable)

    def test_four_exports_preserve_speech_and_valid_srt(self):
        with tempfile.TemporaryDirectory() as temp:
            lesson={'id':'1','course':'测试/课程','date':'2026-10-17','time':'08:00',
                    'source':'https://lms.xjtu.edu.cn/course/1/learning-activity#/1'}
            rows=[{'start':0,'end':1.5,'text':''},{'start':1.5,'end':30,'text':'保留原话，不总结、不删减。'},{'start':30,'end':31,'text':'第二句话。'}]
            paths=export_files({'output':temp},lesson,rows,'test',31)
            self.assertEqual(len(paths),4)
            plain=Path(paths[0]).read_text(encoding='utf-8-sig')
            self.assertEqual(plain.strip(),'保留原话，不总结、不删减。\n\n第二句话。')
            srt=Path(paths[2]).read_text(encoding='utf-8-sig')
            self.assertIn('00:00:01,500 --> 00:00:30,000',srt)
            self.assertNotIn('未识别',srt)
            self.assertEqual(json.loads(Path(paths[3]).read_text(encoding='utf8'))['segments'],rows)

    def test_atomic_checkpoint_survives_update(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/'state.json';atomic_json(path,{'end':20});atomic_json(path,{'end':40})
            self.assertEqual(json.loads(path.read_text())['end'],40)
            self.assertFalse(path.with_suffix('.json.tmp').exists())

    @unittest.skipUnless(os.name=='nt','Windows Job Object test')
    def test_cancel_scoped_tree_without_killing_other_job(self):
        with tempfile.TemporaryDirectory() as temp:
            root=str(Path(__file__).resolve().parents[1])
            jobs=[Job(),Job()];processes=[]
            k=ctypes.WinDLL('kernel32',use_last_error=True)
            k.OpenProcess.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.DWORD];k.OpenProcess.restype=wintypes.HANDLE
            k.WaitForSingleObject.argtypes=[wintypes.HANDLE,wintypes.DWORD];k.CloseHandle.argtypes=[wintypes.HANDLE]
            handles=[]
            try:
                for i,job in enumerate(jobs):
                    marker=str(Path(temp)/f'{i}.json')
                    code=('import sys,time,json,subprocess,ctypes;sys.path.insert(0,'+repr(root)+');from processes import join_job,hidden_options;'
                          'join_job('+repr(job.name)+');p=subprocess.Popen([sys.executable,"-c","import time;time.sleep(600)"],**hidden_options());'
                          'open('+repr(marker)+',"w").write(json.dumps({"pid":p.pid,"console":ctypes.windll.kernel32.GetConsoleWindow()}));time.sleep(600)')
                    process=subprocess.Popen([sys.executable,'-c',code],**hidden_options());processes.append(process)
                    deadline=time.monotonic()+10
                    while not Path(marker).exists() and time.monotonic()<deadline:time.sleep(.05)
                    value=json.loads(Path(marker).read_text());self.assertEqual(value['console'],0)
                    handle=k.OpenProcess(0x100000,False,value['pid']);self.assertTrue(handle);handles.append(handle)
                jobs[0].close();processes[0].wait(timeout=5)
                self.assertEqual(k.WaitForSingleObject(handles[0],5000),0)
                self.assertIsNone(processes[1].poll())
                self.assertEqual(k.WaitForSingleObject(handles[1],0),258)
            finally:
                for job in jobs:job.close()
                for process in processes:process.wait(timeout=5)
                for handle in handles:k.CloseHandle(handle)


if __name__=='__main__':unittest.main(verbosity=2)
