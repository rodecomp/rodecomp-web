import assert from 'node:assert/strict';
import create from '../build/modes/dialogs-test.mjs';
import {windowSettings} from '../build/modes/window-settings.mjs';

let saved;
const first=await create({uiSettings:windowSettings(null,raw=>{saved=raw;})});
first._save_settings();
assert.equal(typeof saved,'string');
const second=await create({uiSettings:windowSettings(saved,()=>assert.fail('Loading must not save'))});
second._load_settings();
console.log('dialogs PASS');
