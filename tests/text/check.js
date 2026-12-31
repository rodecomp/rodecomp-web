import {createText} from './text.js';

function assert(ok, message) {
    if (!ok) throw Error(message);
}

export async function check() {
    const bytes = await (await fetch('./probe.ttf')).arrayBuffer();
    const before = document.fonts.size;
    await createText([bytes, 'url(bad)']).then(() => assert(false, 'URL font accepted'),
        error => assert(error instanceof TypeError, 'font source validation'));
    const text = await createText([bytes]);
    const metrics = {};
    try {
        const probe = text.layout('TT', {size: 40});
        assert(probe.width === 48 && probe.lines[0].baseline === 32 && probe.descent === 8,
            `probe ${probe.width}, ${probe.ascent}, ${probe.descent}`);
        const wrapped = text.layout('TT TTTT\r\n\nT', {size: 40, maxWidth: 75});
        assert(wrapped.lines.map(line => line.value).join('|') === 'TT |TTT|T||T', 'word/grapheme wrapping');
        assert(wrapped.caret(3).y === 40 && wrapped.caret(3, true).x === 72, 'wrap affinity');
        assert(wrapped.hit(47, 85, 2).index === 4 && wrapped.caret(9).y === 120, 'scaled hit and blank row');
        const pixels = new Uint8Array(404 * 100);
        const surface = {width: 100, height: 100, pitch: 404, pixels};
        const clip = {x: 10, y: 4, width: 7, height: 2};
        const dirty = probe.draw(surface, {clip, color: [210, 77, 12]});
        assert(JSON.stringify(dirty) === JSON.stringify(clip), `dirty ${JSON.stringify(dirty)}`);
        for (let i = 0; i < pixels.length; ++i) {
            const row = Math.floor(i / 404), col = i % 404;
            const covered = row >= 4 && row < 6 && col >= 40 && col < 68;
            assert(pixels[i] === (covered ? [12, 77, 210, 255][i % 4] : 0), 'BGRA/clip/padding');
        }
        assert(!probe.draw(surface, {clip, color: [210, 77, 12]}), 'unchanged dirty');
        probe.draw(surface, {clip, color: [0, 0, 0, 128]});
        assert(pixels[4 * 404 + 42] === 105, 'source over');
        assert(!probe.draw(surface, {x: -120}), 'offscreen clip');
        const smooth = new Uint8Array(404 * 100), keyed = new Uint8Array(404 * 100).map((_, i) => i % 4 === 1 ? 0 : 255);
        const curved = text.layout('Sg', {size: 21});
        curved.draw({...surface, pixels: smooth}, {x: 3});
        curved.draw({...surface, pixels: keyed}, {x: 3, color: [10, 20, 30], key: true});
        const partial = data => data.some((value, i) => i % 4 === 3 && value > 0 && value < 255);
        assert(partial(smooth), 'smooth edges');
        for (let i = 0; i < keyed.length; i += 4)
            assert([...keyed.subarray(i, i + 4)].join() === (smooth[i + 3] < 80 ? '255,0,255,255' : '30,20,10,255'), 'edge on an empty pixel');
        // The client fills some backgrounds with an alpha of 0. Text still mixes with their color.
        const filled = new Uint8Array(404 * 100).map((_, i) => i % 4 === 3 ? 0 : 255);
        curved.draw({...surface, pixels: filled}, {x: 3, color: [0, 0, 0], key: true});
        for (let i = 0; i < filled.length; i += 4) if (smooth[i + 3])
            assert(Math.abs(filled[i] - (255 - smooth[i + 3])) <= 1 && filled[i + 3] === 255, 'edge on a filled pixel');
        const reference = document.createElement('canvas').getContext('2d');
        reference.font = '32px sans-serif';
        for (const [locale, value] of [['en_US', 'Hello'], ['fr_FR', 'café'], ['ko_KR', '한글']]) {
            const run = text.layout(value, {locale, size: 32});
            metrics[locale] = run.width;
            reference.lang = locale.replace('_', '-');
            assert(run.width > 0 && Math.abs(run.width - reference.measureText(value).width) < 0.1, `fallback ${locale}`);
            assert(run.draw(surface, {scale: 1.25, x: -3}), `ink ${locale}`);
            assert(run.hit(run.width * 2, 1, 2).index === value.length, 'end caret');
        }
        const label = 'Weight : 1678 / 32400', spaced = text.layout(label, {face: 'Arial', size: 11});
        const letters = [...label].map(letter => text.layout(letter, {face: 'Arial', size: 11}).width);
        assert(letters.every(Number.isInteger) && spaced.width === letters.reduce((sum, width) => sum + width), 'whole pixels');
        assert(spaced.caret(3).x === letters[0] + letters[1] + letters[2], 'whole pixel caret');
        for (const cluster of ['é', '한']) {
            const run = text.layout(cluster, {maxWidth: 1});
            assert(run.caret(1).index === 0 && run.lines.length === 1, 'cluster split');
        }
    } finally {
        text.close();
    }
    assert(document.fonts.size === before, 'font leak');
    return metrics;
}
