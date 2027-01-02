// The page before the game: play with the server's files or with the player's own folder.
import {chooseFolder} from './choose.js';
import {savedSize,deleteSaved} from './saved.js';
import {pour} from './fluid.js';
import {createAccount,problem} from './account.js';

const $=id => document.getElementById(id);
export const megabytes=bytes => bytes<1e6 ? `${Math.ceil(bytes/1e3)} KB` : bytes<1e9 ? `${Math.round(bytes/1e6)} MB` : `${(bytes/1e9).toFixed(1)} GB`;

// A small light that moves once and is gone. It belongs to the page, so it outlives the button.
function light(kind,x,y,frames,options) {
    const made=document.createElement('i');
    made.className=kind; made.style.left=`${x}px`; made.style.top=`${y}px`;
    $('landing').append(made);
    made.animate(frames,options).finished.finally(() => made.remove());
}

// While the mouse stays on a button, lights around it are drawn in.
function gather(button) {
    const box=button.getBoundingClientRect(), angle=Math.random()*Math.PI*2, x=Math.cos(angle), y=Math.sin(angle);
    light('spark',box.x+box.width*(.5+x*.5),box.y+box.height*(.5+y*.5),[
        {transform:`translate(${x*46}px,${y*46}px) scale(0)`,opacity:0},
        {transform:`translate(${x*34-y*12}px,${y*34+x*12}px) scale(.75) rotate(60deg)`,opacity:1,offset:.35},
        {transform:`translate(${-x*box.width*.12}px,${-y*8}px) scale(.1) rotate(160deg)`,opacity:.6}],{duration:800,easing:'ease-in'});
}
for (const button of $('landing').querySelectorAll('button:not(.link)')) pour(button,gather);

// A pressed button lets its power out: a ring of light and sparks.
// Listens while capturing, because "Play now" hides itself and then has no position.
$('landing').addEventListener('click',({target}) => {
    const button=target.closest('button:not(.link)');
    if (!button) return;
    const box=button.getBoundingClientRect();
    light('ring',box.x+box.width/2,box.y+box.height/2,[{transform:'scale(.5,.3)',opacity:1},{transform:'scale(1.9,1.5)',opacity:0}],{duration:650,easing:'cubic-bezier(.1,.7,.3,1)'});
    for (let i=0;i<30;++i) {
        const angle=Math.PI*2*i/30, far=45+Math.random()*80, x=Math.cos(angle), y=Math.sin(angle);
        light('spark',box.x+box.width*(.5+x*.45),box.y+box.height*(.5+y*.4),[{transform:'scale(.3)',opacity:1},{transform:`translate(${x*far}px,${y*far}px) rotate(120deg) scale(${.8+Math.random()})`,opacity:1,offset:.5},
            {transform:`translate(${x*far*1.3}px,${y*far*1.3+40}px) rotate(220deg) scale(0)`,opacity:0}],
            {duration:550+Math.random()*450,easing:'cubic-bezier(.15,.7,.4,1)'});
    }
},true);

const view=name => { for (const part of ['choices','account','progress','ended']) $(part).hidden=part!==name; };
const message=text => { $('message').textContent=text; };

async function showSaved() {
    const size=await savedSize();
    $('saved').hidden=!size;
    $('size').textContent=megabytes(size);
}

// The form for a new account takes the place of the choices. relay: as in client.js.
function offerAccount(relay) {
    const form=$('account'), {name,password,sex}=form.elements, button=form.querySelector('button:not(.link)');
    const open=on => { view(on ? 'account' : 'choices'); message(''); if (on) name.focus(); };
    $('register').onclick=() => open(true);
    $('cancel').onclick=() => open(false);
    form.onsubmit=async event => {
        event.preventDefault();
        const wrong=problem(name.value,password.value);
        if (wrong) return message(wrong);
        message('');
        button.disabled=true;
        try {
            await createAccount(relay,name.value,password.value,sex.value);
            open(false);
            $('created').textContent=`Account ${name.value} is ready. Log in with it when the game starts.`;
            $('created').hidden=false;
            form.reset();
        } catch (error) { message(error.message); }
        button.disabled=false;
    };
}

// Resolves with {folder} or {stream:true}. finding: a promise of the address of the server's game files, or of ''.
// The player can choose a folder before it is known.
export async function choose(finding,relay) {
    if (!document.createElement('canvas').getContext('webgl2')) {
        view(null);
        message('The game needs WebGL 2, which this browser or graphics card does not offer. Try a current Chrome, Edge or Firefox.');
        return new Promise(() => {});
    }
    view('choices');
    offerAccount(relay);
    const offer=streaming => {
        $('play').hidden=!streaming;
        $('own').textContent=streaming ? 'Do you have the game installed? Use your own folder and download almost nothing.' :
            'Choose the folder where the game is installed.';
        $('folder').querySelector('button').classList.toggle('main',!streaming);
    };
    offer(false);
    finding.then(source => {
        if (!source) return;
        offer(true);
        $('delete').onclick=async () => {
            try { await deleteSaved(); message('The saved files were deleted.'); }
            catch { message('The saved files are in use. Close the game in other tabs first.'); }
            showSaved();
        };
        showSaved();
    });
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
    $('title').classList.add('said');
    message(text);
    $('again').onclick=() => location.reload();
}
