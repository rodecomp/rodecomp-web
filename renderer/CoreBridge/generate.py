"""Project reviewed declarations from the pinned synchronous RendererCore path."""
from hashlib import sha256
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]
CORE = ROOT / 'upstream/rodecomp-plugins/Plugins/Graphics/RendererCore'
OUT = ROOT / 'build/corebridge'


def project(filename, digest, edits, drop=None):
    source = (CORE / filename).read_bytes()
    if sha256(source).hexdigest() != digest:
        raise ValueError(f'Review {filename} before updating the browser projection')
    lines = source.decode().splitlines(keepends=True)
    # Inclusive source line numbers are valid only under the full-file hash above.
    for first, last, replacement in reversed(edits):
        lines[first - 1:last] = [replacement]
    if edits != sorted(edits):
        raise ValueError(f'Edits must follow the source order: {filename}')
    return ''.join(line for line in lines if not (drop and re.search(drop, line)))


# The worker draws every frame synchronously. Render-thread packets, profiling, plugin
# callbacks and optional sprite paths have no owner here; queue order and states are kept.
def game_sources():
    yield 'Renderer.h', project('Renderer.h', '31e41c72e7f487c715e9d15ad725e12e5dc66dfcbe103bd75dc3a567265bbaa3', [
        (8, 8, ''),
        (16, 48, ''),  # pool membership for frame packets
        (57, 64, ''),  # effect vertex arena
        (65, 70, "// The game's queues, swapped in for one draw and back for ClearFrame.\n"),
        (75, 75, ''),
        (83, 88, ''),
        (97, 98, ''),
        (100, 118, ''),
        (152, 156, ''),  # sprite fast path
        (168, 168, ''),
        (174, 175, ''),
        (187, 208, ''),  # snapshots and thread tuning
        (210, 214, '  PluginFrameQueues m_direct;\n'),
        (220, 223, ''),
    ])
    yield 'Renderer.cpp', project('Renderer.cpp', 'a1b0a378ebd10871ace7b51e5592b205a2fea093d3e866aee2a033acc2095826', [
        (30, 30, '#include "mode_files.h"\n#include "mode_images.h"\n\nDWORD timeGetTime();\n'),
        (60, 61, '    std::FILE* file = web::openFile(filename, "wb");\n    if (!file) {\n'),
        (75, 75, ''),  # zero is BI_RGB
        (93, 140, '''  // The browser encodes the image and hands the finished file to the user.
  bool WriteJpeg(const char* filename, const std::uint32_t* pixels, UINT pitch, const RECT& area) {
    const LONG width = area.right - area.left;
    const LONG height = area.bottom - area.top;
    std::vector<std::uint32_t> image(static_cast<std::size_t>(width) * height);
    for (LONG y = 0; y < height; ++y) {
      std::copy_n(pixels + static_cast<std::size_t>(area.top + y) * pitch + area.left, width, image.data() + static_cast<std::size_t>(y) * width);
    }
    return web::saveScreenshot(filename, image.data(), width, height);
  }
'''),
        (143, 157, ''),
        (159, 159, ''),
        (162, 170, 'PluginRenderer::~PluginRenderer() = default;\n'),
        (211, 218, '  if (primitive->vertexCount <= 0) {\n    return;\n  }\n'),
        (227, 230, ''),
        (276, 276, ''),
        (291, 293, ''),
        (319, 652, '''bool PluginRenderer::Draw() {
  PluginFrameQueues& q = this->m_direct;
  this->CaptureState(q);
  SwapQueues(*this, q);
  this->lightmappedFirst.swap(q.lightmapped);
  this->device->state.Begin();
  this->DrawQueues(q);
  this->m_queues = nullptr;
  SwapQueues(*this, q);
  this->lightmappedFirst.swap(q.lightmapped);
  this->ClearFrame();
  this->device->state.End();
  return true;
}
'''),
        (654, 665, ''),
        (667, 668, ''),
        (684, 691, '  this->device->Present();\n'),
        (710, 715, ''),
        (759, 764, ''),
    ], r'#include "(RendererCoreApi|OptimizeSwitchApi|FrameStats|Resource/Bitmap/IJL15Runtime)\.h"')
    yield 'Queues.cpp', project('Queues.cpp', '0c0f609b437a6dd27245bea733552d7f01e2d577476582520cc52edb1c173cdd', [
        (4, 5, ''),
        (28, 30, ''),
        (36, 36, ''),
        (42, 42, '      const auto address = static_cast<std::uint32_t>(reinterpret_cast<std::uintptr_t>(queue[i].primitive));\n'),
        (50, 50, ''),
        (68, 72, ''),
        (94, 94, ''),
        (108, 108, ''),
        (339, 340, ''),
        (344, 344, '      return queue[first]->texture == queue[k]->texture;\n'),
        (385, 385, ''),
        (390, 398, ''),
        (428, 428, ''),
        (431, 432, ''),
        (450, 450, '    const bool skipInvisible = this->device->state.render[D3DRS_ZWRITEENABLE] == 0;\n'),
        (454, 454, '          command.vertexCount <= 0 || !command.vertices)\n'),
        (466, 466, '               a.destinationBlend == b.destinationBlend;\n'),
        (497, 497, ''),
        (502, 510, '''      this->DrawDepthQueue(false, this->m_queues->depthSortedAlpha);
      this->device->state.SetRenderState(D3DRS_ZWRITEENABLE, 0);
      this->device->state.SetRenderState(D3DRS_ALPHAFUNC, D3DCMP_LESS);
      this->DrawDepthQueue(false, this->m_queues->depthSortedAlpha);
'''),
        (528, 528, ''),
        (558, 558, ''),
        (600, 600, '               destination(first) == destination(k);\n'),
        (613, 664, ''),
        (727, 728, ''),
        (737, 759, ''),
        (764, 764, '        return entries[head].primitive->texture == b.texture && policy(b) == value;\n'),
    ], r'StageScope|\btiming\.|->Mark\(')
    yield 'RenderSystem.h', project('RenderSystem.h', '3b14f7ba64ae8c7202d38002562d362817049ee8f8119dfa21dac5a20c1c52a9', [])
    yield 'RenderSystem.cpp', project('RenderSystem.cpp', 'bf54d5c2fdaf618aaaa36769327af62411a4ea8f47b637501e1551e49ea3f990', [
        (4, 4, '#include <emscripten/html5_webgl.h>\n'),
        (23, 32, '''  // The canvas owns the size in a window and in full screen.
  this->m_fullscreen = g_configuredFullscreen != 0;
  int width = 0, height = 0;
  if (emscripten_webgl_get_drawing_buffer_size(emscripten_webgl_get_current_context(), &width, &height) != EMSCRIPTEN_RESULT_SUCCESS) {
    return E_FAIL;
  }
'''),
        (34, 38, '''  const HRESULT result = m_device->Initialize(window, width, height, g_configuredDeviceName, false);
  if (result < 0) return result;
'''),
        (78, 78, ''),
        (80, 80, '  if (result < 0) {\n'),
        (163, 168, ''),  # the page cannot confine the pointer to the canvas
    ])
    yield 'Surface.h', project('Surface.h', '138d95c23d6cad847b6f38ce0b272421777a98b191fc9b3472a9b0bc3a3352d8', [
        (4, 4, '#include "Render/Textures/BitmapPixels.h"\n#include "Render/Textures/Surface.h"\n'),
        (40, 40, ''),
        (49, 52, '  // A worker DC is a borrowed BitmapPixels over m_pixels.\n  HDC m_dc = nullptr;\n  BitmapPixels m_bitmap;\n'),
    ])
    yield 'Surface.cpp', project('Surface.cpp', 'd097ace285917c3b107c9e868631eddaa0138814ead05fd7c7268437154e8462', [
        (29, 29, ''),
        (58, 71, ''),
        (118, 118, '  this->m_dc = nullptr;\n'),
        (153, 173, '''  // Opaque pixels make text blend with the surface color, as GDI does on X8R8G8B8.
  for (std::uint32_t& pixel : this->m_pixels) pixel |= 0xFF000000u;
  this->m_bitmap.width = this->m_width;
  this->m_bitmap.height = this->m_height;
  this->m_bitmap.pixels = this->m_pixels.data();
  this->m_bitmap.dirty = false;
  this->m_dc = &this->m_bitmap;
  *output = this->m_dc;
'''),
        (182, 186, '''  for (std::uint32_t& pixel : this->m_pixels) pixel |= 0xFF000000u;
  this->m_dc = nullptr;
'''),
    ])
    yield 'Texture.h', project('Texture.h', '7285b0295c87c0fbf6e31bead9a63562418829f91dafe05e3d9d814d39dd4538', [
        (4, 4, '#include "Render/Textures/BitmapPixels.h"\n#include "Render/Textures/Texture.h"\n'),
        (63, 66, '  // A worker DC is a borrowed BitmapPixels over m_dib.\n  HDC m_dc = nullptr;\n  BitmapPixels m_bitmap;\n  std::vector<std::uint32_t> m_dib;\n'),
    ])
    yield 'Texture.cpp', project('Texture.cpp', '725f3a3b6337b41b97eb6b12362f426e1fc7ad9bd809a8a822eb61daed78218d', [
        (2, 3, ''),
        (15, 31, ''),
        (196, 197, ''),
        (207, 217, '  this->m_dc = nullptr;\n  this->m_dib.clear();\n  this->m_dib.shrink_to_fit();\n'),
        (252, 252, ''),
        (257, 257, ''),
        (275, 275, ''),
        (280, 280, ''),
        (346, 365, ''),
        (369, 369, '''  this->m_scratch.resize(count);
  this->m_dib.resize(count);
  this->m_bitmap.width = this->m_textureWidth;
  this->m_bitmap.height = this->m_textureHeight;
  this->m_bitmap.pixels = this->m_dib.data();
  this->m_bitmap.dirty = false;
  this->m_dc = &this->m_bitmap;
'''),
        (372, 372, '    const std::size_t offset = static_cast<std::size_t>(y) * this->m_textureWidth;\n'),
        (374, 374, '''      const std::uint32_t color = ToArgb(ReadPixel(row, x, bitsPerPixel), this->m_format) & 0xFFFFFFu;
      this->m_scratch[offset + x] = color;
      // Opaque pixels make text blend with the texture color, as GDI does.
      this->m_dib[offset + x] = 0xFF000000u | color;
'''),
        (377, 377, ''),
        (388, 388, ''),
        (395, 395, '      const std::uint32_t color = this->m_dib[offset + x] & 0xFFFFFFu;\n'),
    ])


