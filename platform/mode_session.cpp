#include "mode_platform.h"
#include <list>
#include <cerrno>
#include <sys/stat.h>
#include <emscripten/heap.h>
static void ensureSessionDirectory() {
    if (::mkdir("data",0700)==0) return;
    struct stat status{};
    if (errno!=EEXIST || stat("data",&status)!=0 || !S_ISDIR(status.st_mode))
        throw std::runtime_error("Session data directory unavailable");
}
template<size_t N,class... Args>
int sprintf_s(char (&out)[N],const char* format,Args... args) {
    int size=std::snprintf(out,N,format,args...);
    if (size<0 || static_cast<size_t>(size)>=N) throw std::length_error("Session text too long");
    return size;
}
#include "Contents/Actors/Resources/EquipmentResourceMgr.h"
#include "Contents/Hotkeys/HotkeyInfo.h"
#include "Contents/Hotkeys/InterfaceHotkey.h"
#include "Contents/Items/ItemDescription.h"
#include "Contents/Items/ItemInfoInline.h"
#include "Contents/Actors/ActorEnums.h"
#include "Resource/ResourceMgr.h"

// Most callers only see the declaration of this inline function, so one unit has to emit it.
[[gnu::used]] static constexpr auto itemIdFunction=&ITEM_INFO::GetItemId;

static const char* resourceName(const std::vector<const char*>& names,int index) {
    const char* value=names.at(index);
    if (!value) throw std::invalid_argument("Missing equipment resource name");
    return value;
}
#include "Utility/Cipher/EncryptedName.h"
#include "Session.inc"
