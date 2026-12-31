#pragma once

#define D3DCOLOR_ARGB(a,r,g,b) (((a)&0xffu)<<24 | ((r)&0xffu)<<16 | ((g)&0xffu)<<8 | ((b)&0xffu))

// Shared draw commands store these topology values; the WebGL backend reads them.
enum D3DPRIMITIVETYPE : int {
    D3DPT_POINTLIST=1, D3DPT_LINELIST, D3DPT_LINESTRIP,
    D3DPT_TRIANGLELIST, D3DPT_TRIANGLESTRIP, D3DPT_TRIANGLEFAN,
};
