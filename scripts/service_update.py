"""Check the local classroom service, or explicitly update an idle instance.

The browser can only request a reload of this installation. The optional
one-time migration of a legacy process is available exclusively on the CLI.
"""
import argparse
import hashlib
import http.client
import json
import os
from pathlib import Path
import subprocess
import sys
import time

SCRIPTS = Path(__file__).resolve().parent
SERVER = SCRIPTS / 'serve_lesson.py'
ADDRESS = ('127.0.0.1', 18768)
ORIGIN = 'http://%s:%d' % ADDRESS
PRODUCT = 'siyuan-class-notes'
VERSION = '1.4.1'
MODULES = ('serve_lesson', 'service_update', 'batch_queue', 'school_catalog',
           'reader_library', 'serve_collection', 'replay_errors')


class UpdateError(Exception):
    pass


def path_key(folder):
    return hashlib.sha256(os.path.normcase(str(Path(folder).resolve())).encode()).hexdigest()[:24]


def build_id():
    digest = hashlib.sha256()
    for module in MODULES:
        digest.update((SCRIPTS / (module + '.py')).read_bytes().replace(b'\r\n', b'\n'))
    return digest.hexdigest()[:20]


def busy(jobs):
    return any(row.get('state') not in ('queued', 'review', 'failed') for row in jobs)


def validate_files(folder):
    # Only check the fixed entry point of this package. No command line,
    # filenames or configuration from a browser request are ever executed.
    try:
        result = subprocess.run([sys.executable, '-B', '-X', 'utf8', str(SERVER),
                                 '--batch', '--root', str(folder), '--check'],
                                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, timeout=12)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise UpdateError('无法检查新版服务，已保留原进程。') from exc
    if result.returncode:
        raise UpdateError('新版服务或原队列检查失败，请检查技能包是否完整。原进程继续运行。')


class ServiceVersion:
    def __init__(self, folder, batch):
        self.folder = folder
        self.batch = batch
        self.build = build_id()
        self.restarting = False

    def info(self):
        try:
            disk = build_id()
        except OSError:
            disk = None  # installation may be in the middle of a directory swap
        return {'name': PRODUCT, 'version': VERSION, 'build': self.build,
                'package': path_key(SCRIPTS), 'output': path_key(self.folder),
                'batch': self.batch, 'restarting': self.restarting,
                'update_available': self.batch and bool(disk) and disk != self.build}

    def request_reload(self, queue):
        # The HTTP handler also serializes queue changes under this lock.
        with queue.lock:
            if self.restarting:
                raise UpdateError('服务正在更新，请稍候。')
            if queue.active or busy(queue.rows):
                raise UpdateError('还有课堂在连接或处理，请等本批结束后再更新。')
            if not self.info()['update_available']:
                raise UpdateError('尚未检测到完整的新服务文件，请先更新当前技能目录。')
            target = build_id()
            validate_files(self.folder)
            if target != build_id():
                raise UpdateError('技能包文件正在变化，请等安装完成后重试。')
            self.restarting = True


def _request(path, session=None):
    conn = http.client.HTTPConnection(*ADDRESS, timeout=16 if session else 4)
    try:
        headers = {}
        if session:
            headers = {'X-Session': session, 'Origin': ORIGIN, 'Content-Type': 'application/json'}
        conn.request('POST' if session else 'GET', path, b'{}' if session else None, headers)
        response = conn.getresponse()
        if response.status != 200:
            raise UpdateError('本机服务未接受请求，请确认版本和任务状态。')
        data = json.loads(response.read(16 * 1024 * 1024))
        if not isinstance(data, dict):
            raise UpdateError('18768 端口响应不符合课堂服务格式。')
        return data
    except ConnectionRefusedError:
        if not session and path == '/api/batch':
            return None
        raise UpdateError('服务连接已变化，请重试。')
    except (OSError, ValueError, http.client.HTTPException) as exc:
        raise UpdateError('18768 端口响应异常，未停止任何程序。') from exc
    finally:
        conn.close()


