#include "Utility/Math/AffineMatrix.h"

#include <bit>
#include <cmath>
#include <cstdint>
#include <cstdio>

namespace {
using Unary = float (*)(float);
// Load the upstream declarations through a typed table even under optimization.
Unary volatile functions[] = {ClientCos, ClientSin, SquareRoot};
constexpr const char* names[] = {"ClientCos", "ClientSin", "SquareRoot"};
constexpr uint32_t expectedNaN = 0x7fc00000;
constexpr uint32_t sign = 0x80000000;

// Independent Python math results packed with struct.pack('f', result),
// except for x87 C2 pass-through. NaN payload/sign are not portable.
struct Vector {
  uint32_t input;
  uint32_t expected[3];
};
constexpr Vector vectors[] = {
    {0, {0x3f800000, 0, 0}},
    {1, {0x3f800000, 1, 0x1a3504f3}},
    {0x3f490fdb, {0x3f3504f3, 0x3f3504f3, 0x3f62dfc5}},
    // sqrt(1 + 2^-23) is just below the midpoint; the next input rounds up.
    {0x3f7fffff, {0x3f0a5141, 0x3f576aa4, 0x3f7fffff}},
    {0x3f800000, {0x3f0a5140, 0x3f576aa4, 0x3f800000}},
    {0x3f800001, {0x3f0a513f, 0x3f576aa6, 0x3f800000}},
    {0x3f800002, {0x3f0a513d, 0x3f576aa7, 0x3f800001}},
    // Adjacent binary32 inputs across pi/2, plus pi and 2*pi.
    {0x3fc90fda, {0x33a22169, 0x3f800000, 0x3fa06c99}},
    {0x3fc90fdb, {0xb33bbd2e, 0x3f800000, 0x3fa06c99}},
    {0x3fc90fdc, {0xb42eef4c, 0x3f800000, 0x3fa06c9a}},
    {0x40490fdb, {0xbf800000, 0xb3bbbd2e, 0x3fe2dfc5}},
    {0x40c90fdb, {0x3f800000, 0x343bbd2e, 0x40206c99}},
    {0x5f000000, {0x5f000000, 0x5f000000, 0x4f3504f3}},
    {0x7f7fffff, {0x7f7fffff, 0x7f7fffff, 0x5f7fffff}},
    {0x7f800000, {expectedNaN, expectedNaN, 0x7f800000}},
    {expectedNaN, {expectedNaN, expectedNaN, expectedNaN}},
};

bool check(const Vector& v) {
  for (unsigned i = 0; i < 3; ++i) {
    const float result = functions[i](std::bit_cast<float>(v.input));
    const auto bits = std::bit_cast<uint32_t>(result);
    if (v.expected[i] == expectedNaN ? !std::isnan(result) : bits != v.expected[i]) {
      std::fprintf(stderr, "%s(%08x): expected %08x, got %08x\n", names[i], v.input, v.expected[i], bits);
      return false;
    }
  }
  return true;
}
} // namespace

int main() {
  for (const auto& v : vectors) {
    const bool unchanged = v.input >= 0x5f000000 && v.input < 0x7f800000;
    const Vector negative{v.input | sign, {
        unchanged ? v.input | sign : v.expected[0],
        v.expected[1] == expectedNaN ? expectedNaN : v.expected[1] ^ sign,
        v.input == 0 ? sign : expectedNaN}};
    if (!check(v) || !check(negative)) {
      return 1;
    }
  }
  std::puts("ClientAngles: binary32 vectors passed");
}
