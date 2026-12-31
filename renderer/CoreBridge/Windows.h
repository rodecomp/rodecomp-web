#pragma once
// The Windows types RendererCore's shared files use, included before each of them.
#include "platform/mode_edit.h"
#include "platform/mode_images.h"
#include <cstdint>

constexpr HRESULT S_OK=0, E_FAIL=static_cast<HRESULT>(0x80004005), E_INVALIDARG=static_cast<HRESULT>(0x80070057);
constexpr bool SUCCEEDED(HRESULT result) { return result>=0; }
constexpr bool FAILED(HRESULT result) { return result<0; }
