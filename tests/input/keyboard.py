"""The virtual keys that the game page sends for keyboards with different layouts.

    python tests/input/keyboard.py [--browser firefox]

The page is the real one, with a worker that only records what it gets. All requests are intercepted locally.
"""
import argparse
import json
from pathlib import Path
import re
import sys

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from local.release import PAGES

ORIGIN = 'https://keyboard.test'
SETUP = '''
    window.sent = [];
    window.Worker = class { postMessage(message) { sent.push(structuredClone({...message, canvas: null})); } };
    const map = MAP;
    Object.defineProperty(navigator, 'keyboard', {value: map && {getLayoutMap: async () => new Map(Object.entries(map))}});
    window.press = (type, code, key, {shift, ctrl, alt, altGr, caps, repeat} = {}) => {
        const event = new KeyboardEvent(type, {code, key, shiftKey: !!shift, ctrlKey: !!ctrl, altKey: !!alt, repeat: !!repeat,
            modifierAltGraph: !!altGr, modifierCapsLock: !!caps, bubbles: true, cancelable: true});
        document.querySelector('textarea').dispatchEvent(event);
        return event.defaultPrevented;
    };
    window.paste = text => {
        const event = new Event('paste', {cancelable: true});
        event.clipboardData = {getData: () => text};
        document.querySelector('textarea').dispatchEvent(event);
    };
    window.taken = () => sent.splice(0);
'''
# {place: (character, character with Shift, virtual key)} as in the layout files of Windows. None is a dead key.
LAYOUTS = {
    'QWERTY': {'KeyQ': ('q', 'Q', 'Q'), 'KeyA': ('a', 'A', 'A'), 'KeyZ': ('z', 'Z', 'Z'), 'KeyY': ('y', 'Y', 'Y'), 'KeyM': ('m', 'M', 'M'),
               'KeyW': ('w', 'W', 'W'), 'KeyS': ('s', 'S', 'S'), 'KeyD': ('d', 'D', 'D'), 'KeyV': ('v', 'V', 'V'),
               'Digit1': ('1', '!', '1'), 'Digit0': ('0', ')', '0'), 'Semicolon': (';', ':', 186), 'Comma': (',', '<', 188),
               'Minus': ('-', '_', 189), 'Slash': ('/', '?', 191), 'BracketLeft': ('[', '{', 219), 'Quote': ("'", '"', 222)},
    'AZERTY': {'KeyQ': ('a', 'A', 'A'), 'KeyA': ('q', 'Q', 'Q'), 'KeyZ': ('w', 'W', 'W'), 'KeyY': ('y', 'Y', 'Y'), 'KeyW': ('z', 'Z', 'Z'),
               'KeyS': ('s', 'S', 'S'), 'KeyD': ('d', 'D', 'D'), 'KeyV': ('v', 'V', 'V'), 'KeyM': (',', '?', 188), 'Semicolon': ('m', 'M', 'M'),
               'Digit1': ('&', '1', '1'), 'Digit2': ('é', '2', '2'), 'Digit0': ('à', '0', '0'), 'Comma': (';', '.', 190),
               'Period': (':', '/', 191), 'Slash': ('!', '§', 223), 'Minus': (')', '°', 219), 'Quote': ('ù', '%', 192), 'BracketLeft': (None, None, 221)},
    'QWERTZ': {'KeyQ': ('q', 'Q', 'Q'), 'KeyZ': ('y', 'Y', 'Y'), 'KeyY': ('z', 'Z', 'Z'), 'KeyM': ('m', 'M', 'M'),
               'KeyW': ('w', 'W', 'W'), 'KeyA': ('a', 'A', 'A'), 'KeyS': ('s', 'S', 'S'), 'KeyD': ('d', 'D', 'D'), 'KeyV': ('v', 'V', 'V'),
               'Digit1': ('1', '!', '1'), 'Digit7': ('7', '/', '7'), 'BracketLeft': ('ü', 'Ü', 186), 'Semicolon': ('ö', 'Ö', 192),
               'Quote': ('ä', 'Ä', 222), 'Slash': ('-', '_', 189), 'Minus': ('ß', '?', 219), 'Backquote': (None, '°', 220)},
    'Dvorak': {'KeyQ': ("'", '"', 222), 'KeyA': ('a', 'A', 'A'), 'KeyW': (',', '<', 188), 'KeyS': ('o', 'O', 'O'), 'KeyD': ('e', 'E', 'E'),
               'Period': ('v', 'V', 'V'), 'KeyV': ('k', 'K', 'K'), 'KeyZ': (';', ':', 186), 'KeyM': ('m', 'M', 'M'), 'Digit1': ('1', '!', '1'),
               'Minus': ('[', '{', 219), 'Slash': ('z', 'Z', 'Z')},
    # Windows sends the Latin letter of the place. Its period is at the place of the slash and still has that key.
    'Russian': {'KeyQ': ('й', 'Й', 'Q'), 'KeyA': ('ф', 'Ф', 'A'), 'KeyZ': ('я', 'Я', 'Z'), 'KeyW': ('ц', 'Ц', 'W'), 'KeyS': ('ы', 'Ы', 'S'),
                'KeyD': ('в', 'В', 'D'), 'KeyV': ('м', 'М', 'V'), 'KeyM': ('ь', 'Ь', 'M'), 'Digit1': ('1', '!', '1'), 'Semicolon': ('ж', 'Ж', 186),
                'Comma': ('б', 'Б', 188), 'Slash': ('.', ',', 191)},
}
code = lambda key: ord(key) if isinstance(key, str) else key


