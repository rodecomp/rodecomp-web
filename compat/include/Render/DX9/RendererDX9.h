#pragma once
#include "Render/Renderer.h"
#include <list>
#include <vector>

// Shared game code casts to the desktop renderer only to reach the base class's
// Submit overloads. The browser backend implements the same base class.
using CRendererDX9 = CRenderer;
