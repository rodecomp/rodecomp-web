// The page before the game: play with the server's files or with the player's own folder.
import {chooseFolder} from './choose.js';
import {savedSize,deleteSaved} from './saved.js';

const $=id => document.getElementById(id);
export const megabytes=bytes => bytes<1e6 ? `${Math.ceil(bytes/1e3)} KB` : bytes<1e9 ? `${Math.round(bytes/1e6)} MB` : `${(bytes/1e9).toFixed(1)} GB`;

// Sparks fly from a pressed button. They belong to the page, so they outlive the button.
$('landing').addEventListener('click',({target}) => {
    const button=target.closest('button:not(.link)');
    if (!button || matchMedia('(prefers-reduced-motion:reduce)').matches) return;
    const box=button.getBoundingClientRect();
    for (let i=0;i<22;++i) {
        const spark=document.createElement('i'), angle=Math.PI*2*i/22, far=45+Math.random()*60;
        const x=Math.cos(angle), y=Math.sin(angle);
        spark.className='spark';
        spark.style.left=`${box.x+box.width*(.5+x*.45)}px`;
        spark.style.top=`${box.y+box.height*(.5+y*.4)}px`;
        $('landing').append(spark);
        spark.animate([{transform:'scale(.3)',opacity:1},{transform:`translate(${x*far}px,${y*far}px) rotate(120deg) scale(${.8+Math.random()})`,opacity:1,offset:.5},
            {transform:`translate(${x*far*1.3}px,${y*far*1.3+40}px) rotate(220deg) scale(0)`,opacity:0}],
            {duration:550+Math.random()*350,easing:'cubic-bezier(.15,.7,.4,1)'}).finished.finally(() => spark.remove());
    }
});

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