def open_page(browser, layout_map):
    def serve(route):
        path = route.request.url.removeprefix(ORIGIN)
        if path == '/':
            values = {'base': '/', 'icon': 'data:,', 'ports': '{}', 'plugins': '{}'}
            text = (ROOT / 'local/index.html').read_text(encoding='utf-8')
            route.fulfill(content_type='text/html', body=re.sub(r'\{\{(\w+)\}\}', lambda name: values.get(name[1], ''), text))
        elif path in PAGES and PAGES[path][1] == 'text/javascript': route.fulfill(path=ROOT / PAGES[path][0], content_type='text/javascript')
        else: route.abort()
    context = browser.new_context()
    context.route('**/*', serve)
    page = context.new_page()
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.add_init_script('{' + SETUP.replace('MAP', json.dumps(layout_map)) + '}')
    page.goto(ORIGIN + '/')
    page.wait_for_function('sent.some(message => message.kind==="start")')
    assert not errors, errors
    page.evaluate('taken()')
    return page


def check(browser, name, layout, known):
    """known: the browser can be asked for the layout, as Chromium can. Otherwise only the presses tell it."""
    page = open_page(browser, {place: plain for place, (plain, _, _) in layout.items() if plain} if known else None)

    def press(type, place, key, **modifiers): return page.evaluate('([type, place, key, modifiers]) => press(type, place, key, modifiers)', [type, place, key, modifiers])
    def keys(): return [(m['key'], m['down']) for m in page.evaluate('taken()') if m['kind'] == 'key']
    def fresh():
        """Forget what the page learned, by loading it again."""
        nonlocal page
        page.context.close()
        page = open_page(browser, {place: plain for place, (plain, _, _) in layout.items() if plain} if known else None)

    # Letters first: like a player, the page meets those before most punctuation.
    places = sorted(layout, key=lambda place: not str(layout[place][2]).isalpha())
    for place in places:
        plain, shifted, key = layout[place]
        for text, shift in ((plain, False), (shifted, True)):
            press('keydown', place, text or 'Dead', shift=shift)
            press('keyup', place, text or 'Dead', shift=shift)
            assert keys() == [(code(key), 1), (code(key), 0)], (name, known, place, text)
        # Shift changes between press and release, in both directions.
        for first, last in ((plain, shifted), (shifted, plain)):
            press('keydown', place, first or 'Dead', shift=first is shifted)
            press('keyup', place, last or 'Dead', shift=last is shifted)
            assert keys() == [(code(key), 1), (code(key), 0)], (name, known, place, 'Shift changed')
        assert page.evaluate('(press("keyup","ShiftLeft","Shift"),taken())')[0]['keys'] == [], (name, place, 'still held')
        # AltGr and Alt Gr's Ctrl+Alt type something else, but the key is the same.
        for modifiers in (dict(altGr=True), dict(ctrl=True, alt=True)):
            press('keydown', place, '€', **modifiers)
            press('keyup', place, '€', **modifiers)
            assert keys() == [(code(key), 1), (code(key), 0)], (name, known, place, modifiers)

    # The very first key can already be a shortcut.
    for place in [place for place in layout if isinstance(layout[place][2], str) and layout[place][2].isalpha()]:
        fresh()
        press('keydown', place, layout[place][0], alt=True)
        sent = page.evaluate('taken()')
        assert [(m['key'], m['alt']) for m in sent if m['kind'] == 'key'] == [(code(layout[place][2]), 1)], (name, known, place, 'Alt')
        assert not any(m['kind'] == 'text' for m in sent)

    # Ctrl+V waits for the clipboard, and the game has the text before the key.
    fresh()
    paste = next(place for place, (_, _, key) in layout.items() if key == 'V')
    press('keydown', 'ControlLeft', 'Control', ctrl=True)
    page.evaluate('taken()')
    # In one call, because the page waits only 50 ms for the clipboard.
    prevented, early, sent = page.evaluate('''([place, key]) => {
        const prevented = press('keydown', place, key, {ctrl: true}), early = taken();
        paste('clipboard');
        return [prevented, early, taken()];
    }''', [paste, layout[paste][0]])
    assert not prevented, 'The browser has to do its paste'
    assert early == []
    assert [(m['kind'], m.get('text', m.get('key'))) for m in sent if m['kind'] != 'held'] == [('pasted', 'clipboard'), ('key', 86)], (name, sent)
    assert next(m for m in sent if m['kind'] == 'held')['keys'] == [17, 86]
    press('keyup', paste, layout[paste][0], ctrl=True)
    press('keyup', 'ControlLeft', 'Control')
    assert keys() == [(86, 0), (17, 0)]

    # Walking goes by the place: MapVirtualKeyA answers from this list with the key that is held there.
    walk = (('KeyW', 0x11), ('KeyA', 0x1E), ('KeyS', 0x1F), ('KeyD', 0x20))
    for place, scan in walk:
        press('keydown', place, layout[place][0])
        held = [m for m in page.evaluate('taken()') if m['kind'] == 'held'][-1]
        assert held['codes'][scan] == code(layout[place][2]) and held['codes'][scan] in held['keys'], (name, known, place)
    # The keys of a page that loses the focus are up.
    page.evaluate('document.querySelector("textarea").dispatchEvent(new Event("blur"))')
    sent = page.evaluate('taken()')
    assert sent[0]['keys'] == [] and sent[1]['kind'] == 'cancel'
    assert [sent[0]['codes'][scan] for _, scan in walk] == [code(layout[place][2]) for place, _ in walk], (name, known)
    page.context.close()


