from pathlib import Path
import json
import re
import time
from common import safe_name, timestamp, VERSION


def output_folder(config, lesson):
    return Path(config['output']) / safe_name(lesson['course']) / safe_name(lesson['date']) / (safe_name(lesson['time'].replace(':', '')) + '_' + lesson['id'])


def export_files(config, lesson, rows, engine, duration):
    folder = output_folder(config, lesson)
    folder.mkdir(parents=True, exist_ok=True)
    stem = safe_name(lesson['course']) + '_' + safe_name(lesson['date']) + '_' + lesson['time'].replace(':', '')
    text = [row['text'].strip() for row in rows if row['text'].strip()]
    plain = '\n\n'.join(text) + '\n'
    stamped = '\n\n'.join(f'[{timestamp(r["start"])}—{timestamp(r["end"])}] ' +
                          (r['text'].strip() or '〔未识别到可确认语音，未补写〕') for r in rows) + '\n'
    cues = []
    for row in rows:
        if not row['text'].strip():
            continue
        # Exact audio-segment boundaries, not invented word-level alignment.
        caption = '\n'.join(row['text'][i:i+36] for i in range(0, len(row['text']), 36))
        cues.append(f'{len(cues)+1}\n{timestamp(row["start"], True)} --> {timestamp(row["end"], True)}\n{caption}\n')
    payload = {'schema_version': 1, 'app_version': VERSION, 'course': lesson['course'],
               'date': lesson['date'], 'start_time': lesson['time'], 'source': lesson['source'],
               'duration': duration, 'engine': engine, 'status': 'machine_transcript_not_manually_verified',
               'timing_method': 'continuous_audio_segments', 'segments': rows}
    values = {'_纯文字.txt': plain, '_带时间戳.txt': stamped, '_字幕.srt': '\n'.join(cues),
              '_逐字稿.json': json.dumps(payload, ensure_ascii=False, indent=2)}
    paths = []
    for suffix, value in values.items():
        path = folder / (stem + suffix)
        tmp = path.with_suffix(path.suffix + '.tmp')
        tmp.write_text(value, encoding='utf-8-sig' if path.suffix in ('.txt', '.srt') else 'utf8')
        for attempt in range(30):
            try:
                tmp.replace(path)
                break
            except PermissionError:
                if attempt == 29:raise
                time.sleep(.1)
        paths.append(str(path))
    return paths
