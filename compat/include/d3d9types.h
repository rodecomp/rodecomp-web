#pragma once

// Shared draw commands store these topology values; the WebGL backend reads them.
enum D3DPRIMITIVETYPE : int {
    D3DPT_POINTLIST=1, D3DPT_LINELIST, D3DPT_LINESTRIP,
    D3DPT_TRIANGLELIST, D3DPT_TRIANGLESTRIP, D3DPT_TRIANGLEFAN,
};
