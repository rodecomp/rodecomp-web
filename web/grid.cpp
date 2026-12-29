#include "Utility/Math/RadialGrid.h"

extern "C" float grid_coordinate(int index, int axis) {
    static const auto points = GenerateRadialGrid({3.5f, -2.0f}, 1);
    const auto& point = points.at(index);
    return axis == 0 ? point.x : point.y;
}
