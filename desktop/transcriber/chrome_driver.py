"""Persistent Chrome worker. Fixed school workflow, private profile, no Agent/API."""
import argparse
import json
import re
import sys
import urllib.request
from urllib.parse import urlsplit

from processes import join_job


def is_login_url(url):
    location = urlsplit(url)
    # Match host/path components, never "sso" inside /lesson or query values.
    return bool(re.search(r'(?:^|[./_-])(?:login|passport|cas|sso|oauth2?|authserver)(?:[./_-]|$)',
                          location.netloc.lower()+'/'+location.path.lower()))


class ChromeDriver:
    def __init__(self, config):
        from playwright.sync_api import sync_playwright
        from common import DATA
        self.playwright = sync_playwright().start()
        try:
            self.context = self.playwright.chromium.launch_persistent_context(
                str((DATA/'chrome-profile').resolve()), executable_path=config['chrome'],
                headless=False, accept_downloads=False, chromium_sandbox=True)
            self.page = self.context.pages[0] if self.context.pages else self.context.new_page()
            self.page.set_default_timeout(25000)
            self.page.set_default_navigation_timeout(30000)
        except Exception:
            self.playwright.stop()
            raise

    def close(self):
        try: self.context.close()
        finally: self.playwright.stop()

    def login_needed(self):
        return is_login_url(self.page.url)

    @staticmethod
    def login_result():
        return {'ok':False, 'needs_login':True, 'error':'请在打开的 Chrome 窗口完成学校登录，然后点击“登录 / 刷新”。'}

    def call(self, action, **values):
        from common import source_ids, media_allowed
        page = self.page
        if action == 'courses':
            page.goto('https://lms.xjtu.edu.cn/user/courses', wait_until='domcontentloaded')
            if self.login_needed(): return self.login_result()
            try:
                page.wait_for_function("() => [...document.querySelectorAll('a')].some(a => /\\/course\\/\\d+\\/index/.test(a.href))", timeout=15000)
            except Exception:
                return self.login_result()
            courses = page.evaluate(r"""() => [...document.querySelectorAll('a')].filter(a => /\/course\/\d+\/index/.test(a.href)).map(a => ({id:a.href.match(/\/course\/(\d+)/)[1],title:a.textContent.trim()}))""")
            return {'ok':True, 'courses':list({c['id']:c for c in courses}.values())}
        if action == 'recordings':
            course_id = str(values['course_id'])
            if not course_id.isdigit(): raise ValueError('课程编号无效')
            page.goto('https://lms.xjtu.edu.cn/course/'+course_id+'/lesson', wait_until='domcontentloaded')
            if self.login_needed(): return self.login_result()
            items = []
            for _ in range(50):
                page.wait_for_function("""() => {
                    const rows=[...document.querySelectorAll('a[ng-bind="activity.title"]')];
                    return rows.length ? rows.every(a=>a.textContent.trim()&&window.angular?.element(a).scope()?.activity?.id)
                        : /暂无内容|暂无数据/.test(document.body.innerText);
                }""")
                rows = page.evaluate("""() => [...document.querySelectorAll('a[ng-bind="activity.title"]')].map(a => {
                    const activity=window.angular?.element(a).scope()?.activity;
                    return {id:activity?.id?String(activity.id):null,title:a.textContent.trim()};})""")
                if any(not r['id'] for r in rows): raise ValueError('学校未提供回放编号，请粘贴回放链接。')
                items.extend(rows)
                next_page = page.evaluate("""() => [...document.querySelectorAll('a')].some(a=>/下一页/.test(a.textContent)&&a.getClientRects().length>0&&getComputedStyle(a).visibility!=='hidden'&&!a.closest('.disabled')&&a.getAttribute('aria-disabled')!=='true')""")
                if not next_page or not rows: break
                first = rows[0]['title']
                page.get_by_text('下一页 >', exact=True).click()
                page.wait_for_function("before => document.querySelector('a[ng-bind=\"activity.title\"]')?.textContent.trim() !== before", arg=first)
            lessons = []
            for row in {r['id']:r for r in items}.values():
                stamp = re.search(r'(\d{4})[-.](\d{2})[-.](\d{2})\s+(\d{2}:\d{2})', row['title'])
                lessons.append(dict(id=row['id'], course_id=course_id, course=values['course_title'], title=row['title'],
                    date='-'.join(stamp.group(1,2,3)) if stamp else '未标日期', time=stamp[4] if stamp else '00:00',
                    source=f'https://lms.xjtu.edu.cn/course/{course_id}/learning-activity#/{row["id"]}'))
            return {'ok':True, 'lessons':lessons}
        if action not in ('inspect','resolve'): raise ValueError('未知操作')
        course_id, activity_id = source_ids(values['source'])
        page.goto(values['source'], wait_until='domcontentloaded')
        if self.login_needed(): return self.login_result()
        page.wait_for_selector('iframe')
        metadata = page.evaluate(r"""() => ({title:document.body.innerText.split('\n').map(x=>x.trim()).find(x=>/\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}-/.test(x))||'',course:document.title.replace(/\s*-\s*思源学堂.*$/,'')})""")
        stamp = re.search(r'(\d{4}-\d{2}-\d{2})\s+(\d{2}:\d{2})', metadata['title'])
        lesson = dict(id=activity_id, course_id=course_id, course=metadata['course'] or '未命名课程',
            title=metadata['title'] or metadata['course'], date=stamp[1] if stamp else '未标日期',
            time=stamp[2] if stamp else '00:00', source=values['source'])
        if action == 'inspect': return {'ok':True, 'lesson':lesson}
        frame = page.locator('iframe').first.get_attribute('src')
        if not frame or not frame.startswith('https://rms-v5.xjtu.edu.cn/'): raise ValueError('未识别的学校播放器')
        page.goto(frame, wait_until='domcontentloaded')
        page.wait_for_function("() => [...document.querySelectorAll('video')].some(v=>v.currentSrc?.startsWith('https:'))", timeout=30000)
        videos = page.evaluate("""() => [...document.querySelectorAll('video')].map((v,index)=>({index,url:v.currentSrc||v.src,duration:Number.isFinite(v.duration)?v.duration:null,width:v.videoWidth,height:v.videoHeight,label:[v.id,v.title,v.getAttribute('aria-label'),v.className].join(' ')}))""")
        media = []
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        for video in videos:
            if not media_allowed(video['url']): continue
            request = urllib.request.Request(video['url'], headers={'Range':'bytes=0-0', 'Referer':'https://rms-v5.xjtu.edu.cn/'})
            with opener.open(request, timeout=20) as response:
                if response.status in (200,206) and media_allowed(response.url):
                    media.append({**video, 'url':response.url})
        if not media: raise ValueError('未取得有效音轨，请确认回放可以播放后重试。')
        page.goto('about:blank')
        return {'ok':True, 'lesson':lesson, 'media':media}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--job', required=True)
    args = parser.parse_args()
    join_job(args.job)  # Before starting Playwright, Chrome or any child.
    from common import redact
    driver = None
    try:
        for raw in sys.stdin:
            request = json.loads(raw)
            if request['action'] == 'close':
                if driver: driver.close(); driver = None
                print(json.dumps({'ok':True}), flush=True)
                break
            try:
                if not driver: driver = ChromeDriver(request['config'])
                result = driver.call(request['action'], **request.get('values', {}))
            except Exception as error:
                login = bool(driver and is_login_url(driver.page.url))
                result = {'ok':False, 'needs_login':login, 'error':
                    '请在 Chrome 完成学校登录后重试。' if login else redact(error)}
                if driver and not driver.context.browser.is_connected():
                    try: driver.close()
                    except Exception: pass
                    driver = None
            print(json.dumps(result, ensure_ascii=False), flush=True)
    finally:
        if driver: driver.close()


if __name__ == '__main__': main()
