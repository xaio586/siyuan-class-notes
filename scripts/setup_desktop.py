"""Provision the Skill's local Windows companion; never invoke an Agent or download models."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

from platform_setup import ROOT, DESKTOP_FILES

MARKER = '.siyuan-desktop.json'
LAUNCHER_MARKER = "' Siyuan Class Notes local companion"


def read(path):
    try:
        return json.loads(Path(path).read_text(encoding='utf-8-sig'))
    except (OSError, ValueError):
        return {}


def desktop_folder():
    if os.name == 'nt':
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders') as key:
            return Path(os.path.expandvars(winreg.QueryValueEx(key, 'Desktop')[0]))
    return Path.home() / 'Desktop'


def config_for(a, target):
    config = {'engine':'auto', 'browser':'chrome', 'threads':min(6, max(2, (os.cpu_count() or 4)//2)), 'route':'auto',
              'output':str(Path.home()/'Documents/思源课堂文字稿'), 'deps':''}
    config.update(read(target/'data/config.json'))
    if a.reuse_config:
        config.update(read(a.reuse_config))
    for key in ('ffmpeg', 'ffprobe', 'ego', 'chrome', 'browser', 'sense_model', 'whisper_model', 'deps', 'output'):
        supplied = getattr(a, key)
        if supplied:
            config[key] = supplied if key=='browser' else str(Path(supplied).expanduser().resolve())
    for key in ('ffmpeg', 'ffprobe'):
        if not config.get(key):
            executable = shutil.which(key)
            if executable and Path(executable).parent.name.lower() == 'bin' and Path(executable).parent.parent.name.lower() == 'chocolatey':
                executable = str(Path(executable).parent.parent/'lib/ffmpeg/tools/ffmpeg/bin'/(key+'.exe'))
            config[key] = executable or ''
    if not config.get('ego'):
        config['ego'] = shutil.which('ego-browser') or str(Path.home()/'.local/share/ego/active_version_dir/ego-browser.exe')
    if not config.get('chrome'):
        paths = [Path(os.environ.get(base,''))/'Google/Chrome/Application/chrome.exe' for base in ('PROGRAMFILES','PROGRAMFILES(X86)','LOCALAPPDATA')]
        config['chrome'] = shutil.which('chrome') or next((str(p) for p in paths if p.is_file()), '')
    bases = [Path.home()/'models', ROOT/'models']
    if os.environ.get('SIYUAN_MODEL_HOME'):
        bases.insert(0, Path(os.environ['SIYUAN_MODEL_HOME']))
    if not config.get('sense_model'):
        config['sense_model'] = next((str(p) for base in bases if base.is_dir() for p in sorted(base.glob('sherpa-onnx-sense-voice-*-int8-*'), reverse=True)
                                     if (p/'model.int8.onnx').is_file() and (p/'tokens.txt').is_file()), '')
    if not config.get('whisper_model'):
        config['whisper_model'] = next((str(base/name) for base in bases for name in ('faster-whisper-large-v3-turbo', 'faster-whisper-small')
                                       if (base/name/'model.bin').is_file()), '')
    return config


def inspect(a, config):
    python = Path(a.python).resolve()
    pythonw = python.with_name('pythonw.exe')
    missing = []
    if os.name != 'nt': missing.append('桌面助手当前仅支持 Windows')
    if not pythonw.is_file(): missing.append('所选 Python 缺少同目录 pythonw.exe')
    for key in ('ffmpeg', 'ffprobe', config.get('browser','chrome')):
        if not config.get(key) or not Path(config[key]).is_file(): missing.append('未找到 '+key+'，请显式指定已有程序')
    sense = bool(config.get('sense_model') and (Path(config['sense_model'])/'model.int8.onnx').is_file()
                 and (Path(config['sense_model'])/'tokens.txt').is_file())
    whisper = bool(config.get('whisper_model') and (Path(config['whisper_model'])/'model.bin').is_file())
    if config.get('engine') == 'sense': whisper = False
    if config.get('engine') == 'whisper': sense = False
    if not sense and not whisper: missing.append('未找到可用本地模型；指定 --sense-model 或 --whisper-model')
    engine = 'sense' if sense else 'whisper'
    config['engine'] = config.get('engine', 'auto')
    script = ('import sys,json;sys.path.insert(0,sys.argv[1]);import tkinter,numpy;'
              + ('import playwright.sync_api;' if config.get('browser','chrome')=='chrome' else '')
              + ('import sherpa_onnx;' if engine == 'sense' else 'import faster_whisper,ctranslate2;')
              + 'print(json.dumps({"python_ok":sys.version_info>=(3,10)}))')
    try:
        p = subprocess.run([str(python), '-X', 'utf8', '-c', script, config.get('deps') or str(ROOT/'desktop/transcriber/vendor')],
                           capture_output=True, text=True, encoding='utf8', timeout=40,
                           **({'creationflags':subprocess.CREATE_NO_WINDOW} if os.name=='nt' else {}))
        if p.returncode or not json.loads(p.stdout)['python_ok']:
            missing.append('所选 Python 缺少 Tk/numpy/所选识别引擎或 Chrome 所需 playwright，或 Python 低于 3.10；复用 --deps 或安装 requirements')
    except (OSError, ValueError, subprocess.TimeoutExpired):
        missing.append('无法验证所选 Python 及识别依赖')
    return pythonw, missing


def provision(a):
    target = Path(a.app_dir).expanduser().resolve()
    source = ROOT/'desktop/transcriber'
    if target == ROOT or target.is_relative_to(ROOT) or ROOT.is_relative_to(target):
        raise ValueError('桌面程序目录须位于 Skill 目录以外，避免更新技能影响本地程序。')
    if target.exists() and any(target.iterdir()) and not (target/MARKER).is_file():
        raise ValueError('目标不是本工具管理的目录；请选择空目录，现有资料不会被覆盖。')
    config = config_for(a, target)
    pythonw, missing = inspect(a, config)
    entry = Path(a.desktop_dir).expanduser().resolve()/'思源学堂课堂转录助手.vbs'
    result = {'status':'needs_setup' if missing else 'ready_to_install', 'app_dir':str(target),
              'desktop_entry':str(entry), 'missing':missing, 'agent_required_daily':False,
              'models_downloaded':False, 'end_to_end_verified':False}
    if not a.apply: return result
    if missing: raise ValueError('；'.join(missing))
    if entry.exists() and LAUNCHER_MARKER not in entry.read_text(encoding='utf16', errors='replace'):
        raise ValueError('同名桌面入口不是本工具生成的，请使用其他 --desktop-dir；未覆盖。')
    for name in DESKTOP_FILES:
        if not (source/name).is_file(): raise ValueError('Skill 缺少桌面源码：'+name+'，请重新下载完整技能包')
    target.mkdir(parents=True, exist_ok=True)
    for name in DESKTOP_FILES:
        shutil.copy2(source/name, target/name)
    (target/'data').mkdir(exist_ok=True)
    (target/'data/config.json').write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding='utf8')
    (target/MARKER).write_text(json.dumps({'source':'siyuan-class-notes', 'schema':1}), encoding='utf8')
    # VBS uses a fixed program and paths; no terminal, shell command interpolation or Agent.
    quote = lambda value: '"'+str(value).replace('"','""')+'"'
    launcher = '\r\n'.join([LAUNCHER_MARKER, 'Option Explicit', 'Dim shell, command',
        'Set shell = CreateObject("WScript.Shell")', 'shell.CurrentDirectory = '+quote(target),
        'command = Chr(34) & '+quote(pythonw)+' & Chr(34) & " " & Chr(34) & '+quote(target/'app.pyw')+' & Chr(34)',
        'shell.Run command, 1, False', ''])
    (target/'启动助手.vbs').write_text(launcher, encoding='utf16')
    entry.parent.mkdir(parents=True, exist_ok=True)
    entry.write_text(launcher, encoding='utf16')
    result.update(status='installed', next='双击桌面入口，在所选浏览器中本人登录后选择回放；首次真实转录仍需验证。')
    return result


def main():
    if hasattr(sys.stdout, 'reconfigure'): sys.stdout.reconfigure(encoding='utf8')
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--apply', action='store_true')
    p.add_argument('--app-dir', default=str(Path(os.environ.get('LOCALAPPDATA', Path.home()))/'SiyuanTranscriber'))
    p.add_argument('--desktop-dir', default=str(desktop_folder()))
    p.add_argument('--python', default=sys.executable)
    p.add_argument('--reuse-config', help='Explicit existing local assistant config; not credentials')
    p.add_argument('--browser', choices=['chrome','ego'])
    for key in ('ffmpeg','ffprobe','ego','chrome','sense-model','whisper-model','deps','output'):
        p.add_argument('--'+key)
    try:
        print(json.dumps(provision(p.parse_args()), ensure_ascii=False, indent=2))
    except (OSError, ValueError) as error:
        p.exit(1, str(error)+'\n')


if __name__ == '__main__': main()
