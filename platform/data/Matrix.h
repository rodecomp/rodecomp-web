#pragma once
#include <array>
#include <cmath>
#include <optional>

namespace data {
using Row = std::array<float, 4>;
using Matrix = std::array<Row, 4>;

// D3DX row vectors: v * world * view * projection. Compile without contraction.
inline Row transform(Row v, const Matrix& m) {
    Row result;
    for (int j = 0; j < 4; ++j)
        result[j] = v[0]*m[0][j] + v[1]*m[1][j] + v[2]*m[2][j] + v[3]*m[3][j];
    return result;
}

inline Matrix multiply(const Matrix& a, const Matrix& b) {
    return {transform(a[0], b), transform(a[1], b), transform(a[2], b), transform(a[3], b)};
}

// D3D depth [0,1], positive Z forward. Reject non-finite or reversed frusta.
inline std::optional<Matrix> perspectiveLH(float width, float height, float nearZ, float farZ) {
    if (!(width > 0 && height > 0 && nearZ > 0 && farZ > nearZ &&
          std::isfinite(width) && std::isfinite(height))) return {};
    float q = farZ / (farZ - nearZ);
    float x = 2 * nearZ / width, y = 2 * nearZ / height, z = -nearZ * q;
    if (!(x > 0 && y > 0 && std::isfinite(x) && std::isfinite(y) && std::isfinite(z))) return {};
    return Matrix{{{x,0,0,0}, {0,y,0,0}, {0,0,q,1}, {0,0,z,0}}};
}
}
