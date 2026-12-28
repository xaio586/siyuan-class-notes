"""Persistent, sequential material queue. Authentication URLs stay in MEDIA only."""
import time, json, re, subprocess, sys, threading
from pathlib import Path
from replay_errors import ReplayError, MESSAGES, classify
from school_catalog import CLASS_KEY, course_index, identify, read_cards

STAGES = {'audio': '提取音频', 'frames': '提取课件候选图', 'transcribe': '语音转文字'}
MODEL_PHASES = {'cache': '检查本地转录模型', 'huggingface': '下载转录模型 · Hugging Face',
                'modelscope': '下载转录模型 · ModelScope', 'loading': '加载转录模型'}

class SchoolMediaError(Exception):
    """Contains only a fixed, sanitized diagnostic from the local media proxy."""


def complete(folder, name):
    try:
        status = json.loads((folder / name).read_text(encoding='utf8'))
        return isinstance(status, dict) and status.get('complete') is True
    except (OSError, ValueError):
        return False

class BatchQueue:
    def __init__(self, root, media, model=None, deps=None, runner=None, media_errors=None):
        self.root, self.media = Path(root), media
        self.media_errors = {} if media_errors is None else media_errors
        self.model, self.deps = model, deps
        self.lock = threading.RLock()
        self.file = self.root / 'batch-queue.json'
        self.cards = read_cards(self.root)
        self.rows = json.loads(self.file.read_text(encoding='utf8')) if self.file.exists() else []
        for row in self.rows:
            if row['state'] in ('connecting', 'ready', 'processing'):
                if row.pop('local_transcript', False) or row.get('message') == STAGES['transcribe']:
                    row.update(state='failed', failed_stage='transcribe', message='转录中断，已保留本地素材')
                else:
                    row.update(state='queued', message='等待重新连接')
        self.runner = runner or self.run_stage
        self.active = None
        self.save()

    def save(self):
        self.root.mkdir(parents=True, exist_ok=True)
        temp = self.file.with_suffix('.tmp')
        temp.write_text(json.dumps(self.rows, ensure_ascii=False, indent=2), encoding='utf8')
        temp.replace(self.file)

    def can_transcribe(self, row):
        if not self.model or row.get('failed_stage') not in (None, 'transcribe'):
            return False
        # Older services may have reset a failed job to queued. Without a
        # recorded stage, only offer the shortcut for a confirmed dual capture.
        if row.get('computer') != 'present' and row.get('failed_stage') != 'transcribe':
            return False
        folder = self.root / row['id']
        try:
            if not complete(folder, 'audio-status.json') or complete(folder, 'transcript-status.json'):
                return False
            if not (folder / 'audio.ogg').is_file() or not (folder / 'audio.ogg').stat().st_size:
                return False
            if row.get('computer') == 'present':
                if not complete(folder, 'frames-status.json') or not (folder / 'slides.json').is_file():
                    return False
            return True
        except OSError:
            return False

    def snapshot(self):
        with self.lock:
            jobs = json.loads(json.dumps(self.rows))
            for job in jobs:
                if job['state'] in ('failed', 'queued'):
                    job['can_transcribe'] = self.can_transcribe(job)
                if job['state'] == 'processing' and job['message'] == STAGES['transcribe']:
                    try:
                        status = json.loads((self.root/job['id']/'transcript-status.json').read_text(encoding='utf8'))
                        job['message'] = MODEL_PHASES.get(status.get('phase'), job['message'])
                        if status.get('device') in ('cpu','cuda'):
                            job['message'] += ' · ' + ('GPU' if status['device']=='cuda' else 'CPU')
                        if status.get('duration'):
                            job['message'] += ' · 已识别至 %d%%' % min(100,100*status.get('processed_seconds',0)/status['duration'])
                    except (OSError, ValueError):
                        pass
            return {'jobs': jobs, 'model_configured': bool(self.model), 'parallel_sync': 3,
                    'courses': course_index(jobs, self.cards)}

    def add_courses(self, courses):
        """Import only a course ID and display name, never a page or media URL."""
        if not isinstance(courses, list) or not 0 < len(courses) <= 100:
            raise ValueError('课程列表格式无效')
        updates = {}
        for card in courses:
            if not isinstance(card, dict):
                raise ValueError('课程信息无效')
            key, name = card.get('key'), card.get('name')
            if (not isinstance(key, str) or not CLASS_KEY.fullmatch(key)
                    or not isinstance(name, str) or not 0 < len(name.strip()) <= 120
                    or re.search(r'[\x00-\x1f]|https?://|(?:token|ticket|signature)=', name, re.I)):
                raise ValueError('课程编号或名称无效')
            updates[key] = name.strip()
        with self.lock:
            merged = {**self.cards, **updates}
            if self.cards != merged:
                dest = self.root / 'batch-courses.json'
                tmp = dest.with_suffix('.tmp')
                tmp.write_text(json.dumps(merged, ensure_ascii=False), encoding='utf8')
                tmp.replace(dest)
                self.cards = merged
        return self.snapshot()

    def add(self, sources, titles=None):
        if not isinstance(sources, list) or not 0 < len(sources) <= 100:
            raise ValueError('每批请提交 1–100 条回放链接')
        parsed = []
        for source in sources:
            identity = identify(source)
            if not identity:
                raise ValueError('请使用思源学堂或在线学习平台的完整回放链接')
            parsed.append((source, identity[1]))
        with self.lock:
            by_id = {row['id']: row for row in self.rows}
            seen = {key: row['source'] for key, row in by_id.items()}
            for source, ident in parsed:
                if seen.setdefault(ident, source) != source:
                    raise ValueError('同一平台的回放编号与另一门课冲突，请核对课程入口')
            for source, ident in parsed:
                existing = by_id.get(ident)
                if existing is not None:
                    # A later catalog scan can supply a name for a manually added URL.
                    title = (titles or {}).get(source)
                    if (existing.get('source') == source and isinstance(title, str) and title.strip()
                            and existing.get('title') in (None, '', '课堂回放', '回放 ' + ident, '课堂回放 ' + ident)):
                        existing['title'] = title.strip()[:200]
                    continue
                folder = self.root / ident
                folder.mkdir(exist_ok=True)
                if not (folder / 'lesson.json').exists():
                    (folder / 'lesson.json').write_text(json.dumps({'title': '课堂回放 ' + ident,
                        'date': '', 'source': source, 'offset': 0, 'offset_verified': False,
                        'has_computer': None, 'media_prefix': '/media/' + ident,
                        'slides': [], 'events': []}, ensure_ascii=False), encoding='utf8')
                self.rows.append({'id': ident, 'source': source, 'title': str((titles or {}).get(source, '回放 ' + ident))[:200], 'state': 'queued', 'message': '等待连接', 'computer': 'unknown'})
                by_id[ident] = self.rows[-1]
            self.save()
        return self.snapshot()

    def action(self, action, ident, computer=None):
        with self.lock:
            row = next((x for x in self.rows if x['id'] == ident), None)
            if row is None:
                raise ValueError('任务不存在')
            if action == 'claim':
                if row['state'] != 'queued' or sum(x['state'] == 'connecting' for x in self.rows) >= 3:
                    raise ValueError('同时最多连接三节回放')
                self.media.pop(ident, None)
                row.update(state='connecting', message='正在连接学校回放')
            elif action == 'transcribe':
                if row['state'] not in ('failed','queued') or not self.can_transcribe(row):
                    raise ValueError('当前无法仅补转录，请检查本地素材和模型设置，或重新检测回放')
                row.update(state='ready', message='等待用本地音频补转录', local_transcript=True)
            elif action == 'retry':
                if row['state'] not in ('failed', 'review', 'connecting'):
                    raise ValueError('只能重试失败或待核查任务')
                row.pop('failed_stage', None)
                row.pop('refresh_attempts', None)
                row.update(state='queued', message='等待重新连接')
            elif action == 'failed':
                if row['state'] != 'connecting':
                    raise ValueError('任务并未连接中')
                row.update(state='failed', message='未取得老师路。请检查登录、播放器或扩展后重试')
            elif action == 'ready':
                if row['state'] != 'connecting' or not self.media.get(ident, {}).get('teacher'):
                    raise ValueError('尚未取得老师路')
                row.update(state='ready', message='已同步，等待后台处理', computer='present' if self.media[ident].get('computer') else 'unknown')
                path = self.root / ident / 'lesson.json'
                lesson = json.loads(path.read_text(encoding='utf8'))
                if row['computer'] == 'present':
                    lesson['has_computer'] = True
                    path.write_text(json.dumps(lesson, ensure_ascii=False, indent=2), encoding='utf8')
            else:
                raise ValueError('无效操作')
            self.save()
        return self.snapshot()

    def run_stage(self, mode, folder):
        command = [sys.executable, '-X', 'utf8', str(Path(__file__).with_name('process_replay.py')), mode, '--out', str(folder)]
        if self.deps:
            command += ['--deps', self.deps]
        if mode == 'transcribe':
            command += ['--model', self.model, '--resume']
        import os
        env = dict(os.environ)
        # Children use loopback proxy: signed addresses never appear in argv or logs.
        for route in ('teacher', 'computer'):
            env['SIYUAN_' + route.upper()] = 'http://127.0.0.1:18768/media/' + folder.name + '/' + route
        key = (folder.name, 'teacher' if mode == 'audio' else 'computer')
        if mode != 'transcribe':
            self.media_errors.pop(key, None)
        result = subprocess.run(command, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        media_error = self.media_errors.pop(key, None) if mode != 'transcribe' else None
        if result.returncode in MESSAGES:
            raise ReplayError(result.returncode)
        if result.returncode:
            if media_error:
                raise SchoolMediaError(media_error)
            raise RuntimeError(mode)

    def step(self):
        with self.lock:
            if self.active:
                return
            row = next((x for x in self.rows if x['state'] == 'ready'), None)
            if not row:
                return
            self.active = row['id']
            row['state'] = 'processing'
            self.save()
        folder = self.root / row['id']
        local = row.get('local_transcript', False)
        mode = 'transcribe' if local else 'audio'
        try:
            stages = []
            if local and not self.can_transcribe(row):
                raise RuntimeError('Local input changed')
            if not local and not complete(folder, 'audio-status.json'):
                stages.append('audio')
            if not local and self.media.get(row['id'], {}).get('computer') and not complete(folder, 'frames-status.json'):
                stages.append('frames')
            if self.model and not complete(folder, 'transcript-status.json'):
                stages.append('transcribe')
            for mode in stages:
                with self.lock:
                    row['message'] = STAGES[mode]
                    self.save()
                started = time.monotonic()
                self.runner(mode, folder)
                with self.lock:
                    row.setdefault('elapsed', {})[mode] = round(time.monotonic()-started, 1)
                    if mode == 'transcribe':
                        try:
                            device = json.loads((folder/'transcript-status.json').read_text(encoding='utf8')).get('device')
                            if device in ('cpu','cuda'):
                                row['device'] = device
                                row['model'] = json.loads((folder/'transcript-status.json').read_text(encoding='utf8')).get('model','')
                        except (OSError, ValueError):
                            pass
                    self.save()
            with self.lock:
                row.pop('local_transcript', None)
                row.pop('failed_stage', None)
                row.update(state='review', message='素材就绪，等待当前 AI 核查课件与生成纪要' if self.model else '素材已提取；未配置转录模型，等待 AI 继续')
                if not local:
                    row['computer'] = 'present' if self.media.get(row['id'], {}).get('computer') else 'unknown'
                self.save()
        except Exception as exc:
            with self.lock:
                reason = classify(exc)
                row.pop('local_transcript', None)
                if reason is None and mode in ('audio', 'frames') and row.get('refresh_attempts', 0) < 1:
                    row.update(state='queued', message=STAGES[mode]+'失败，等待自动刷新视频源', refresh_attempts=row.get('refresh_attempts', 0)+1)
                else:
                    hint = '请检查音频、模型和运行环境' if mode == 'transcribe' else '请检查学校回放是否可播放和 FFmpeg 是否可用'
                    if isinstance(exc, SchoolMediaError):
                        hint = str(exc)
                    message = STAGES[mode]+'失败 · '+MESSAGES.get(reason, hint)+'。已保留完成的素材。'
                    row.update(state='failed', failed_stage=mode, message=message)
                self.save()
        finally:
            with self.lock:
                self.active = None

    def start(self):
        def work():
            import time
            while True:
                self.step()
                time.sleep(1)
        threading.Thread(target=work, daemon=True).start()
