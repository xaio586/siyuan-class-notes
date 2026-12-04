"""One lesson per process. The GUI owns its Windows Job Object."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from processes import join_job, popen, hidden_options

parser = argparse.ArgumentParser()
parser.add_argument('--job', required=True)
parser.add_argument('--cache', required=True)
args = parser.parse_args()
join_job(args.job)  # Before models, network, or subprocesses.

from common import ROOT, atomic_json, read_json, media_allowed, redact
from exports import export_files

cache = Path(args.cache)
cache.mkdir(parents=True, exist_ok=True)
request = json.loads(sys.stdin.readline())
started_at = time.monotonic()
config, lesson = request['config'], request['lesson']
if config.get('deps'):
    sys.path.insert(0, str(Path(config['deps']).resolve()))
cancel_file = cache / 'cancel.request'
for key in list(os.environ):
    if key.lower().endswith('proxy'):
        os.environ.pop(key, None)  # Campus media must not detour through an overseas proxy.


class Cancelled(Exception):
    pass


def check_cancel():
    if cancel_file.exists():
        raise Cancelled('已暂停；断点已保留。')


def emit(kind, **values):
    print(json.dumps({'type': kind, **values}, ensure_ascii=False), flush=True)


def progress(stage, done, total, **extra):
    check_cancel()
    emit('progress', stage=stage, done=done, total=total, **extra)


def run(command, timeout=None):
    check_cancel()
    return subprocess.run(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, timeout=timeout, **hidden_options())


def duration(path, remote=False):
    command = [config['ffprobe'], '-v', 'error']
    if remote:
        command += ['-rw_timeout', '15000000', '-referer', 'https://rms-v5.xjtu.edu.cn/']
    command += ['-show_entries', 'format=duration', '-of', 'default=nw=1:nk=1', str(path)]
    try:
        value = run(command, 25)
        return float(value.stdout.strip()) if value.returncode == 0 else 0
    except (ValueError, subprocess.TimeoutExpired):
        return 0


def choose_media(media):
    valid = [m for m in media if media_allowed(m.get('url', ''))]
    if not valid:
        raise ValueError('未取得有效的学校音轨。请重新读取回放。')
    route = config.get('route', 'auto')
    if route in ('0', '1'):
        index = int(route)
        if index >= len(valid):
            raise ValueError('本节没有所选的第二音轨，请在设置中改为“自动”。')
        return valid[index]
    explicit = next((m for m in valid if any(x in m.get('label', '').lower() for x in ('computer', 'encoder', '电脑路', '课件路'))), None)
    screen = next((m for m in valid if m.get('height', 0) and 1.2 <= m.get('width', 0) / m['height'] <= 1.45), None)
    return explicit or screen or valid[0]


def extract():
    manifest_path = cache / 'audio-parts.json'
    manifest = read_json(manifest_path, {'parts': [], 'complete': False})
    # A killed encoder leaves its active file and pre-written starting position.
    for part in manifest['parts']:
        if not part.get('duration'):
            file = cache / part['file']
            part['duration'] = duration(file) if file.exists() and file.stat().st_size else 0
    covered = sum(p['duration'] for p in manifest['parts'])
    requested_route = config.get('route', 'auto')
    cache_matches = requested_route == 'auto' or manifest.get('route') == int(requested_route)
    if manifest.get('complete') and cache_matches:
        progress('音频已缓存', covered, manifest['expected'], reused=True)
        return manifest
    primary = choose_media(request.get('media', []))
    routes = [primary]
    if config.get('route', 'auto') == 'auto':
        routes += [m for m in request.get('media', []) if m['index'] != primary['index'] and media_allowed(m['url'])]
        cached = next((m for m in routes if m['index'] == manifest.get('route')), None)
        if cached:
            routes = [cached] + [m for m in routes if m['index'] != cached['index']]
    for media in routes:
        check_cancel()
        route = media['index']
        if manifest.get('route') != route:
            if manifest['parts']:
                atomic_json(cache / ('audio-route-' + str(manifest.get('route', 'legacy')) + '.json'), manifest)
            manifest = read_json(cache / f'audio-route-{route}.json', {'parts': [], 'complete': False, 'route': route})
            atomic_json(manifest_path, manifest)
        # Recover an unfinished part for this route without crossing audio clocks.
        for part in manifest['parts']:
            if not part.get('duration'):
                file = cache / part['file']
                part['duration'] = duration(file) if file.exists() and file.stat().st_size else 0
        source = media['url']
        expected = duration(source, True) or media.get('duration') or manifest.get('expected', 0)
        if not expected or expected <= 0:
            continue
        manifest.update(expected=expected, route=route)
        for attempt in range(3):
            check_cancel()
            covered = sum(p['duration'] for p in manifest['parts'])
            if covered >= expected - .1:
                manifest['complete'] = True
                atomic_json(manifest_path, manifest)
                return manifest
            file = f'audio-r{route}-{len(manifest["parts"]):04d}.ogg'
            start = max(0, covered - (.0065 if covered else 0))
            part = {'file': file, 'source_start': start, 'duration': 0}
            manifest['parts'].append(part)
            atomic_json(manifest_path, manifest)
            command = [config['ffmpeg'], '-hide_banner', '-loglevel', 'error', '-nostdin',
                       '-rw_timeout', '15000000', '-multiple_requests', '1', '-short_seek_size', '1048576',
                       '-referer', 'https://rms-v5.xjtu.edu.cn/', '-user_agent', 'Mozilla/5.0',
                       '-ss', str(start), '-i', source, '-t', str(expected - covered),
                       '-vn', '-ac', '1', '-ar', '16000', '-c:a', 'libopus', '-b:a', '32k',
                       '-progress', 'pipe:1', '-nostats', '-y', str(cache / file)]
            process = popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            try:
                for raw in iter(process.stdout.readline, b''):
                    check_cancel()
                    key, _, val = raw.decode('utf8', errors='replace').strip().partition('=')
                    if key == 'out_time_us':
                        try:
                            progress('提取音频', min(expected, covered + max(0, int(val)) / 1e6), expected,
                                     detail=f'音轨 {route+1} · 尝试 {attempt+1}/3')
                        except ValueError:
                            pass
                process.wait()
                process.stderr.read()  # Temporary URL diagnostics are never persisted.
            finally:
                if process.poll() is None:
                    process.kill(); process.wait()
                process.stdout.close(); process.stderr.close()
            part['duration'] = duration(cache / file)
            atomic_json(manifest_path, manifest)
            if part['duration'] < 1:
                break  # No usable audio: try the other authorized route promptly.
        if sum(p['duration'] for p in manifest['parts']) >= expected - .1:
            manifest['complete'] = True
            atomic_json(manifest_path, manifest)
            return manifest
        atomic_json(cache / f'audio-route-{route}.json', manifest)
        emit('notice', message='这条音轨未完整取得，正在尝试另一音轨；原分片保留且不会混拼。')
    raise RuntimeError('学校媒体连接中断；各音轨断点均已保留，请稍后重试，或在设置中指定另一音轨。')


def pcm_audio(manifest):
    path = cache / 'audio.f32'
    signature = [[p['file'], p['duration']] for p in manifest['parts'] if p['duration'] > 0]
    if path.exists() and read_json(cache / 'pcm.json') == signature:
        return path
    listing = cache / 'audio-concat.txt'
    listing.write_text(''.join("file '" + p['file'] + "'\n" for p in manifest['parts'] if p['duration'] > 0), encoding='utf8')
    temporary = cache / 'audio.f32.part'
    progress('准备本地音频', 0, manifest['expected'])
    process = popen([config['ffmpeg'], '-v', 'error', '-nostdin', '-f', 'concat', '-safe', '0',
                     '-i', str(listing), '-af', 'asetpts=N/SR/TB', '-f', 'f32le', '-ac', '1', '-ar', '16000',
                     '-progress', 'pipe:1', '-nostats', '-y', str(temporary)], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        for line in iter(process.stdout.readline, b''):
            check_cancel()
            if line.startswith(b'out_time_us='):
                try: progress('准备本地音频', int(line.split(b'=')[1]) / 1e6, manifest['expected'])
                except ValueError: pass
        code = process.wait()
        if code:
            raise RuntimeError('本地音频解码失败；缓存音轨仍保留。')
    finally:
        if process.poll() is None:
            process.kill()
            process.wait()
        process.stdout.close()
        process.stderr.close()
    temporary.replace(path)
    atomic_json(cache / 'pcm.json', signature)
    return path


def recognize(pcm):
    import numpy as np
    audio = np.memmap(pcm, dtype='float32', mode='r')
    total = len(audio) / 16000
    engine = config.get('engine', 'auto')
    sense_path = Path(config['sense_model'])
    use_sense = engine != 'whisper' and (sense_path / 'model.int8.onnx').is_file()
    if engine == 'sense' and not use_sense:
        raise ValueError('未找到所选的中文模型，请在设置中选择已有中文模型目录。')
    if not use_sense and not (Path(config['whisper_model']) / 'model.bin').is_file():
        raise ValueError('未找到可用的本地识别模型，请在设置中选择已有模型。程序不会自动下载。')
    signature = {'engine': 'sensevoice' if use_sense else 'whisper',
                 'model': config['sense_model'] if use_sense else config['whisper_model'],
                 'audio_bytes': pcm.stat().st_size, 'audio_parts': read_json(cache / 'pcm.json'), 'continuous_segments': True}
    checkpoint = cache / ('transcript-' + signature['engine'] + '.json')
    previous_signature = read_json(cache / 'recognizer.json')
    # Preserve the first successful build's cache, before audio-route fingerprints
    # were added. Only its original, unswitched route is eligible for migration.
    if previous_signature and 'audio_parts' not in previous_signature and read_json(cache / 'audio-parts.json', {}).get('route') is None:
        previous_signature = {**previous_signature, 'audio_parts': signature['audio_parts']}
    if previous_signature == signature:
        rows = read_json(checkpoint, [])
        pending = read_json(checkpoint.with_suffix('.json.tmp'), [])
        if pending and (not rows or pending[-1]['end'] > rows[-1]['end']):
            rows = pending
    else:
        rows = []
        atomic_json(cache / 'recognizer.json', signature)
    start = round(rows[-1]['end'] * 16000) if rows else 0
    if start >= len(audio) - 16:
        progress('转写已缓存', total, total, reused=True)
        return rows, signature['engine'], total
    if use_sense:
        progress('加载本地中文模型', 0, 0)
        sys.path.insert(0, str(ROOT / 'vendor'))
        import sherpa_onnx
        threads = min(6, max(1, int(config.get('threads', 4))))
        recognizer = sherpa_onnx.OfflineRecognizer.from_sense_voice(
            model=str(sense_path / 'model.int8.onnx'), tokens=str(sense_path / 'tokens.txt'),
            num_threads=threads, language='zh', use_itn=True)
        hardware = f'中文识别 · CPU {threads} 线程'
        while start < len(audio):
            check_cancel()
            pending = []
            for _ in range(2):
                if start >= len(audio): break
                if len(audio) - start <= 32 * 16000:
                    end = len(audio)
                else:
                    choices = range(start + 20*16000, min(start + 30*16000, len(audio)), 1600)
                    end = min(choices, key=lambda p: float(np.mean(audio[p:p+3200] ** 2))) + 1600
                stream = recognizer.create_stream()
                stream.accept_waveform(16000, audio[start:end])
                pending.append((stream, start, end))
                start = end
            recognizer.decode_streams([s for s, _, _ in pending])
            for stream, begin, end in pending:
                rows.append({'start': begin / 16000, 'end': end / 16000, 'text': stream.result.text})
            atomic_json(checkpoint, rows)
            progress('本地语音识别', start / 16000, total, detail=hardware)
    else:
        progress('加载本地识别模型', 0, 0)
        from faster_whisper import WhisperModel
        import ctranslate2
        gpu = ctranslate2.get_cuda_device_count() > 0
        for mode in (['cuda', 'cpu'] if gpu else ['cpu']):
            try:
                model = WhisperModel(config['whisper_model'], device=mode,
                                     compute_type='float16' if mode == 'cuda' else 'int8',
                                     cpu_threads=min(6, int(config.get('threads', 4))), local_files_only=True)
                begin = rows[-1]['end'] if rows else 0
                segments, info = model.transcribe(audio, language='zh', beam_size=5,
                                                  vad_filter=False, condition_on_previous_text=False,
                                                  clip_timestamps=str(begin))
                for segment in segments:
                    check_cancel()
                    rows.append({'start': segment.start, 'end': segment.end, 'text': segment.text})
                    atomic_json(checkpoint, rows)
                    progress('本地语音识别', segment.end, total, detail='Whisper · ' + ('GPU' if mode == 'cuda' else 'CPU'))
                break
            except RuntimeError:
                if mode == 'cpu': raise
                emit('notice', message='GPU 不兼容或显存不足，已保留断点并改用本机 CPU。')
        progress('本地语音识别', total, total)
    return rows, signature['engine'], total


try:
    check_cancel()
    manifest = extract()
    pcm = pcm_audio(manifest)
    rows, engine, total = recognize(pcm)
    progress('导出文件', 0, 4)
    paths = export_files(config, lesson, rows, engine, total)
    atomic_json(cache / 'complete.json', {'complete': True, 'duration': total, 'segments': len(rows),
                                        'recognized_characters': sum(len(r['text']) for r in rows),
                                        'outputs': paths, 'engine': engine,
                                        'worker_elapsed_seconds': time.monotonic() - started_at,
                                        'audio_route_index': manifest.get('route')})
    progress('已完成', 4, 4)
    emit('done', outputs=paths, duration=total, engine=engine, segments=len(rows))
except Cancelled:
    emit('cancelled', message='已暂停，已下载音轨和转写断点均保留。')
except Exception as error:
    emit('error', message=redact(error))
    sys.exit(1)
