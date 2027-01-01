let serial = 0;

// The host supplies approved font bytes in priority order, never CSS or URLs. A run may name one of the
// system's fonts to try before them. Its characters then each take a whole number of pixels, as in Windows.
// Segoe UI is only on Windows. The ones after it look most like it elsewhere, and the host's fonts have the Korean.
const similar = new Map([['Segoe UI', 'Selawik,"Noto Sans","Open Sans","Helvetica Neue",']]);
const named = face => face && `"${face.replace(/[\x00-\x1f\x7f]/g, '').replace(/["\\]/g, '\\$&')}",${similar.get(face) ?? ''}`;
// Browser shaping and platform sans-serif cover characters absent from the set.
export async function createText(fonts) {
    if (!fonts.length) throw TypeError('Approved font required');
    const registry = globalThis.document?.fonts ?? globalThis.fonts;
    const faces = await Promise.all(fonts.map(async bytes => {
        if (bytes instanceof Blob) bytes = await bytes.arrayBuffer();
        if (!(bytes instanceof ArrayBuffer || ArrayBuffer.isView(bytes))) throw TypeError('Expected font bytes');
        return new FontFace(`SurfaceFont${++serial}`, bytes).load();
    }));
    const family = [...faces.map(face => face.family), 'sans-serif'].join(',');
    const canvas = new OffscreenCanvas(1, 1);
    const ctx = canvas.getContext('2d', {willReadFrequently: true});
    for (const face of faces) registry.add(face);
    let closed = false;
    const segmenters = new Map();
    function segmenter(locale, granularity) {
        const key = `${locale} ${granularity}`;
        if (!segmenters.has(key)) segmenters.set(key, new Intl.Segmenter(locale, {granularity}));
        return segmenters.get(key);
    }

    function select(size, locale, weight, italic, face) {
        if (closed) throw Error('Text surface closed');
        ctx.font = `${italic?'italic ':''}${weight} ${size}px ${named(face)}${family}`;
        ctx.lang = locale;
        ctx.direction = 'ltr';
        ctx.textBaseline = 'alphabetic';
    }

    // Positions are logical pixels; indices are UTF-16 offsets in the original LTR string.
    function layout(text, {size = 16, locale = 'en_US', maxWidth = Infinity, lineHeight, weight = 400, italic = false, face = ''} = {}) {
        if (!(Number.isFinite(size) && size > 0 && maxWidth > 0)) throw RangeError('Invalid text bounds');
        locale = locale.replaceAll('_', '-');
        select(size, locale, weight, italic, face);
        const sample = ctx.measureText('T');
        const ascent = sample.fontBoundingBoxAscent, descent = sample.fontBoundingBoxDescent;
        lineHeight ??= Math.ceil(ascent + descent);
        if (!(Number.isFinite(lineHeight) && lineHeight > 0)) throw RangeError('Invalid line height');
        const whole = face !== '';
        const characters = value => Array.from(segmenter(locale, 'grapheme').segment(value), part => part.segment);
        const measure = value => whole
            ? characters(value).reduce((sum, part) => sum + Math.round(ctx.measureText(part).width), 0) : ctx.measureText(value).width;
        const lines = [];
        let width = 0, left = Infinity, top = Infinity, right = -Infinity, bottom = -Infinity;
        function emit(start, end) {
            const value = text.slice(start, end), metrics = ctx.measureText(value);
            const y = lines.length * lineHeight, baseline = y + ascent, advance = measure(value);
            width = Math.max(width, advance);
            left = Math.min(left, -metrics.actualBoundingBoxLeft);
            top = Math.min(top, baseline - metrics.actualBoundingBoxAscent);
            right = Math.max(right, metrics.actualBoundingBoxRight + (whole ? Math.max(0, advance - metrics.width) + 1 : 0));
            bottom = Math.max(bottom, baseline + metrics.actualBoundingBoxDescent);
            lines.push({start, end, value, y, baseline, width: advance});
        }
        function paragraph(start, end) {
            if (maxWidth !== Infinity && start < end) {
                const value = text.slice(start, end);
                const breaks = new Set(Array.from(segmenter(locale, 'word').segment(value), part => start + part.index));
                let preferred = start;
                for (const part of segmenter(locale, 'grapheme').segment(value)) {
                    const index = end - value.length + part.index;
                    if (breaks.has(index)) preferred = index;
                    const after = index + part.segment.length;
                    if (index === start || measure(text.slice(start, after)) <= maxWidth) continue;
                    const split = preferred > start ? preferred : index;
                    emit(start, split);
                    start = split;
                    if (start < index && measure(text.slice(start, after)) > maxWidth) {
                        emit(start, index);
                        start = index;
                    }
                }
            }
            emit(start, end);
        }
        let start = 0;
        for (const newline of text.matchAll(/\r\n|[\r\n]/g)) {
            paragraph(start, newline.index);
            start = newline.index + newline[0].length;
        }
        paragraph(start, text.length);

        function stops(line) {
            if (line.stops) return line.stops;
            select(size, locale, weight, italic, face);
            const positions = [{index: line.start, x: 0}];
            for (const part of segmenter(locale, 'grapheme').segment(line.value)) {
                const end = part.index + part.segment.length;
                const x = end === line.value.length ? line.width : measure(line.value.slice(0, end));
                positions.push({index: line.start + end, x});
            }
            return line.stops = positions;
        }
        function caret(index, upstream = false) {
            const row = (upstream && lines.find(line => line.end === index)) ||
                lines.findLast(line => line.start <= index) || lines[0];
            const positions = stops(row);
            const point = positions.findLast(stop => stop.index <= index) ?? positions[0];
            return {...point, y: row.y, height: lineHeight};
        }
        function hit(x, y, scale = 1) {
            if (!(scale > 0 && Number.isFinite(scale))) throw RangeError('Invalid text scale');
            const row = lines[Math.max(0, Math.min(lines.length - 1, Math.floor(y / scale / lineHeight)))];
            const positions = stops(row);
            let best = positions[0];
            for (const point of positions) if (Math.abs(point.x - x / scale) < Math.abs(best.x - x / scale)) best = point;
            return {...best, y: row.y, height: lineHeight, upstream: best.index === row.end};
        }

        // Draws the lines on the shared canvas and returns the coverage of the given physical area.
        function rasterize(x, y, scale, dw, dh) {
            if (canvas.width < dw) canvas.width = dw;
            if (canvas.height < dh) canvas.height = dh;
            select(size, locale, weight, italic, face);
            ctx.resetTransform();
            ctx.clearRect(0, 0, dw, dh);
            ctx.setTransform(scale, 0, 0, scale, x, y);
            for (const line of lines) {
                if (!whole) { ctx.fillText(line.value, 0, line.baseline); continue; }
                let at = 0;
                for (const part of characters(line.value)) { ctx.fillText(part, at, line.baseline); at += Math.round(ctx.measureText(part).width); }
            }
            return ctx.getImageData(0, 0, dw, dh).data;
        }

        // Lays one pixel of the color over the surface and tells whether that changed it. With key, the surface is one
        // of the client's: opaque magenta marks an empty pixel, and an alpha of 0 is still a visible color. An empty
        // pixel can only be filled or stay empty, because the client makes every other pixel opaque later. Small
        // unhinted strokes often cover less than half of each pixel they cross. soft receives the place and the
        // coverage of every empty pixel the text touches, for a caller that can blend them later.
        function put(pixels, p, src, r, g, b, key, soft) {
            const empty = key && pixels[p] === 255 && pixels[p + 1] === 0 && pixels[p + 2] === 255 && pixels[p + 3] === 255;
            if (empty) {
                soft?.push(p / 4, src);
                if (src < 80) return false;
                src = 255;
            }
            const below = key ? pixels[p + 3] || 255 : pixels[p + 3], dst = below * (1 - src / 255), a = src + dst;
            const blue = Math.round((src * b + dst * pixels[p]) / a);
            const green = Math.round((src * g + dst * pixels[p + 1]) / a);
            const red = Math.round((src * r + dst * pixels[p + 2]) / a);
            const opacity = Math.round(a);
            if (blue === pixels[p] && green === pixels[p + 1] && red === pixels[p + 2] && opacity === pixels[p + 3]) return false;
            pixels[p] = blue; pixels[p + 1] = green; pixels[p + 2] = red; pixels[p + 3] = opacity;
            return true;
        }

        // The covered pixels as x, y and coverage from the origin. They are the same at every whole position,
        // so repeated draws need no canvas. Null when the text is too large to keep.
        let covered;
        function coverage() {
            if (covered !== undefined) return covered;
            const x0 = Math.floor(left) - 1, y0 = Math.floor(top) - 1;
            const dw = Math.ceil(right) + 1 - x0, dh = Math.ceil(bottom) + 1 - y0;
            if (!(dw > 0 && dh > 0)) return covered = new Int16Array(0);
            if (dw > 4096 || dh > 4096 || dw * dh > 262144) return covered = null;
            const mask = rasterize(-x0, -y0, 1, dw, dh), points = [];
            for (let j = 0, m = 3; j < dh; ++j)
                for (let i = 0; i < dw; ++i, m += 4) if (mask[m]) points.push(i + x0, j + y0, mask[m]);
            return covered = Int16Array.from(points);
        }
        function stamp(pixels, w, h, pitch, x, y, [r, g, b], key, soft) {
            let xmin = w, ymin = h, xmax = -1, ymax = -1;
            for (let n = 0; n < covered.length; n += 3) {
                const i = x + covered[n], j = y + covered[n + 1];
                if (i < 0 || j < 0 || i >= w || j >= h) continue;
                if (!put(pixels, j * pitch + i * 4, covered[n + 2], r, g, b, key, soft)) continue;
                if (i < xmin) xmin = i;
                if (i > xmax) xmax = i;
                if (j < ymin) ymin = j;
                if (j > ymax) ymax = j;
            }
            return xmax < 0 ? null : {x: xmin, y: ymin, width: xmax - xmin + 1, height: ymax - ymin + 1};
        }

        // Physical origin and half-open clip. Only covered pixels are written; padding is untouched.
        // key: opaque magenta pixels are empty.
        function draw({pixels, width: w, height: h, pitch = w * 4}, {
            x = 0, y = 0, scale = 1, color = [255, 255, 255, 255], clip, key = false, soft
        } = {}) {
            if (!(pixels instanceof Uint8Array || pixels instanceof Uint8ClampedArray) ||
                ![w, h, pitch].every(Number.isSafeInteger) || w < 0 || h < 0 || pitch < w * 4 || pixels.length < pitch * h ||
                !(scale > 0 && Number.isFinite(scale))) throw RangeError('Invalid BGRA surface');
            if (!clip && scale === 1 && (color[3] ?? 255) === 255 && Number.isInteger(x) && Number.isInteger(y) && coverage())
                return stamp(pixels, w, h, pitch, x, y, color, key, soft);
            clip ??= {x: 0, y: 0, width: w, height: h};
            const x0 = Math.max(0, Math.ceil(clip.x), Math.floor(x + left * scale) - 1);
            const y0 = Math.max(0, Math.ceil(clip.y), Math.floor(y + top * scale) - 1);
            const x1 = Math.min(w, Math.floor(clip.x + clip.width), Math.ceil(x + right * scale) + 1);
            const y1 = Math.min(h, Math.floor(clip.y + clip.height), Math.ceil(y + bottom * scale) + 1);
            const dw = x1 - x0, dh = y1 - y0;
            if (dw <= 0 || dh <= 0) return null;
            const mask = rasterize(x - x0, y - y0, scale, dw, dh);
            const [r, g, b, alpha = 255] = color;
            let xmin = x1, ymin = y1, xmax = -1, ymax = -1;
            for (let j = y0, m = 3; j < y1; ++j) {
                for (let i = x0, p = j * pitch + x0 * 4; i < x1; ++i, p += 4, m += 4) {
                    const src = mask[m] * alpha / 255;
                    if (!src || !put(pixels, p, src, r, g, b, key, soft)) continue;
                    xmin = Math.min(xmin, i); xmax = Math.max(xmax, i);
                    ymin = Math.min(ymin, j); ymax = Math.max(ymax, j);
                }
            }
            return xmax < 0 ? null : {x: xmin, y: ymin, width: xmax - xmin + 1, height: ymax - ymin + 1};
        }
        return {width, height: lines.length * lineHeight, ascent, descent, lineHeight, lines, caret, hit, draw};
    }
    function close() {
        for (const face of faces) registry.delete(face);
        closed = true;
        canvas.width = canvas.height = 1;
    }
    return {layout, close};
}
