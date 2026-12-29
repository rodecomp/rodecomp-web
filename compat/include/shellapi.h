#pragma once
#include <windows.h>

constexpr int SW_SHOWNORMAL=1, SW_SHOW=5;
// The worker refuses external navigation and tells the page about it.
int ShellExecuteA(HWND window,const char* verb,const char* file,const char* parameters,const char* directory,int show);
