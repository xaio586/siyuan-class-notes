"""Small local utilities. No service, API key, or model download."""
import json
import os
from pathlib import Path
import re
import shutil
import time

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'data'
VERSION = '0.2.0'


def atomic_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf8')
    for _ in range(30):
        try:
            tmp.replace(path)
            return
        except PermissionError:
            time.sleep(.1)
    raise OSError('文件暂时被占用，请稍后重试；原有记录仍保留。')


def read_json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding='utf-8-sig'))
    except (OSError, ValueError):
        return default


def safe_name(value):
    value = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_', str(value)).strip(' .')[:90]
    if not value:
        return '未命名课程'
    if re.fullmatch(r'(?i)(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])', value):
        value = '_' + value
    return value


def source_ids(source):
    match = re.fullmatch(r'https://lms\.xjtu\.edu\.cn/course/(\d+)/learning-activity(?:/)?#/(\d+)(?:\?[^#]*)?', source.strip())
    if not match:
        raise ValueError('请粘贴思源学堂的课堂回放入口链接（不是媒体地址）。')
    return match.group(1), match.group(2)


def media_allowed(url):
    from urllib.parse import urlsplit
    try:
        u = urlsplit(url)
        return (u.scheme == 'https' and bool(u.hostname) and
                (u.hostname == 'xjtu.edu.cn' or u.hostname.endswith('.xjtu.edu.cn')) and
                not u.username and not u.password and u.port in (None, 443))
    except ValueError:
        return False


def redact(error):
    message = str(error)
    message = re.sub(r'https?://[^\s\"\']+', '[学校临时链接已隐藏]', message)
    message = re.sub(r'eyJ[A-Za-z0-9_.-]+', '[认证信息已隐藏]', message)
    return message[:400]


def find_media_binary(name):
    selected = shutil.which(name)
    if selected:
        p = Path(selected)
        shim = Path(os.environ.get('ProgramData', 'C:/ProgramData')) / 'chocolatey/bin'
        if p.parent.resolve() == shim.resolve():
            actual = shim.parent / 'lib/ffmpeg/tools/ffmpeg/bin' / (name + '.exe')
            if actual.is_file():
                return str(actual)
            raise FileNotFoundError('找不到真实的 FFmpeg 程序，已拒绝使用会弹窗的包装程序。')
        return str(p)
    raise FileNotFoundError('未找到 ' + name + '，请在设置中指定已有程序。')


def default_config():
    binaries = {}
    for name in ('ffmpeg', 'ffprobe'):
        try: binaries[name] = find_media_binary(name)
        except FileNotFoundError: binaries[name] = ''
    candidates = [Path.home() / 'models', ROOT / 'models']
    if os.environ.get('SIYUAN_MODEL_HOME'):
        candidates.insert(0, Path(os.environ['SIYUAN_MODEL_HOME']))
    sense = next((p for base in candidates if base.exists() for p in sorted(base.glob('sherpa-onnx-sense-voice-*-int8-*'), reverse=True)
                  if (p / 'model.int8.onnx').exists() and (p / 'tokens.txt').exists()), None)
    whisper = next((p for base in candidates if base.exists() for p in [base / 'faster-whisper-large-v3-turbo', base / 'faster-whisper-small']
                    if (p / 'model.bin').exists()), None)
    ego = shutil.which('ego-browser') or str(Path.home() / '.local/share/ego/active_version_dir/ego-browser.exe')
    chrome_candidates = [Path(os.environ.get(base, ''))/'Google/Chrome/Application/chrome.exe'
                         for base in ('PROGRAMFILES','PROGRAMFILES(X86)','LOCALAPPDATA')]
    chrome = shutil.which('chrome') or next((str(p) for p in chrome_candidates if p.is_file()), '')
    return {'output': str(Path.home() / 'Documents/思源课堂文字稿'), 'ego': ego, 'chrome':chrome, 'browser':'chrome',
            **binaries,
            'sense_model': str(sense or ''), 'whisper_model': str(whisper or ''),
            'engine': 'auto', 'threads': min(6, max(2, (os.cpu_count() or 4) // 2)),
            'route': 'auto', 'version': VERSION}


def load_config():
    defaults = default_config()
    defaults.update(read_json(DATA / 'config.json', {}) or {})
    return defaults


def timestamp(seconds, srt=False):
    ms = max(0, round(float(seconds) * 1000))
    h, remainder = divmod(ms, 3600000)
    m, remainder = divmod(remainder, 60000)
    s, millis = divmod(remainder, 1000)
    return f'{h:02d}:{m:02d}:{s:02d}' + (f',{millis:03d}' if srt else '')
