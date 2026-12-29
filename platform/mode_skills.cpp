#include "mode_platform.h"
#include <ctime>
namespace {
std::tm localCalendar(std::time_t seconds) {
    std::tm out{};
    if (!localtime_r(&seconds,&out)) throw std::runtime_error("Invalid skill record date");
    return out;
}
struct CalendarFields { int wYear,wMonth,wDay,wHour,wMinute,wSecond; };
CalendarFields localFields() {
    const auto t=localCalendar(std::time(nullptr));
    return {t.tm_year+1900,t.tm_mon+1,t.tm_mday,t.tm_hour,t.tm_min,t.tm_sec};
}
}
#include "ClientSkills.inc"