def check_state(browser):
    """What does not depend on the layout, and a layout that changes while the page is open."""
    page = open_page(browser, None)

    def send(*events):
        page.evaluate('events => events.forEach(event => press(...event))', [list(event) for event in events])
        sent = page.evaluate('taken()')
        return [(m['key'], m['down'], m['repeat']) for m in sent if m['kind'] == 'key'], ''.join(m['text'] for m in sent if m['kind'] == 'text')

    # A repeated key stays the same key, and types again.
    assert send(('keydown', 'KeyQ', 'a'), ('keydown', 'KeyQ', 'A', dict(shift=True, repeat=True)), ('keyup', 'KeyQ', 'A', dict(shift=True))) == \
        ([(65, 1, 0), (65, 1, 1), (65, 0, 0)], 'aA')
    # Caps Lock shifts the digits of AZERTY, too.
    assert send(('keydown', 'Digit1', '1', dict(caps=True)), ('keyup', 'Digit1', '1', dict(caps=True)))[0] == [(49, 1, 0), (49, 0, 0)]
    assert send(('keydown', 'KeyW', 'Z', dict(caps=True)), ('keyup', 'KeyW', 'Z', dict(caps=True)))[0] == [(90, 1, 0), (90, 0, 0)]
    # A dead key, then a letter that has its accent.
    assert send(('keydown', 'BracketLeft', 'Dead'), ('keyup', 'BracketLeft', 'Dead'), ('keydown', 'KeyQ', 'â'), ('keyup', 'KeyQ', 'a'))[0] == \
        [(221, 1, 0), (221, 0, 0), (65, 1, 0), (65, 0, 0)]
    # An input method takes the key.
    assert send(('keydown', 'KeyQ', 'Process')) == ([], '')
    page.evaluate('''document.querySelector('textarea').dispatchEvent(new CompositionEvent('compositionend', {data: '한'}))''')
    sent = page.evaluate('taken()')
    assert [m.get('key', m.get('text')) for m in sent] == [229, '한']
    # Both Shift keys are one key to the game: it is up when both are.
    send(('keydown', 'ShiftLeft', 'Shift', dict(shift=True)), ('keydown', 'ShiftRight', 'Shift', dict(shift=True)))
    page.evaluate('press("keyup","ShiftLeft","Shift",{shift:true})')
    assert page.evaluate('taken()')[0]['keys'] == [16]
    page.evaluate('press("keyup","ShiftRight","Shift")')
    assert page.evaluate('taken()')[0]['keys'] == []
    # The player changes from AZERTY to QWERTY, with a key down.
    assert send(('keydown', 'KeyA', 'q'), ('keydown', 'KeyQ', 'q'), ('keyup', 'KeyA', 'a'), ('keyup', 'KeyQ', 'q'),
                ('keydown', 'Semicolon', ';'), ('keyup', 'Semicolon', ';'))[0] == \
        [(81, 1, 0), (81, 1, 0), (81, 0, 0), (81, 0, 0), (186, 1, 0), (186, 0, 0)]
    # The release of another key does not end the wait for the clipboard. The release of V does, with the press first.
    page.evaluate('''press('keydown','KeyB','b'); press('keydown','ControlLeft','Control',{ctrl:true}); press('keydown','KeyV','v',{ctrl:true}); taken();
        press('keyup','KeyB','b',{ctrl:true}); press('keyup','KeyV','v',{ctrl:true})''')
    sent = page.evaluate('taken()')
    assert [(m['key'], m['down']) for m in sent if m['kind'] == 'key'] == [(66, 0), (86, 1), (86, 0)]
    assert [m['keys'] for m in sent if m['kind'] == 'held'] == [[17, 86], [17, 86], [17]]
    page.context.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--browser', choices=['chromium', 'firefox'], default='chromium')
    engine = parser.parse_args().browser
    with sync_playwright() as pw:
        with getattr(pw, engine).launch() as browser:
            for name, layout in LAYOUTS.items():
                for known in (False, True): check(browser, name, layout, known)
            check_state(browser)
            print('Keyboard layout checks passed:', engine, browser.version)
