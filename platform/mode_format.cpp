#include "mode_platform.h"
#include "Utility/Text/FormatString.h"
#include <algorithm>
#include <cstdarg>
#include <cstdio>
#include <limits>

namespace {
int bounded(char* buffer,size_t capacity,size_t count,const char* format,va_list args) {
    if (!capacity || !buffer) return -1;
    buffer[0]='\0';
    if (!format) return -1;
    const auto maximum=std::min(capacity-1,count);
    const int length=std::vsnprintf(buffer,maximum+1,format,args);
    if (length<0 || static_cast<size_t>(length)>maximum) {
        if (length<0 || (count>=capacity && count!=std::numeric_limits<size_t>::max())) buffer[0]='\0';
        return -1;
    }
    return length;
}
}
int StringFormat(char* buffer,size_t size,size_t count,const char* format,...) {
    va_list args;
    va_start(args,format);
    const int result=bounded(buffer,size,count,format,args);
    va_end(args);
    return result;
}
std::string FormatOwnedString(const char* format,...) {
    char buffer[4096];
    va_list args;
    va_start(args,format);
    bounded(buffer,sizeof(buffer),std::numeric_limits<size_t>::max(),format,args);
    va_end(args);
    return buffer;
}
std::string IntToString(int value,unsigned digits) {
    if (!digits) return std::to_string(value);
    // The native text always has at least ten digits; keep the last ones.
    auto text=FormatOwnedString("%.10d",value);
    if (text.size()>digits) text.erase(0,text.size()-digits);
    return text;
}
std::string IntToSignedString(int value,bool grouped,bool showPlus) {
    auto text=std::to_string(value);
    if (!grouped) return text;
    const bool negative=value<0;
    for (size_t i=text.size();i>size_t(negative)+3;) text.insert(i-=3,1,',');
    return !negative && showPlus && value ? '+'+text : text;
}
const char* FormatString(const char* format,...) {
    thread_local char buffer[2048];
    va_list args;
    va_start(args,format);
    bounded(buffer,sizeof(buffer),std::numeric_limits<size_t>::max(),format,args);
    va_end(args);
    return buffer;
}
