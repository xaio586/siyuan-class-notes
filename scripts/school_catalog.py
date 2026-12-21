"""Course and activity identities shared by the batch service and the reader."""
import json
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import urlsplit

# An activity number is unique only within its own school platform. Keep the
# numeric ID contract for old readers, media routes and output directories.
SOURCE = re.compile(
    r'https://(lms|class)\.xjtu\.edu\.cn/course/([1-9][0-9]{0,14})/learning-activity#/([1-9][0-9]{0,14})'
)
CLASS_KEY = re.compile(r'class:(?:[1-9][0-9]{0,14}|code:[A-Z0-9._-]{3,50})')
DATE = re.compile(r'\d{4}[-/.年]\d{1,2}[-/.月]\d{1,2}')
ROOM_TIME = re.compile(
    r'\s+(\S*[-－]\S*\d+\S*)\s+(\d{4})[-/.年](\d{1,2})[-/.月](\d{1,2})日?\s+(\d{1,2}):(\d{2})'
)


def player_origin(url):
    if urlsplit(url).hostname in {'review-class.xjtu.edu.cn', 'class-rms.xjtu.edu.cn', 'v-class.xjtu.edu.cn'}:
        return 'https://class-rms.xjtu.edu.cn/'
    return 'https://rms-v5.xjtu.edu.cn/'


def identify(source):
    match = SOURCE.fullmatch(source) if isinstance(source, str) else None
    if not match:
        return None
    site, course, lesson = match.groups()
    if site == 'class':
        # Fixed-width namespace; keep these as strings, even in JavaScript.
        return 'class:' + course, '9' + lesson.zfill(15)
    return course, lesson


def title_name(title):
    prefix = DATE.split(str(title or ''), maxsplit=1)[0].strip()
    name = re.sub(r'\s+\S*[-－]\S*\d+\S*$', '', prefix).strip()
    if re.fullmatch(r'(?:课堂)?回放(?:\s*\d+)?', name):
        return ''
    return name


def read_cards(root):
    try:
        data = json.loads((Path(root) / 'batch-courses.json').read_text(encoding='utf-8'))
        return {key: name for key, name in data.items()
                if CLASS_KEY.fullmatch(key) and isinstance(name, str) and 0 < len(name) <= 120}
    except (OSError, ValueError, AttributeError):
        return {}


def course_index(jobs, cards):
    """Group a unique pair of matching names across sites, never within one site."""
    counts = defaultdict(Counter)
    terms = defaultdict(set)
    slots = defaultdict(set)
    for job in jobs:
        identity = identify(job.get('source'))
        if not identity:
            continue
        names = counts[identity[0]]
        name = title_name(job.get('title'))
        if name:
            names[name] += 1
        title = str(job.get('title', ''))
        slot = ROOM_TIME.search(title)
        if slot:
            room = unicodedata.normalize('NFKC', slot[1]).casefold()
            slots[identity[0]].add((room, *map(int, slot.groups()[1:])))
        date = DATE.search(title)
        if date:
            year, month, _ = map(int, re.split(r'[-/.年月]', date.group()))
            # Keep repeated offerings apart. A January class finishes the
            # preceding autumn term. Do not infer a term from summer dates.
            if month in (9, 10, 11, 12, 1):
                terms[identity[0]].add((year - (month == 1), 1))
            elif 2 <= month <= 6:
                terms[identity[0]].add((year - 1, 2))
    names = {key: freq.most_common(1)[0][0] if freq else '' for key, freq in counts.items()}
    for key, name in cards.items():
        names[key] = name
        code = re.match(r'class:code:(20\d\d)(20\d\d)([12])[A-Z]', key)
        if code and int(code[1])+1 == int(code[2]):
            terms[key].add((int(code[1]), int(code[3])))
    pairs = defaultdict(lambda: ([], [], []))
    result = {}
    labels = {}
    for key, name in names.items():
        result[key] = {'key': key, 'name': name}
        if name:
            label = ' '.join(unicodedata.normalize('NFKC', name).casefold().split())
            labels[key] = label
            kind = 2 if key.startswith('class:code:') else int(key.startswith('class:'))
            # A first-volume marker may be missing on one portal. Never match
            # that spelling by name alone or discard other section numbers.
            family = re.sub(r'(?<=[\u4e00-\u9fff])\s*i\s*(?=[上下]$)', '', label)
            pairs[family][kind].append(key)

    def compatible(a, b):
        if labels[a] != labels[b] and not slots[a].intersection(slots[b]):
            return False
        return not (terms[a] and terms[b] and terms[a].isdisjoint(terms[b]))

    def pair(left, right):
        # Only one possible match in BOTH directions.
        for key in right:
            matches = [k for k in left if compatible(key, k)]
            if len(matches) == 1 and sum(compatible(matches[0], k) for k in right) == 1:
                result[key]['key'] = matches[0]
                terms[matches[0]].update(terms[key])

    for lms, online, codes in pairs.values():
        # A code-only card acquires the numeric course ID when its list opens.
        pair(online, codes)
        pair(lms, online + [code for code in codes if result[code]['key'] == code])
        for code in codes:
            result[code]['key'] = result[result[code]['key']]['key']
    return result


def saved_index(root):
    try:
        rows = json.loads((Path(root) / 'batch-queue.json').read_text(encoding='utf-8-sig'))
    except (OSError, ValueError):
        rows = []
    return course_index([r for r in rows if isinstance(r, dict)] if isinstance(rows, list) else [],
                        read_cards(root))
