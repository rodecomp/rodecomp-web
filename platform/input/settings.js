const key = 'rodecomp.settings';
export const defaults = Object.freeze({version: 2, locale: 'en_US', volume: 1, muted: false, uiScale: 1});

// Project onto a closed schema on both read and write, including migration.
function validate(value) {
    const {volume, muted, uiScale} = value;
    return {...defaults,
        volume: Number.isFinite(volume) && volume >= 0 && volume <= 1 ? volume : defaults.volume,
        muted: typeof muted === 'boolean' ? muted : defaults.muted,
        uiScale: Number.isFinite(uiScale) && uiScale >= 0.5 && uiScale <= 3 ? uiScale : defaults.uiScale};
}

// Write/reset return false when the origin disallows storage or quota is exhausted.
export function saveSettings(value) {
    try {
        localStorage.setItem(key, JSON.stringify(validate(value)));
        return true;
    } catch { return false; }
}

export function resetSettings() {
    try {
        localStorage.removeItem(key);
        return true;
    } catch { return false; }
}

export function loadSettings() {
    let raw;
    try { raw = localStorage.getItem(key); } catch { return {...defaults}; }
    if (raw === null) return {...defaults};
    let value;
    try { value = JSON.parse(raw); } catch { resetSettings(); return {...defaults}; }
    if (value?.version === 1) {
        value.volume = Number.isFinite(value.volumePercent) ? value.volumePercent / 100 : defaults.volume;
    } else if (value?.version !== defaults.version) {
        return {...defaults}; // Don't overwrite a newer client's data.
    }
    const settings = validate(value);
    if (JSON.stringify(settings) !== raw) saveSettings(settings);
    return settings;
}
