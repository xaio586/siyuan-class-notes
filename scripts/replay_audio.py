"""Extract Opus from the classroom stream selected for the audio clock."""
import json
import subprocess
from pathlib import Path

from replay_errors import Failure, ReplayError

HEADERS = ['-referer', 'https://rms-v5.xjtu.edu.cn/', '-user_agent', 'Mozilla/5.0']


def extract_audio(folder, teacher=None, computer=None):
    source = teacher or computer
    if not source:
        raise ReplayError(Failure.NO_AUDIO)
    if not teacher:
        # A screen recording alone is useful only if it includes sound.
        probe = subprocess.run(
            ['ffprobe', '-v', 'error', *HEADERS, '-show_entries', 'stream=codec_type',
             '-of', 'json', source], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            timeout=45, check=True)
        streams = json.loads(probe.stdout).get('streams', [])
        if not {'audio', 'video'} <= {s.get('codec_type') for s in streams}:
            raise ReplayError(Failure.NO_AUDIO)

    target = Path(folder) / 'audio.ogg'
    partial = target.with_suffix('.part.ogg')
    try:
        subprocess.run(
            ['ffmpeg', '-hide_banner', '-loglevel', 'error', *HEADERS, '-i', source,
             '-vn', '-af', 'aresample=16000:async=1:first_pts=0', '-ac', '1',
             '-ar', '16000', '-c:a', 'libopus', '-b:a', '24k', '-y', str(partial)],
            check=True, stderr=subprocess.DEVNULL)
        partial.replace(target)
    finally:
        partial.unlink(missing_ok=True)
    return 'teacher' if teacher else 'computer'
