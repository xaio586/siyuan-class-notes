"""Register built desktop pages without copying any lesson media into the reader."""
import json
import os
import re
import time
import warnings
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import urlsplit
from school_catalog import identify, saved_index

ASSETS = Path(__file__).resolve().parents[1] / "assets"


def publish(path, contents):
    if path.is_file() and not path.is_symlink():
        try:
            if path.read_bytes() == contents:
                return
        except PermissionError:
            pass
    temp = NamedTemporaryFile(dir=path.parent, delete=False, mode="wb")
    try:
        with temp:
            temp.write(contents)
        for delay in (0.05, 0.15, 0.4, None):
            try:
                os.replace(temp.name, path)
                break
            except PermissionError:
                if delay is None:
                    raise
                time.sleep(delay)
    finally:
        Path(temp.name).unlink(missing_ok=True)


def reader_html():
    shell = (ASSETS / "library.html").read_text(encoding="utf-8-sig")
    bridge = (ASSETS / "reader-bridge.js").read_text(encoding="utf-8-sig")
    return shell.replace("/* READER_BRIDGE */", bridge).encode()


def with_video_zoom(page):
    """Upgrade existing classroom players in memory, without rebuilding notes."""
    if ('id="classroom-zoom"' in page or 'class="video-head"' not in page
            or 'id="video-refresh-script"' not in page or '<video id="teacher"' not in page):
        return page
    body, closing, tail = page.rpartition('</html>')
    if not closing:
        return page
    js = (ASSETS / 'classroom-zoom.js').read_text(encoding='utf-8-sig')
    return body + '<script id="classroom-zoom">' + js + '</script>' + closing + tail


def publish_index(path, contents):
    # The server can reconstruct these two derived files from the lesson entries.
    # A lesson's reader-entry.json, on the other hand, must always be committed.
    try:
        publish(path, contents)
    except PermissionError:
        if not path.is_file():
            raise
        warnings.warn(f"{path.name} is locked. The local reader will use live data.")


def recording_course(folder):
    """Use the name already collected by the batch page if no label was supplied."""
    try:
        jobs = json.loads((folder.parent / "batch-queue.json").read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return ""
    if not isinstance(jobs, list):
        return ""
    for job in jobs:
        if isinstance(job, dict) and str(job.get("id")) == folder.name:
            title = str(job.get("title", ""))
            parts = re.split(r"\d{4}[-/.年]\d{1,2}[-/.月]\d{1,2}", title, maxsplit=1)
            if len(parts) == 2:
                return re.sub(r"\s+\S*[-－]\S*\d+\S*$", "", parts[0].strip()).strip()
    return ""


def metadata(folder, lesson):
    source = urlsplit(lesson.get("source", ""))
    match = re.search(r"/course/([0-9]+)(?:/|$)", source.path)
    course = str(lesson.get("course") or recording_course(folder) or re.split(r"\s*[·•｜|]\s*", lesson["title"], 1)[0]).strip()
    key = match[1] if match else str(lesson.get("course_id") or "name:" + course)
    identity = identify(lesson.get("source"))
    if identity:
        key = identity[0]
    return {"id": folder.name, "course_id": key, "course": course,
            "title": str(lesson["title"]), "date": str(lesson["date"]),
            "pages": len(lesson.get("slides", []))}


def entries(root):
    items = []
    index = saved_index(root)
    for marker in root.glob("[0-9]*/reader-entry.json"):
        folder = marker.parent
        if (not re.fullmatch("[1-9][0-9]*", folder.name)
                or folder.resolve() != folder or not (folder / "index.html").is_file()):
            continue
        try:
            data = json.loads(marker.read_text(encoding="utf-8"))
            if data["id"] != folder.name:
                continue
            group = index.get(data['course_id'])
            if group:
                data['course_id'] = group['key']
                if group['name']:
                    data['course'] = group['name']
            items.append({k: data[k] for k in ("id", "course_id", "course", "title", "date", "pages")})
        except (ValueError, OSError, KeyError, TypeError):
            continue
    return sorted(items, key=lambda entry: (entry["date"], entry["id"]))


def rebuild(root):
    # The existing local service only serves numeric folders. Zero is reserved
    # for the common reader, never a real recording or a queue item.
    root = root.resolve()
    dest = root / "0"
    dest.mkdir(parents=True, exist_ok=True)
    if dest.resolve() != dest:
        raise ValueError("课堂目录越界")
    publish_index(dest / "library.html", reader_html())
    # A concurrent builder can finish between the scan and the atomic replace.
    # Re-scan so the last writer never loses the other lesson.
    while True:
        rows = entries(root)
        publish_index(dest / "library.json", json.dumps(rows, ensure_ascii=False).encode())
        if entries(root) == rows:
            return rows


def register(folder, lesson):
    folder = folder.resolve()
    if not re.fullmatch("[1-9][0-9]*", folder.name):
        return
    card = metadata(folder, lesson)
    publish(folder / "reader-entry.json", json.dumps(card, ensure_ascii=False).encode())
    rebuild(folder.parent)
