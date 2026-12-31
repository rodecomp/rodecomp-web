#include "Utility/Math/RadialGrid.h"

static const auto& cells() {
    static const auto cells = GenerateCircleCells(3, -2, 1);
    return cells;
}
extern "C" int grid_size() { return static_cast<int>(cells().size()); }
extern "C" int grid_coordinate(int index, int axis) {
    const auto& cell = cells().at(index);
    return axis == 0 ? cell.first : cell.second;
}