def inspect_service():
    data = _request('/api/batch')
    if data is None:
        return None
    jobs = data.get('jobs')
    service = data.get('service')
    if (data.get('parallel_sync') != 3 or not isinstance(data.get('model_configured'), bool)
            or not isinstance(jobs, list) or not all(isinstance(row, dict) for row in jobs)
            or (service is not None and (not isinstance(service, dict) or service.get('name') != PRODUCT))):
        raise UpdateError('18768 端口由其他程序使用，未停止任何程序。')
    return data


def describe(data, scripts=SCRIPTS):
    if data is None:
        return {'state': 'offline', 'message': '批处理服务未启动。'}
    service = data.get('service') or {}
    result = {'version': service.get('version', '旧版'), 'jobs': len(data['jobs']),
              'busy': busy(data['jobs']), 'dual_site': isinstance(data.get('courses'), dict)}
    if service and (service.get('package') != path_key(scripts) or not service.get('batch')):
        return dict(result, state='other', message='正在运行另一份安装或单节服务，请核对启动目录。')
    if service.get('restarting'):
        return dict(result, state='restarting', message='服务正在更新，请稍后再检查。')
    if service and not service.get('update_available'):
        return dict(result, state='current', message='这份安装的服务已在运行。')
    if result['busy']:
        return dict(result, state='busy', message='还有任务在连接或处理，请等本批完成后再更新。')
    if service:
        return dict(result, state='available', message='请在批处理页点击「应用服务更新」。')
    return dict(result, state='legacy', message='旧服务仍在运行。请在原技能目录运行 python scripts/service_update.py --apply。')


def report(scripts=SCRIPTS):
    try:
        return describe(inspect_service(), scripts)
    except UpdateError as exc:
        return {'state': 'unavailable', 'message': str(exc)}


def _legacy_args(cmd, cwd):
    # Only recognize the normal Python launcher. Never replay argv or read
    # another process's environment. Resolve its three allowed path arguments.
    parts = list(cmd[1:])
    while parts and parts[0] in ('-u', '-B', '-Xutf8', '-X'):
        if parts.pop(0) == '-X' and (not parts or parts.pop(0) != 'utf8'):
            raise UpdateError('旧服务启动参数不同，请使用原启动器。')
    if not parts or (cwd / parts.pop(0)).resolve() != SERVER:
        raise UpdateError('端口上是其他程序或另一份安装，已保留原进程。请在运行服务的技能目录更新。')
    options = {}
    while parts:
        arg = parts.pop(0)
        if arg == '--batch' and arg not in options:
            options[arg] = True
        elif arg in ('--root', '--model', '--deps') and arg not in options and parts and not parts[0].startswith('-'):
            options[arg] = parts.pop(0)
        else:
            raise UpdateError('旧服务参数无法安全复用，请回到原启动器更新。')
    if not options.get('--batch') or not options.get('--root'):
        raise UpdateError('仅支持迁移批处理服务，未停止其他进程。')
    folder = (cwd / options['--root']).resolve()
    args = ['--batch', '--root', str(folder)]
    for key in ('--model', '--deps'):
        if key not in options:
            continue
        value = options[key]
        if key == '--deps' or value not in ('none', 'auto'):
            value = str((cwd / value).resolve())
            if not Path(value).is_dir():
                raise UpdateError('原模型或依赖目录不可用，请先检查原启动配置。')
        args.extend((key, value))
    return folder, args


def _verify_queue(data, folder):
    if not data or data.get('service') or busy(data['jobs']):
        raise UpdateError('服务状态有变化或仍有任务运行，已取消迁移。')
    try:
        saved = json.loads((folder / 'batch-queue.json').read_text(encoding='utf-8-sig'))
        def identity(rows):
            return [(r['id'], r['source'], r['state']) for r in rows]
        if identity(saved) != identity(data['jobs']):
            raise ValueError()
    except (ValueError, OSError, KeyError, TypeError) as exc:
        raise UpdateError('服务与磁盘队列不一致，未停止原进程。') from exc


