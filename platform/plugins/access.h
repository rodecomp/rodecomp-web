// Included before every plugin source, like the desktop SDK's RoPluginAccess.h: library headers
// first, untouched, then every member of the game's and the plugin's classes public.
#pragma once
#include <algorithm>
#include <any>
#include <array>
#include <atomic>
#include <bit>
#include <chrono>
#include <cmath>
#include <deque>
#include <format>
#include <forward_list>
#include <fstream>
#include <functional>
#include <iterator>
#include <list>
#include <map>
#include <memory>
#include <mutex>
#include <optional>
#include <random>
#include <regex>
#include <set>
#include <span>
#include <sstream>
#include <string>
#include <string_view>
#include <tuple>
#include <unordered_map>
#include <unordered_set>
#include <vector>
#include <windows.h>
#include <timeapi.h>
#include <fmt/format.h>
#include <fmt/xchar.h>
#include <jsoncons/json.hpp>
#include <strings.h>
#include "mode_startup.h"
inline int _strnicmp(const char* left,const char* right,size_t count) { return strncasecmp(left,right,count); }
template<size_t N,class... Args> int swprintf_s(wchar_t (&out)[N],const wchar_t* format,Args... args) { return swprintf(out,N,format,args...); }
template<class... Args> int swprintf_s(wchar_t* out,size_t capacity,const wchar_t* format,Args... args) { return swprintf(out,capacity,format,args...); }
#define private public
#define protected public
