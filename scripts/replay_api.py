"""Optional adapter for an authenticated LMS client's replay_videos response."""
from http.client import HTTPConnection
import json
from urllib.parse import urlsplit


def replay_routes(videos):
    routes = {}
    muted = False
    for video in videos:
        label = str(video.get('label', '')).strip().upper()
        key = {'INSTRUCTOR': 'teacher', 'ENCODER': 'computer'}.get(label)
        if not key or key in routes:
            continue
        for field in ('play_url', 'download_url'):
            value = video.get(field)
            if not isinstance(value, str):
                continue
            try:
                url = urlsplit(value)
                if (url.scheme == 'https' and (url.hostname or '').endswith('.xjtu.edu.cn')
                        and url.username is None and url.port in (None, 443)):
                    if key == 'computer':
                        muted = str(video.get('mute')).lower() in ('true', '1')
                    routes[key] = value
                    break
            except ValueError:
                continue
    if muted and 'teacher' not in routes:
        raise ValueError('仅有的电脑路被标记为静音，请检查原回放')
    if not routes:
        raise ValueError('没有可识别的回放，请尝试浏览器扩展')
    return routes


def submit_replay(activity_id, videos):
    """Connect an existing queued item through the running local batch service."""
    ident = str(int(activity_id))
    media = replay_routes(videos)
    conn = HTTPConnection('127.0.0.1', 18768, timeout=10)
    try:
        conn.request('GET', '/api/session')
        session = conn.getresponse()
        if session.status != 200:
            raise RuntimeError('请先启动本机批处理服务')
        headers = {'Origin': 'http://127.0.0.1:18768', 'Content-Type': 'application/json',
                   'X-Session': json.load(session)['token']}

        def post(path, **payload):
            body = json.dumps(dict(lesson=ident, **payload))
            conn.request('POST', path, body, headers)
            response = conn.getresponse()
            response.read()
            if response.status != 200:
                raise RuntimeError('本机队列未接受请求，请检查课次和连接状态')

        post('/api/batch', action='claim')
        try:
            post('/api/media', media=media)
            post('/api/batch', action='ready')
        except Exception:
            post('/api/batch', action='failed')
            raise
    finally:
        conn.close()
    return sorted(media)
