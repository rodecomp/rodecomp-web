#pragma once
#include "mode_edit.h"
#include "mode_files.h"
#include "mode_settings.h"
#include "dialog_text.h"
#include "Network/TextEncoding.h"
#include <string>
#include <vector>

extern "C" int copyGameCode(const char* text);
extern "C" int saveChatDownload(const char* name,unsigned nameSize,unsigned page,const char* text,unsigned size);
// Hand a finished native log to the browser's downloads and remove the private copy.
inline bool saveDialogChat(const char* path,const std::string& name) {
    auto* file=web::openFile(path,"rb");
    if (!file) return false;
    std::string text;
    char buffer[4096];
    while (const auto size=std::fread(buffer,1,sizeof(buffer),file)) text.append(buffer,size);
    std::fclose(file);
    _unlink(path);
    return saveChatDownload(name.data(),name.size(),g_textCodePage,text.data(),text.size());
}
