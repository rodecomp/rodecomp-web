// The dashboard on a static site. It has no server: the choices stay in this browser, and the link made from them
// carries them to the players, as the page options that shell.js reads.
const KEY='hosted', GAME='../';
let found;

const same=(a,b) => JSON.stringify(a)===JSON.stringify(b);
const empty=() => ({game:{host:''},page:{},data:{folder:''},plugins:Object.fromEntries(Object.keys(found.plugins).map(name => [name,found.recommended.includes(name)])),settings:{}});

// Players connect to a server by name through the relay, or straight to a tunnel.
export const SERVER=/^(wss:\/\/)?[a-z\d-]+(\.[a-z\d-]+)+(:\d+)?$/i;

function checkSetting(s,value) {
    const whole=Number.isInteger;
    const fits={bool:() => typeof value==='boolean',int:() => whole(value),float:() => Number.isFinite(value),enum:() => s.values.includes(value),
        list:() => Array.isArray(value) && value.every(item => s.of==='int' ? whole(item) : typeof item==='string')}[s.type] ?? (() => typeof value==='string');
    if (!fits()) throw new Error('this value is not allowed');
    if (s.type==='list' && value.some(item => String(item).includes(','))) throw new Error('a list entry cannot have a comma');
    if (['int','float'].includes(s.type) && (value<(s.min ?? value) || value>(s.max ?? value))) throw new Error(`enter ${s.min ?? 'any number'} to ${s.max ?? 'any number'}`);
}

// The configuration without what this build does not have. Throws an Error with a text for the page.
function checked({game,plugins,settings}) {
    const config=empty(), host=game.host.trim().replace(/^https:/i,'wss:').replace(/\/+$/,'');
    if (host && !SERVER.test(host)) throw new Error('Enter a server name such as ro.example.com, or a tunnel such as wss://play.example.com.');
    config.game.host=host;
    for (const name of Object.keys(config.plugins)) config.plugins[name]=plugins[name] ?? config.plugins[name];
    for (const [name,on] of Object.entries(config.plugins)) {
        if (!on) continue;
        for (const other of Object.keys(found.plugins[name].dependencies ?? {})) if (config.plugins[other]===false) throw new Error(`${name} needs ${other}.`);
        const clash=(found.plugins[name].conflicts ?? []).find(other => config.plugins[other]);
        if (clash) throw new Error(`${name} does not work with ${clash}.`);
    }
    for (const [name,values] of Object.entries(settings)) for (const [key,value] of Object.entries(values)) {
        const s=found.plugins[name]?.settings?.[key];
        if (!s || s.fixed) continue;
        try { checkSetting(s,value); } catch (error) { throw new Error(`${name}, ${s.label ?? key}: ${error.message}.`); }
        if (!same(value,s.default)) (config.settings[name] ??= {})[key]=value;
    }
    return config;
}

function load() {
    try { return checked(JSON.parse(localStorage.getItem(KEY))); } catch { return empty(); }
}
const save=config => localStorage.setItem(KEY,JSON.stringify(checked(config)));

// The address players open: the server, and only what differs from this build's own choices.
export function link({game,plugins,settings}) {
    const options=new URLSearchParams(), written=value => typeof value==='boolean' ? Number(value) : Array.isArray(value) ? value.join(',') : value;
    options.set('server',game.host);
    for (const [name,on] of Object.entries(plugins)) {
        if (on!==found.recommended.includes(name)) options.set(name,Number(on));
        if (on) for (const [key,value] of Object.entries(settings[name] ?? {})) options.set(`${name}.${key}`,written(value));
    }
    return `${new URL(GAME,location.href.split(/[?#]/)[0])}?${options}`.replaceAll('%3A',':').replaceAll('%2F','/').replaceAll('%2C',',');
}

// The dashboard's address with the options of a players' link opens that link for editing.
function fromLink(options) {
    const config=empty();
    for (const [name,value] of options) {
        const [plugin,key]=name.split('.'), s=found.plugins[plugin]?.settings?.[key];
        if (name==='server') config.game.host=value;
        else if (!key && plugin in config.plugins) config.plugins[plugin]=value!=='0';
        else if (s) (config.settings[plugin] ??= {})[key]=s.type==='bool' ? value!=='0' : s.type==='list' ? (value ? value.split(',') : []).map(item => s.of==='int' ? Number(item) : item) :
            ['int','float'].includes(s.type) ? Number(value) : value;
    }
    return config;
}

// What the local dashboard's server answers to /api/state.
export async function state(files) {
    found ??= await (await fetch(files+'manifests.json')).json();
    if (location.search) {
        try { save(fromLink(new URLSearchParams(location.search))); } catch (error) { console.error(error); }
        history.replaceState(null,'',location.pathname);
    }
    return {...found,source:false,config:load()};
}

export async function post(path,sent) {
    if (path==='/api/save') save(sent);
    if (path!=='/api/import') return {};
    const object=value => value && typeof value==='object' && !Array.isArray(value);
    if (!object(sent?.plugins) || !object(sent.settings) || !Object.values(sent.settings).every(object)) throw new Error('This is not a file written by export.');
    const config=load(), skipped=[...new Set([...Object.keys(sent.plugins),...Object.keys(sent.settings)])].filter(name => !(name in found.plugins)).sort().map(name => `Skipped ${name}: not in this game`);
    Object.assign(config.plugins,sent.plugins);
    for (const [name,values] of Object.entries(sent.settings)) for (const key of Object.keys(values)) if (name in found.plugins && !found.plugins[name].settings?.[key]) skipped.push(`Skipped ${name}, ${key}: there is no such setting`);
    // A listed plugin gets exactly the file's settings.
    for (const name of Object.keys(sent.plugins)) delete config.settings[name];
    Object.assign(config.settings,sent.settings);
    save(config);
    return {skipped};
}
