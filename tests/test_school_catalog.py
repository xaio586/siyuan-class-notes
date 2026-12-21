import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from batch_queue import BatchQueue
from reader_library import entries, register
from school_catalog import identify, player_origin


def replay(site, course, lesson):
    return f'https://{site}.xjtu.edu.cn/course/{course}/learning-activity#/{lesson}'


class CombinedCatalog(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.queue = BatchQueue(self.root, {}, runner=lambda mode, folder: None)
        self.old = replay('lms', 12, 24)
        self.new = replay('class', 12, 24)

    def test_player_origin_follows_media_host_only(self):
        self.assertEqual(player_origin('https://review-class.xjtu.edu.cn/test.mp4'),
                         'https://class-rms.xjtu.edu.cn/')
        self.assertEqual(player_origin('https://media.xjtu.edu.cn/test.mp4?name=review-class.xjtu.edu.cn'),
                         'https://rms-v5.xjtu.edu.cn/')

    def test_distinct_files_for_equal_numbers_and_reconnect(self):
        self.queue.add([self.old], {self.old: '统计学 南楼-101 2025-10-10 10:00'})
        self.queue.action('claim', '24')
        self.queue.media['24'] = {'teacher': 'https://media.xjtu.edu.cn/fake?token=PRIVATE'}
        self.queue.action('ready','24')
        self.queue.step()
        old = (self.root/'24/lesson.json').read_bytes()
        self.queue.add([self.new, self.new], {self.new: '工程制图 南楼-101 2025-10-10 10:00'})
        uid = identify(self.new)[1]
        self.assertNotEqual(uid, '24')
        self.assertTrue(uid.isascii() and uid.isdecimal())
        self.assertEqual(json.loads((self.root/uid/'lesson.json').read_bytes())['source'], self.new)
        self.assertEqual((self.root/'24/lesson.json').read_bytes(), old)
        self.assertNotIn(uid, self.queue.media)
        self.assertNotIn('PRIVATE', self.queue.file.read_text('utf8'))
        snap = BatchQueue(self.root, {}).snapshot()
        self.assertEqual(len(snap['jobs']), 2)
        self.assertEqual(snap['jobs'][0]['state'], 'review')
        self.assertEqual(snap['courses']['class:12']['key'], 'class:12')

    def test_zero_lesson_card_upgraded_to_course_and_both_sources_in_reader(self):
        self.queue.add_courses([{'key':'class:code:EXAMPLE101', 'name':'流体力学', 'teacher':'IGNORE'}])
        q = BatchQueue(self.root, {})
        self.assertEqual(q.snapshot()['jobs'], [])
        self.assertNotIn('IGNORE', (self.root/'batch-courses.json').read_text('utf8'))
        q.add_courses([{'key':'class:12', 'name':'流体力学'}])
        self.assertEqual(q.snapshot()['courses']['class:code:EXAMPLE101']['key'],'class:12')
        q.add([self.old,self.new], {self.old:'流体力学 北楼-203 2025-11-10 10:00',self.new:'流体力学 北楼-203 2025-11-10 11:00'})
        self.assertEqual({v['key'] for v in q.snapshot()['courses'].values()},{'12'})
        for item in q.rows:
            folder = self.root / item['id']
            (folder/'index.html').write_text('ok')
            register(folder,dict(title='压强',date=item['title'][-16:],course='流体力学',source=item['source']))
        self.assertEqual([r['course_id'] for r in entries(self.root)],['12','12'])
        # A second section with the same name removes ambiguous grouping.
        q.add_courses([{'key':'class:13','name':'流体力学'}])
        self.assertEqual(q.snapshot()['courses']['class:12']['key'],'class:12')
        self.assertEqual([r['course_id'] for r in entries(self.root)],['12','class:12'])

    def test_bad_hosts_auth_parameters_and_malformed_input_do_not_change_queue(self):
        for url in [self.new+'?token=secret',self.new.replace('class.', 'class.fake.'),
                    self.new.replace('/12/','/../'),self.new.replace('https:', 'http:'),
                    self.new.replace('class.', 'user@class.'),self.new.replace('24','0'),
                    self.new.replace('24','9'*16),'https://class.xjtu.edu.cn/course/12/lesson#/']:
            with self.assertRaises(ValueError):
                self.queue.add([self.old,url])
        self.assertEqual(self.queue.rows, [])
        for card in [dict(key='class:0',name='C'),dict(key='class:11',name='https://test/?token=SECRET'),
                     dict(key='../abc',name='C'),dict(key='12',name='课程'),None]:
            with self.assertRaises(ValueError):
                self.queue.add_courses([dict(key='class:12',name='C'),card])
        self.assertEqual(self.queue.cards, {})
        self.assertFalse((self.root/'batch-courses.json').exists())

    def test_first_volume_spelling_requires_same_room_and_time(self):
        self.queue.add([self.old, self.new], {self.old:'工程数学Ⅰ上 北楼-106 2025-10-10 10:10',
                                             self.new:'工程数学上 南楼-203 2025-10-10 10:10'})
        self.assertEqual(self.queue.snapshot()['courses']['class:12']['key'], 'class:12')
        other = replay('class', 12, 25)
        self.queue.add([other], {other:'工程数学上 北楼-106 2025-10-10 11:10'})
        self.assertEqual(self.queue.snapshot()['courses']['class:12']['key'], 'class:12')
        match = replay('class', 12, 26)
        self.queue.add([match], {match:'工程数学上 北楼-106 2025.10.10 10:10:00'})
        self.assertEqual(self.queue.snapshot()['courses']['class:12']['key'], '12')

    def test_same_name_different_terms_and_ambiguous_sections(self):
        self.queue.add([self.old,self.new],{self.old:'音乐欣赏 北楼-106 2025-10-10 10:10',
                                            self.new:'音乐欣赏 南楼-203 2026-03-03 10:10'})
        self.queue.add_courses([dict(key='class:code:202520262TEST',name='音乐欣赏')])
        index = self.queue.snapshot()['courses']
        self.assertEqual(index['class:12']['key'], 'class:12')
        self.assertEqual(index['class:code:202520262TEST']['key'], 'class:12')
        another = replay('class',13,100)
        self.queue.add([another],{another:'音乐欣赏 北楼-106 2025-11-14 10:10'})
        self.assertEqual(self.queue.snapshot()['courses']['class:13']['key'],'12')

if __name__=='__main__':
    unittest.main()
