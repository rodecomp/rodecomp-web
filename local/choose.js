// Lets the player choose the client folder through a file field. Chromium's folder picker
// (showDirectoryPicker) could remember the folder, but it hides .ini files such as DATA.INI.
const FOLDERS=['system','systemen','ai','data','bgm'], PLUGINS=['readdatafolderfirst.toml','custompaths.toml','disabled.txt'];

// Only the files local/folder.js reads.
function wanted(path) {
    const parts=path.toLowerCase().split('/');
    if (parts.length===1) return parts[0]==='data.ini' || parts[0].endsWith('.grf');
    return FOLDERS.includes(parts[0]) || (parts[0]==='plugins' && parts.length===2 && PLUGINS.includes(parts[1]));
}

// Resolves with [path, File] pairs once the player has chosen.
export function chooseFolder(panel,show) {
    const field=panel.querySelector('input');
    panel.hidden=false;
    show('Select the game client folder. The browser may call this an upload, but the files stay on this computer.');
    return new Promise(resolve => {
        panel.querySelector('button').onclick=() => field.click();
        field.onchange=() => {
            const files=Array.from(field.files,file => [file.webkitRelativePath.split('/').slice(1).join('/'),file])
                .filter(([path]) => wanted(path));
            // Lets the same folder be selected again after a mistake.
            field.value='';
            if (!files.some(([path]) => path.toLowerCase()==='data.ini'))
                return show('This folder has no DATA.INI. Select the game client folder itself.');
            panel.hidden=true;
            resolve(files);
        };
    });
}
