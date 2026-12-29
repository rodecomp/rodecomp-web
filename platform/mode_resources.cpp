#include "mode_platform.h"
#include <strings.h>
#include "Utility/Text/GroupedInteger.h"

#include "ResourceMgr.inc"
#include "Utility/Text/Tokenizer.h"
#include "Resource/ResourceFailures.cpp"
#include "ResourcePixels.inc"

// Native Session.cpp declares CTokenizer itself, without this inline function's body, and
// relies on another file to emit it.
[[gnu::used]] static std::string& (CTokenizer::*const emittedTokenAt)(int)=&CTokenizer::operator[];

bool ResourceMgr::Exists(std::string name) {
    return Exists(name.c_str());
}
