import json
import os
import subprocess
import threading
import uuid
from common import ROOT, DATA, atomic_json, read_json, redact
from processes import popen


class Browser:
    def __init__(self, config):
        self.config = config
        self.lock = threading.Lock()
        self.process = None
        self.client_id = read_json(DATA / 'client.json', {}).get('id') or uuid.uuid4().hex[:12]
        atomic_json(DATA / 'client.json', {'id': self.client_id})

    def call(self, action, **values):
        with self.lock:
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
                raise RuntimeError(value.get('error', '浏览器读取失败'))
            return value

    def cancel(self):
        if self.process and self.process.poll() is None:
            self.process.kill()

    def close(self):
        try:
            return self.call('close')
        except Exception:
            return None
