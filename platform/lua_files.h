#pragma once
#include <stdio.h>

/* Scripts name files by native relative path; platform/mode_files.cpp resolves them. */
FILE* webOpenFile(const char* path,const char* mode);
FILE* webReopenFile(const char* path,const char* mode,FILE* file);
#define fopen webOpenFile
#define freopen webReopenFile
