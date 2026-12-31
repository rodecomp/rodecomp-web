// The desktop plugin of this name changes the fonts Windows creates for the game. Here the page draws the text, and
// platform/mode_text.cpp asks for the style of each one. Charset picks the code page the text is read in, as there.
// Not here: the text language, codepage and custom font settings. The service type decides the first two, and this
// client has no .eot fonts.
#include "RoPlugin.h"
#include "text_style.h"
#include "../../System/PreviewScene/ProviderApi.h"

#include <algorithm>
#include <cstring>
#include <string_view>

namespace {
constexpr const char* kName="Fonts";
constexpr struct { std::string_view name; unsigned page; } kCharsets[]={
    {"ANSI",1252},{"BALTIC",1257},{"CHINESEBIG5",950},{"EASTEUROPE",1250},{"GB2312",936},{"GREEK",1253},{"HANGUL",949},{"RUSSIAN",1251},
    {"SHIFTJIS",932},{"TURKISH",1254},{"VIETNAMESE",1258},{"ARABIC",1256},{"HEBREW",1255},{"THAI",874}};

std::string_view g_heightMode, g_weightMode;
const char* g_face;
int g_height, g_heightOffset, g_heightMin, g_heightMax, g_weight, g_weightOffset, g_boldWeight;
unsigned g_page; // 0: unchanged
bool g_italic;

void Adjust(TextStyle& style) {
    if (*g_face) style.face=g_face;
    if (g_heightMode=="Character") style.height=-g_height;
    else if (g_heightMode=="Cell") style.height=g_height;
    else if (g_heightMode=="Offset") style.height=std::max(1,style.height+g_heightOffset);
    else if (g_heightMode=="Limits") {
        if (g_heightMin) style.height=std::max(style.height,g_heightMin);
        if (g_heightMax) style.height=std::min(style.height,g_heightMax);
    }
    if (g_weightMode=="All") style.weight=g_weight;
    else if (g_weightMode=="Offset") style.weight+=g_weightOffset;
    else if (g_weightMode=="Separate" && style.weight==700) style.weight=g_boldWeight;
    style.weight=std::clamp(style.weight,1,1000);
    if (g_italic) style.italic=true;
    if (g_page) style.page=g_page;
}

// The preview of a mode whose own values still change nothing shows what the mode is for, as on the desktop.
void SampleValues() {
    char edited[40]{};
    const DWORD size=GetEnvironmentVariableA("RO_PREVIEW_SETTING",edited,sizeof edited);
    if (!preview::Interactive() || !size || size>=sizeof edited) return;
    if (!std::strcmp(edited,"HeightMode")) {
        if (g_heightMode=="Offset" && !g_heightOffset) g_heightOffset=4;
        else if (g_heightMode=="Limits" && g_heightMin==10 && !g_heightMax) g_heightMax=13;
    } else if (!std::strcmp(edited,"WeightMode")) {
        if (g_weightMode=="Offset" && !g_weightOffset) g_weightOffset=300;
        else if (g_weightMode=="Separate" && g_boldWeight==700) g_boldWeight=550;
    }
}
}

RO_PLUGIN_EXPORT bool RoPlugin_Init(const RoHostApi* host) {
    const auto number=[&](const char* key) { return static_cast<int>(host->SettingInt(kName,key)); };
    g_face=host->SettingString(kName,"FontName");
    g_heightMode=host->SettingString(kName,"HeightMode");
    g_height=number("Height"); g_heightOffset=number("HeightOffset"); g_heightMin=number("HeightMin"); g_heightMax=number("HeightMax");
    g_weightMode=host->SettingString(kName,"WeightMode");
    g_weight=number("Weight"); g_weightOffset=number("WeightOffset"); g_boldWeight=number("BoldWeight");
    g_italic=host->SettingBool(kName,"Italic");
    g_page=0;
    for (const auto& [name,page]:kCharsets) if (name==host->SettingString(kName,"Charset")) g_page=page;
    SampleValues();
    adjustTextStyle=&Adjust;
    host->Log("%s: face %s, height mode %s, weight mode %s, code page %u",kName,*g_face ? g_face : "(game)",g_heightMode.data(),g_weightMode.data(),g_page);
    return true;
}
