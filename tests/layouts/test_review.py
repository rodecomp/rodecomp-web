import sys
import tomllib
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
import layouts


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.db = tomllib.loads((layouts.ROOT / 'adapters/layouts.toml').read_text(encoding='utf-8'))
        self.report = layouts.load(layouts.OUT / 'abi.json')
        self.lines = (layouts.GAME / self.db['source']).read_text(encoding='utf-8').splitlines()

    def reject(self, reason):
        with self.assertRaisesRegex(ValueError, reason):
            layouts.check(self.db, self.report, self.lines)

    def test_new_assertion(self):
        self.report['roots']['game']['sites']['assert_sizeof'].append(
            ['Source/New.h', 17, 'static_assert(sizeof(New) == 4);'])
        self.reject('Unknown ABI assertion inventory')

    def test_plugin_scope(self):
        sites = self.report['roots']['plugins']['sites'].setdefault('assert_sizeof', [])
        sites.append(['Plugins/Graphics/Grass/New.cpp', 17, 'static_assert(sizeof(New) == 4);'])
        layouts.check(self.db, self.report, self.lines)
        sites.append(['Plugins/Graphics/RendererCore/New.h', 17, 'static_assert(sizeof(New) == 4);'])
        self.reject('Unknown ABI assertion inventory')

    def test_new_type(self):
        self.db['layout'].append(dict(self.db['layout'][0], type='New'))
        self.reject('New: unknown')

    def test_relaxed_policy(self):
        self.db['layout'][0]['policy'] = 'relax'
        self.reject('blocked')

    def test_changed_offset(self):
        self.lines[101] = 'static_assert(offsetof(ReplayStatusPacket, mode) == 18);'
        self.reject('Replay.cpp:102: expected .*mode.*17')


if __name__ == '__main__':
    unittest.main()
