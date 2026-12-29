import json
import unittest

from scripts.structural import apply, fingerprint


SOURCE = '''// café
#define MODE 1
bool running(), modal();
void cleanup(), actor(), pump(), yieldFrame();
struct CGameMode { int Run(); };
// FUNCTION: fn_21322
int CGameMode::Run() {
    while (running()) {
        if (modal()) { cleanup(); break; }
        pump();
    }
    return 0;
}
'''.replace('\n', '\r\n').encode()


def reviewed(**overrides):
    rule = dict(id='frame', source='Source/fixture.cpp', profile='client',
                symbol='CGameMode::Run', function_id='fn_21322', signature='int()',
                operation='adapt_outer_frame_loop', expected_matches=1,
                requires=['outer_running_loop', 'preserve_modal_exit'],
                postconditions=['frame_yield', 'preserve_modal_exit'], actor_calls=['actor'],
                tests=['frame'], baseline_revision='rev1', input_revision='rev2')
    rule.update(overrides)
    rule['fingerprint'] = fingerprint(SOURCE, rule)
    return rule


class StructuralTest(unittest.TestCase):
    def test_actor_survives_and_byte_map(self):
        data = SOURCE.replace(b'pump();', b'actor(); pump();')
        result, edits = apply(data, reviewed(clang_signature='int ()'))
        self.assertEqual(result, data.replace(b'pump();', b'yieldFrame();'))
        start = data.index(b'pump();')
        self.assertEqual(json.loads(json.dumps(edits)),
                         [dict(original=[start, start+4], generated=[start, start+10])])

    def test_unresolved_headers(self):
        data = b'#include "missing.h"\n' + SOURCE
        rule = reviewed()
        rule['fingerprint'] = fingerprint(data, rule)
        self.assertIn(b'yieldFrame();', apply(data, rule)[0])
        with self.assertRaisesRegex(ValueError, 'Clang rejected'):
            apply(data, dict(rule, clang_signature='int ()'))
        with self.assertRaisesRegex(ValueError, 'fingerprint'):
            apply(SOURCE, rule)

    def test_mutations(self):
        for before, after in [
            (b'while', b'while (running()) {} while'),
            (b'while', b'if (modal()) return 0; while'),
            (b'while (running())', b'while (!running())'),
            (b'break;', b'return 1;'), (b'break;', b'continue;'),
            (b'cleanup();', b''), (b'cleanup(); break;', b'break; cleanup();'),
            (b'pump();', b'if (running()) continue; pump();'),
            (b'pump();', b'sleep(); pump();'), (b'pump();', b'pump(); pump();'),
            (b'pump();', b'pump('), (b'return 0;', b'return MODE;'),
            (b'MODE 1', b'MODE 2'), (b'::Run()', b'::Run(int x)'),
            (b'::Run()', b'::Run() const'), (b'::Run()', b'::Moved()'),
            (b'CGameMode::', b'Other::'), (b'fn_21322', b'fn_1'),
            (b'// FUNCTION:', b'// moved:'),
            (b'// FUNCTION:', b'// FUNCTION: fn_21322\nint other() {return 1;}\n// FUNCTION:'),
        ]:
            with self.subTest(after=after), self.assertRaisesRegex(ValueError, 'frame Source/fixture.cpp .*rev1 -> rev2'):
                apply(SOURCE.replace(before, after), reviewed())
        with self.assertRaisesRegex(ValueError, 'actual 2'):
            apply(SOURCE + b'int CGameMode::Run(){return 0;}', reviewed())

    def test_replacement(self):
        rule = reviewed(operation='replace_body', replacement='{ return 8; }',
                        requires=['reviewed_body'], postconditions=['body_replaced'])
        data = SOURCE.replace(b'return 0;', b'return /* comment */ 0 ;')
        result, _ = apply(data, rule)
        self.assertTrue(result.endswith(b'int CGameMode::Run() { return 8; }\r\n'))
        with self.assertRaisesRegex(ValueError, 'review fingerprint'):
            apply(SOURCE.replace(b'pump();', b'actor(); pump();'), rule)
        for replacement in ['{', '{ return 1; } int other() {}', '{ return missing(); }']:
            with self.subTest(replacement=replacement), self.assertRaises(ValueError):
                apply(SOURCE, dict(rule, replacement=replacement, clang_signature='int ()'))

    def test_contract(self):
        for key in reviewed():
            if key in ('baseline_revision', 'input_revision'):
                continue
            rule = reviewed()
            del rule[key]
            with self.subTest(key=key), self.assertRaises(ValueError):
                apply(SOURCE, rule)
        with self.assertRaisesRegex(ValueError, 'Clang expected'):
            apply(SOURCE, reviewed(clang_signature='float ()'))
        with self.assertRaisesRegex(ValueError, 'Clang rejected'):
            apply(SOURCE.replace(b', yieldFrame()', b''), reviewed(clang_signature='int ()'))
