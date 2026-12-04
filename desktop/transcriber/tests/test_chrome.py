from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from chrome_driver import is_login_url


class ChromeRoutingTests(unittest.TestCase):
    def test_replay_is_not_a_login_redirect(self):
        for url in ('https://lms.xjtu.edu.cn/course/1/lesson',
                    'https://lms.xjtu.edu.cn/course/1/lesson?return_to=login',
                    'https://lms.xjtu.edu.cn/user/courses'):
            self.assertFalse(is_login_url(url))
        for url in ('https://cas.xjtu.edu.cn/login?service=classroom',
                    'https://example.xjtu.edu.cn/authserver/login',
                    'https://example.xjtu.edu.cn/oauth2/authorize'):
            self.assertTrue(is_login_url(url))


if __name__=='__main__':unittest.main()
