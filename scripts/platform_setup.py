"""Install a portable skill or inspect local dependencies. No browser/UI automation."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import time
import zipfile
import service_update

ROOT = Path(__file__).resolve().parents[1]
DIRECTORIES = {'codex': '.codex/skills', 'cursor': '.cursor/skills',
               'kimi': '.kimi-code/skills', 'deepseek-harness': '.dsh/skills',
               'qwenwork': '.qwenworkcn/skills', 'generic': '.agents/skills'}
PLATFORMS = [*DIRECTORIES, 'doubao', 'chatgpt']

def files():
    # Deliberate allowlist: never package classroom outputs, credentials or caches.
    for name in ('SKILL.md', 'README.md', 'INSTALL.md', 'update-service.cmd'):
        p = ROOT / name
        if p.is_file():
            yield p, Path(name)
    for folder, suffixes in {'scripts': {'.py'}, 'assets': {'.html', '.js', '.css'},
                             'references': {'.md', '.json'}, 'extension': {'.js', '.json'}}.items():
        for p in sorted((ROOT / folder).rglob('*')):
            if p.is_file() and not p.is_symlink() and p.suffix in suffixes and '__pycache__' not in p.parts:
                yield p, p.relative_to(ROOT)

def destination(platform, home):
    if platform not in DIRECTORIES:
        raise ValueError('该平台请使用技能导入入口，或 --skills-dir 指定客户端确认的技能目录；不猜目录。')
    env_key = {'codex': 'CODEX_HOME', 'kimi': 'KIMI_CODE_HOME', 'deepseek-harness': 'DSH_HOME'}.get(platform)
    if home is None and env_key and os.environ.get(env_key):
        return Path(os.environ[env_key]).expanduser() / 'skills'
    return (Path(home).expanduser() if home else Path.home()) / DIRECTORIES[platform]

def rename_folder(source, target):
    # Windows file scanners may briefly hold newly copied files open.
    for delay in (0.05, 0.15, 0.4, None):
        try:
            return source.rename(target)
        except PermissionError:
            if os.name != 'nt' or delay is None or target.exists():
                raise
            time.sleep(delay)


def install(a):
    base = Path(a.skills_dir).expanduser() if a.skills_dir else destination(a.platform, a.home)
    target = (base / 'siyuan-class-notes').resolve()
    if target == ROOT:
        return {'status': 'already_at_source', 'path': str(target)}
    if target.is_relative_to(ROOT):
        raise ValueError('安装目标不能位于源码包内部。')
    if target.exists() and not a.update:
        raise ValueError('目标技能已存在；如需更新请加 --update，原目录将备份。')
    if target.exists() and not (target / 'SKILL.md').is_file():
        raise ValueError('拒绝覆盖非技能目录。')
    result = {'status': 'planned', 'platform': a.platform, 'path': str(target)}
    if not a.apply:
        return result
    if target.exists() and a.update:
        current = service_update.report(target / 'scripts')
        if current.get('busy') and current['state'] != 'other':
            raise ValueError('批处理任务尚未结束，保留当前安装。请等本批完成后再执行更新。')
        result['service_before_update'] = current
    base = target.parent
    base.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix='siyuan-install-', dir=base))
    backup = None
    try:
        for src, relative in files():
            out = stage / relative
            out.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, out)
        (stage / 'platform.json').write_text(json.dumps({'platform': a.platform}, ensure_ascii=False), encoding='utf8')
        if target.exists():
            # Store backups outside the discovery directory to avoid duplicate skills.
            backup_root = base.parent / 'siyuan-skill-backups'
            backup_root.mkdir(exist_ok=True)
            backup = Path(tempfile.mkdtemp(prefix='previous-', dir=backup_root)) / target.name
            rename_folder(target, backup)
        try:
            rename_folder(stage, target)
        except Exception:
            if backup:
                rename_folder(backup, target)
            raise
    finally:
        if stage.exists():
            shutil.rmtree(stage)
    result.update(status='installed', backup=str(backup) if backup else None,
                  next='在目标客户端新建会话，调用 siyuan-class-notes 并读取 references/platforms.md。')
    if a.update:
        result['service_check'] = [sys.executable, str(target / 'scripts' / 'service_update.py')]
        result['next'] = '检查本机服务。新版可在批处理页应用更新，旧版需在原安装目录运行 service_update.py --apply。核对服务与队列后再确认升级完成。'
    return result

def doctor(a):
    packages = {'PPT': 'pptx', 'images': 'PIL', 'frames': 'cv2', 'arrays': 'numpy', 'ASR': 'faster_whisper'}
    return {'platform': a.platform, 'python_ok': sys.version_info >= (3, 10),
            'service': service_update.report(), 'legacy_migration_available': importlib.util.find_spec('psutil') is not None,
            'python': sys.executable, 'ffmpeg': shutil.which('ffmpeg'), 'ffprobe': shutil.which('ffprobe'),
            'packages': {k: importlib.util.find_spec(v) is not None for k, v in packages.items()},
            'model_path_exists': bool(a.model and Path(a.model).exists()),
            'agent_checks_required': ['授权浏览器可用', '工作目录可读写', '图片查看工具可用',
                                      '学校登录及指定回放可访问', '电脑路存在/不存在/未知',
                                      '若需要网页更新按钮，核实 Edge/Chrome 扩展握手及本机服务'],
            'end_to_end_verified': False}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('action', choices=['install', 'doctor', 'pack'])
    p.add_argument('--platform', choices=PLATFORMS, default='generic')
    p.add_argument('--home', help='Override home for portable/test installs')
    p.add_argument('--skills-dir', help='Client-confirmed skills parent directory')
    p.add_argument('--apply', action='store_true', help='Perform install; otherwise show destination only')
    p.add_argument('--update', action='store_true')
    p.add_argument('--model')
    p.add_argument('--out')
    a = p.parse_args()
    try:
        if a.action == 'install':
            result = install(a)
        elif a.action == 'doctor':
            result = doctor(a)
        else:
            if not a.out:
                p.error('pack requires --out')
            out = Path(a.out)
            out.parent.mkdir(parents=True, exist_ok=True)
            with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
                for src, relative in files():
                    z.write(src, 'siyuan-class-notes/' + relative.as_posix())
                z.writestr('siyuan-class-notes/platform.json', json.dumps({'platform': a.platform}))
            result = {'status': 'packed', 'path': str(out), 'platform': a.platform,
                      'note': '标准 Skill ZIP；不是平台商店插件，也未经过平台审核。'}
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (ValueError, OSError) as e:
        p.exit(1, str(e) + '\n')

if __name__ == '__main__':
    main()
