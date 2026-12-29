#include <emscripten.h>

EM_JS(int, ui_read, (const char* path,const char* key,unsigned char* dst,unsigned capacity), {
    const bytes=Module['uiSettings'].read(UTF8ToString(path),UTF8ToString(key));
    if (!bytes) return 0;
    if (bytes.length<=capacity) HEAPU8.set(bytes,dst);
    return bytes.length;
});
EM_JS(int, ui_write, (const char* path,const char* key,const unsigned char* src,unsigned length), {
    return Module['uiSettings'].write(UTF8ToString(path),UTF8ToString(key),HEAPU8.subarray(src,src+length));
});
EM_JS(int, saveChatDownload, (const char* name,unsigned nameSize,unsigned page,const char* text,unsigned size), {
    return Module['saveChat'](HEAPU8.slice(name,name+nameSize),page,HEAPU8.slice(text,text+size)) ? 1 : 0;
});
EM_JS(void, ui_flush, (), {Module['uiSettings'].flush();});
EM_JS(int, ui_exists, (const char* path), {return Module['uiSettings'].has(UTF8ToString(path));});