def generate():
    header = project('RenderDevice.h', 'cfed824f011cb34e212812e694aad0f697aaee16e52a9391fae2bac2b7dd7c88', [
        (2, 9, '#include "CoreBridge/States.h"\n#include <mutex>\n'),
        (12, 48, 'using RenderLock = std::recursive_mutex;\n\n'),
        (51, 51, 'struct DeviceStateDX12 {\n'),
        (70, 70, 'class ScopedDeviceStateDX12 {\n'),
        (84, 120, ''),  # asynchronous RenderExtensions
        (135, 135, '  void Draw(D3DPRIMITIVETYPE type, UINT primitiveCount, const void* vertices, UINT vertexCount, UINT stride,\n'),
        (140, 142, ''),  # extension forwarding
        (145, 145, ''),
        (147, 150, ''),  # FastDraw and sprite paths
    ])
    source = project('RenderDevice.cpp', '8e061eddfe1e8658592ffe368a23bd3115ef0bc6662e652dea5292e1af0713f8', [
        (2, 6, ''),  # FrameStats and native world declarations
        (205, 205, ''),  # CountDraw
        (209, 235, ''),  # AlphaSprites registration and both fast draws
        (294, 297, ''),  # NativeWorld factories
        (302, 305, ''),  # unique_ptr alone owns the driver
        (311, 318, '      return native->Initialize(handle, w, h, display, uncapped);\n'),
        (324, 324, '      if (result >= 0) {\n'),
        (345, 345, ''),  # NativeGameDraw
        (358, 358, ''), (365, 365, ''), (372, 372, ''),  # FrameStats counters
        (385, 385, ''),  # native world owner
    ])
    batch = project('QueueBatch.h', '3312bce476ec01f551b736a3e4ec40f0a184a38a269707b8c915ad2f122b48bb', [])
    OUT.mkdir(parents=True, exist_ok=True)
    for name, text in [('RenderDevice.h', header), ('RenderDevice.cpp', source), ('QueueBatch.h', batch), *game_sources()]:
        (OUT / name).write_text(text, encoding='utf8', newline='\n')


if __name__ == '__main__':
    generate()
