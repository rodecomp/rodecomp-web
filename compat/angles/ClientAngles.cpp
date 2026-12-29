#include "Utility/Math/AffineMatrix.h"

#include <cmath>

// Function replacements only, not a substitute for the matrix/table TU.
// FSIN/FCOS leave finite out-of-range operands in ST(0) with C2 set.
// For ordinary angles use binary64 libm before the FSTP binary32 rounding.
// This does not emulate x87 range-reduction error at large magnitudes.

// FUNCTION: fn_02038
float ClientCos(float radians) {
  if (std::isfinite(radians) && std::fabs(radians) >= 0x1p63f) {
    return radians;
  }
  return static_cast<float>(std::cos(static_cast<double>(radians)));
}

// FUNCTION: fn_02039
float ClientSin(float radians) {
  if (std::isfinite(radians) && std::fabs(radians) >= 0x1p63f) {
    return radians;
  }
  return static_cast<float>(std::sin(static_cast<double>(radians)));
}

// FUNCTION: fn_02040
float SquareRoot(float value) {
  return std::sqrt(value);
}
