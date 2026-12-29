// The host supplies a focusable canvas and a dedicated, empty textarea (not a form field).
// enqueue must queue, not dispatch into a live native frame. size reports the acknowledged
// framebuffer, which can differ from DOM attributes after OffscreenCanvas transfer.
export function bindInput(canvas, editor, enqueue, size = () => canvas) {
    const controller = new AbortController();
    const on = (target, type, fn, options) => target.addEventListener(type, fn,
        {...options, signal: controller.signal});
    const keys = new Set(), pointers = new Map();
    let sequence = 0, pending, frame, composing = false, focusGeneration = 0;
    function send(event) {
        event.sequence = ++sequence;
        event.time = performance.now();
        enqueue(event);
    }
    function flush() {
        if (!pending) return;
        cancelAnimationFrame(frame);
        const event = pending;
        pending = null;
        send(event);
    }
    function emit(event) { flush(); send(event); }
    function position(e) {
        const rect = canvas.getBoundingClientRect();
        const {width, height} = size();
        if (!rect.width || !rect.height || !width || !height) return null;
        // Preserve signed coordinates outside the canvas while captured.
        return {x: Math.floor((e.clientX - rect.left) * width / rect.width),
                y: Math.floor((e.clientY - rect.top) * height / rect.height)};
    }
    function release(id) {
        const last = pointers.get(id);
        if (!last) return;
        pointers.delete(id);
        if (canvas.hasPointerCapture(id)) canvas.releasePointerCapture(id);
        emit({...last, kind: 'pointerup', buttons: 0, cancelled: true});
    }
    function pointer(e) {
        const id = e.pointerId;
        if (e.type === 'pointerdown') {
            canvas.focus({preventScroll: true});
            canvas.setPointerCapture(id);
        }
        const last = pointers.get(id);
        if (!last && e.type !== 'pointerdown' && (e.buttons || e.type === 'pointerup')) return;
        const point = position(e);
        if (!point) return release(id);
        const event = {kind: e.type, id, buttons: e.buttons, ...point};
        if (e.buttons) pointers.set(id, event);
        else pointers.delete(id);
        // Chord changes arrive as pointermove; never coalesce a button transition.
        if (e.type !== 'pointermove' || (last?.buttons ?? 0) !== e.buttons) return emit(event);
        if (pending && pending.id !== id) flush();
        if (!pending) frame = requestAnimationFrame(flush);
        pending = event;
    }
    for (const type of ['pointerdown', 'pointermove', 'pointerup']) on(canvas, type, pointer);
    for (const type of ['lostpointercapture', 'pointercancel']) on(canvas, type, e => release(e.pointerId));
    on(canvas, 'wheel', e => {
        if (e.ctrlKey || e.metaKey) return;
        const point = position(e);
        if (!point) return;
        e.preventDefault();
        const mode = e.deltaMode;
        const rect = canvas.getBoundingClientRect();
        const line = parseFloat(getComputedStyle(canvas).lineHeight) || 16;
        emit({kind: 'wheel', ...point, dx: e.deltaX * (mode === 2 ? rect.width : mode === 1 ? line : 1),
            dy: e.deltaY * (mode === 2 ? rect.height : mode === 1 ? line : 1)});
    }, {passive: false});

    function clear() {
        ++focusGeneration;
        flush();
        for (const code of keys) emit({kind: 'keyup', code, cancelled: true});
        keys.clear();
        for (const id of pointers.keys()) release(id);
        composing = false;
        editor.value = '';
    }
    on(window, 'blur', clear);
    on(document, 'visibilitychange', () => { if (document.hidden) clear(); });
    for (const target of [canvas, editor]) {
        on(target, 'blur', clear);
        on(target, 'keydown', e => {
            const modifier=/^(Control|Alt|Shift)(Left|Right)$/.test(e.code);
            if (!e.code || e.isComposing || composing || (!modifier && (e.ctrlKey || e.altKey)) || e.metaKey ||
                e.code === 'Tab' || /^F\d+$/.test(e.code)) return;
            if (target === canvas && /^(Arrow|Space$|PageUp$|PageDown$|Home$|End$)/.test(e.code)) e.preventDefault();
            keys.add(e.code);
            emit({kind: 'keydown', code: e.code, repeat: e.repeat, editing: target === editor});
        });
        on(target, 'keyup', e => {
            if (keys.delete(e.code)) emit({kind: 'keyup', code: e.code});
        });
    }
    editor.autocomplete = 'off';
    editor.spellcheck = false;
    editor.lang = 'en-US';
    function commit(text) {
        if (text) emit({kind: 'text', text});
    }
    on(editor, 'compositionstart', () => { composing = true; });
    on(editor, 'compositionend', e => {
        if (!composing) return;
        composing = false;
        editor.value = '';
        commit(e.data);
    });
    // Chromium's composition input precedes compositionend. Native paste and
    // non-IME entry use this path only; never derive characters from keys.
    on(editor, 'input', e => {
        if (composing || e.isComposing) return;
        const text = editor.value;
        editor.value = '';
        commit(text);
    });
    async function clipboard(operation, text) {
        if (controller.signal.aborted) return false;
        const generation = focusGeneration;
        try {
            if (operation === 'copy') await navigator.clipboard.writeText(text);
            else {
                if (operation==='read' && document.activeElement!==editor) return false;
                const value = await navigator.clipboard.readText();
                if (generation !== focusGeneration || document.activeElement !== editor || value.length>16384 || value.includes('\0')) return false;
                if (operation==='read') return value;
                commit(value);
            }
            return generation===focusGeneration && !controller.signal.aborted;
        } catch {
            if (generation === focusGeneration) emit({kind: 'clipboardError', operation});
            return false;
        }
    }
    return {flush, clear, copy: text => clipboard('copy', text), paste: () => clipboard('paste'),
        readClipboard: () => clipboard('read'),
        dispose() { controller.abort(); clear(); }};
}

// CSS layout owns canvas dimensions. Submit resize requests; use worker replies
// (not these requested dimensions) for bindInput's size callback.
export function observeSize(canvas, resize) {
    let query, width, height;
    function measure() {
        const rect = canvas.getBoundingClientRect();
        const scale = Math.min(devicePixelRatio, 2);
        const w = Math.round(rect.width * scale), h = Math.round(rect.height * scale);
        if (w && h && (w !== width || h !== height)) {
            width = w; height = h;
            resize({width, height, scale});
        }
    }
    function watch() {
        query = matchMedia(`(resolution: ${devicePixelRatio}dppx)`);
        query.addEventListener('change', watch, {once: true});
        measure();
    }
    const observer = new ResizeObserver(measure);
    observer.observe(canvas);
    watch();
    return () => { observer.disconnect(); query.removeEventListener('change', watch); };
}
