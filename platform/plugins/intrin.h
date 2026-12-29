// The MSVC header plugins include for SSE; clang's own copy needs a Windows SDK.
#pragma once
#include <emmintrin.h>
template<class T> T _InterlockedDecrement(volatile T* value) { return __atomic_sub_fetch(value,1,__ATOMIC_SEQ_CST); }
