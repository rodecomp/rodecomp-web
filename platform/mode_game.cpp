#include "mode_platform.h"
#include <emscripten.h>
#include <unistd.h>
#include <ctime>
EM_ASYNC_JS(int,copyGameCode,(const char* text),{
    return await Module['clipboard'](false,UTF8ToString(text)) ? 1 : 0;
});
EM_JS(int, workerModifier, (int key), { return Module['modifierHeld'](key); });
EM_JS(int, loadNamePosition, (const char* server), {
    const path=Array.from(HEAPU8.subarray(server,HEAPU8.indexOf(0,server)),b=>b.toString(16).padStart(2,'0')).join('');
    const value=Module['uiSettings'].read('ff'+path,'POS');
    return value ? value[0]===1 : -1;
});
EM_JS(void,saveNamePosition,(const char* server,int enabled),{
    const path=Array.from(HEAPU8.subarray(server,HEAPU8.indexOf(0,server)),b=>b.toString(16).padStart(2,'0')).join('');
    const store=Module['uiSettings'];
    if (!store.write('ff'+path,'POS',[enabled,0,0,0])) throw new Error('Name position storage limit reached');
    store.flush();
});
#include "Client/Input/Mouse.h"
#include "UI/Text/UINameBalloonText.h"
#include "Contents/Actors/Item.h"
#include "mode_balloon.h"
#include "GameVirtual.inc"