def _legacy_listener(psutil):
    listeners = [c for c in psutil.net_connections(kind='tcp4')
                 if c.status == psutil.CONN_LISTEN and tuple(c.laddr) == ADDRESS]
    if len(listeners) != 1 or not listeners[0].pid:
        raise UpdateError('无法唯一确认本机课堂服务，原程序保持运行。')
    proc = psutil.Process(listeners[0].pid)
    if proc.username() != psutil.Process().username() or not os.path.samefile(proc.exe(), sys.executable):
        raise UpdateError('不是同一用户的同一 Python 环境，请使用原启动器。')
    return proc


def migrate_legacy(data, expected_root=None):
    try:
        import psutil
    except ImportError as exc:
        raise UpdateError('旧版迁移需要 psutil。请用同一 Python 安装 psutil，或手动关闭旧服务后按原参数启动。') from exc
    try:
        proc = _legacy_listener(psutil)
        folder, args = _legacy_args(proc.cmdline(), Path(proc.cwd()))
        if expected_root is not None and folder != expected_root:
            raise UpdateError('服务使用不同的输出目录，未停止原进程。')
        _verify_queue(data, folder)
        validate_files(folder)
        # Check again after preflight. Never terminate by port or name alone.
        if _legacy_listener(psutil) != proc or not proc.is_running():
            raise UpdateError('端口归属有变化，已取消迁移。')
        _verify_queue(inspect_service(), folder)
        proc.terminate()
        proc.wait(timeout=8)
        return args
    except (psutil.Error, OSError) as exc:
        raise UpdateError('无法确认或切换旧进程，请从原服务窗口手动切换。') from exc


def apply_update(expected_root=None):
    data = inspect_service()
    status = describe(data)
    if status['state'] == 'offline':
        return
    if status['state'] == 'legacy':
        return migrate_legacy(data, expected_root)
    if status['state'] not in ('current', 'available'):
        raise UpdateError(status['message'])
    if expected_root and data['service'].get('output') != path_key(expected_root):
        raise UpdateError('端口上的课堂服务使用另一输出目录。')
    if status['state'] == 'available':
        token = _request('/api/session').get('token')
        if not token or not _request('/api/service/reload', token).get('restarting'):
            raise UpdateError('旧服务未接受更新。')
        for _ in range(60):
            time.sleep(.5)
            try:
                current = inspect_service()
            except UpdateError:
                continue
            if (current and describe(current)['state'] == 'current'
                    and current['service'].get('build') == build_id()
                    and current['service'].get('output') == data['service']['output']):
                print('已切换到新版课堂服务。', flush=True)
                return
        raise UpdateError('未确认新版服务已就绪，请检查原服务终端。')
    print(status['message'], flush=True)


def restart(args):
    # The entry point is constant, parameters come only from the local CLI.
    command = [sys.executable, '-X', 'utf8', str(SERVER), *args]
    if os.name == 'nt':
        # The Windows CRT joins execv arguments without quoting paths.
        command = [subprocess.list2cmdline([arg]) for arg in command]
    os.execv(sys.executable, command)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--apply', action='store_true', help='Switch only a verified, idle service in this installation')
    cli.add_argument('--interactive', action='store_true', help='Explain the change and prompt before switching')
    options = cli.parse_args()
    if options.interactive:
        status = report()
        print(status['message'])
        if status['state'] not in ('available', 'legacy'):
            sys.exit(0 if status['state'] in ('offline','current') else 1)
        print('切换会保留队列和笔记，原回放的临时地址会失效。请先暂停正在观看的视频。')
        if input('输入 Y 并回车应用已安装的服务更新，直接回车取消。 ').strip().lower() != 'y':
            sys.exit(0)
        options.apply = True
    if not options.apply:
        print(json.dumps(report(), ensure_ascii=False))
    else:
        try:
            previous = apply_update()
            if previous:
                print('旧服务已退出，正在用原输出目录、模型和依赖启动新版。请保留服务窗口。', flush=True)
                restart(previous)
            elif inspect_service() is None:
                print('端口空闲。请使用原启动器启动批处理服务。')
        except (UpdateError, OSError) as err:
            cli.exit(1, str(err) + '\n')
