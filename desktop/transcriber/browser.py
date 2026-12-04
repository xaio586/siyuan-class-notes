import json
import os
import subprocess
import threading
import uuid
from pathlib import Path
import queue
import sys
from common import ROOT, DATA, atomic_json, read_json, redact
from processes import popen, Job


class LoginRequired(RuntimeError):
    pass


class Browser:
    def __init__(self, config):
        self.config = config
        self.lock = threading.Lock()
        self.process = None
        self.chrome_process = None
        self.chrome_job = None
        self.client_id = read_json(DATA / 'client.json', {}).get('id') or uuid.uuid4().hex[:12]
        atomic_json(DATA / 'client.json', {'id': self.client_id})

    def call(self, action, **values):
        with self.lock:
            if self.config.get('browser', 'chrome') == 'chrome':
                return self._chrome_call(action, values)
            atomic_json(DATA / 'browser-request.json', {'action':action, 'client_id':self.client_id, **values})
            url = (ROOT / 'browser_driver.mjs').as_uri()
            env = {k:v for k,v in os.environ.items() if not k.upper().startswith(('CODEX', 'OPENAI', 'ANTHROPIC'))}
            self.process = popen([self.config['ego'], 'nodejs', '-e', f"await import('{url}')"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
            try:
                stdout, stderr = self.process.communicate(timeout=240 if action == 'recordings' else 100)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.communicate()
                raise RuntimeError('学校页面等待超时，请在浏览器确认登录后重试。')
            finally:
                self.process = None
            # Raw output may contain temporary URLs. Never persist it to a log.
            # Ego's console.log is routed to stderr when its CLI is piped.
            lines = (stdout + b'\n' + stderr).decode('utf8', errors='replace').splitlines()
            results = [line.split('SIYUAN_APP_RESULT:',1)[1] for line in lines if 'SIYUAN_APP_RESULT:' in line]
            if not results:
                raise RuntimeError('浏览器连接暂时不可用，请确认 Ego 已启动，然后重试。')
            value = json.loads(results[-1])
            if not value.get('ok'):
                if value.get('needs_login'): raise LoginRequired(value.get('error','请先在浏览器登录学校。'))
                raise RuntimeError(value.get('error', '浏览器读取失败'))
            return value

    def _chrome_call(self, action, values):
        process = self.chrome_process
        if not process or process.poll() is not None:
            if process:
                for pipe in (process.stdin, process.stdout):
                    if pipe:pipe.close()
            if self.chrome_job:self.chrome_job.close();self.chrome_job=None
            if action == 'close': return {'ok':True}
            self.chrome_job = Job()
            env = {k:v for k,v in os.environ.items() if not k.upper().startswith(('CODEX','OPENAI','ANTHROPIC'))}
            env.update(PYTHONIOENCODING='utf-8', PYTHONUTF8='1')
            python = str(Path(sys.executable).with_name('python.exe'))
            process = self.chrome_process = popen([python, str(ROOT/'chrome_driver.py'), '--job', self.chrome_job.name],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env)
            responses = self.chrome_responses = queue.Queue()
            def read_results():
                try:
                    for raw in process.stdout:
                        try: responses.put(json.loads(raw.decode('utf8')))
                        except (ValueError, UnicodeError): pass
                finally: responses.put(None)
            threading.Thread(target=read_results, daemon=True).start()
        try:
            process.stdin.write((json.dumps({'action':action, 'values':values, 'config':self.config}, ensure_ascii=False)+'\n').encode('utf8'))
            process.stdin.flush()
            value = self.chrome_responses.get(timeout=240 if action=='recordings' else 100)
            if value is None: raise RuntimeError('Chrome 连接已停止；请确认已安装 Chrome 和 playwright，然后重试。')
            if not value.get('ok'):
                if value.get('needs_login'): raise LoginRequired(value.get('error','请先在 Chrome 登录学校。'))
                raise RuntimeError(value.get('error','Chrome 读取失败'))
            return value
        except queue.Empty:
            self.cancel()
            raise RuntimeError('Chrome 页面等待超时，请确认学校登录后重试。')
        except (BrokenPipeError, OSError):
            self.cancel()
            raise RuntimeError('Chrome 连接已关闭，请重新刷新课程。')
        finally:
            if action == 'close':
                if self.chrome_job:self.chrome_job.close();self.chrome_job=None
                for pipe in (process.stdin, process.stdout):
                    if pipe:pipe.close()
                self.chrome_process = None

    def cancel(self):
        if self.chrome_job:self.chrome_job.close();self.chrome_job=None
        self.chrome_process = None
        if self.process and self.process.poll() is None:
            self.process.kill()

    def close(self):
        try:
            if self.config.get('browser','chrome') != 'chrome' and self.chrome_process:
                with self.lock:self._chrome_call('close', {})
            return self.call('close')
        except Exception:
            return None
