// The page before the game: play with the server's files or with the player's own folder.
import {chooseFolder} from './choose.js';
import {savedSize,deleteSaved} from './saved.js';

const $=id => document.getElementById(id);
export const megabytes=bytes => bytes<1e6 ? `${Math.ceil(bytes/1e3)} KB` : bytes<1e9 ? `${Math.round(bytes/1e6)} MB` : `${(bytes/1e9).toFixed(1)} GB`;

const view=name => { for (const part of ['choices','progress','ended']) $(part).hidden=part!==name; };
const message=text => { $('message').textContent=text; };

async function showSaved() {
    const size=await savedSize();
    $('saved').hidden=!size;
    $('size').textContent=megabytes(size);
}

// Resolves with {folder} or {stream:true}.
export async function choose(streaming) {
    if (!document.createElement('canvas').getContext('webgl2')) {
        view(null);
        message('The game needs WebGL 2, which this browser or graphics card does not offer. Try a current Chrome, Edge or Firefox.');
        return new Promise(() => {});
    }
    view('choices');
    $('play').hidden=!streaming;
    $('own').textContent=streaming ? 'Do you have the game installed? Use your own folder and download almost nothing.' :
        'Choose the folder where the game is installed.';
    $('folder').querySelector('button').classList.toggle('main',!streaming);
    if (streaming) {
        $('delete').onclick=async () => {
            try { await deleteSaved(); message('The saved files were deleted.'); }
            catch { message('The saved files are in use. Close the game in other tabs first.'); }
            showSaved();
        };
        showSaved();
    }
    const chosen=await Promise.race([
        new Promise(resolve => { $('start').onclick=() => resolve({stream:true}); }),
        chooseFolder($('folder'),message).then(folder => ({folder}))]);
    message('');
    return chosen;
}

// done and total are bytes; without them the bar only shows that something happens.
export function progress(text,done,total) {
    view('progress');
    $('doing').textContent=text;
    const bar=$('progress').querySelector('progress');
    if (total) { bar.max=total; bar.value=done; } else bar.removeAttribute('value');
    $('amount').textContent=total ? `${megabytes(done)} of ${megabytes(total)}` : '';
}

export function end(title,text) {
    view('ended');
    $('title').textContent=title;
    message(text);
    $('again').onclick=() => location.reload();
}
