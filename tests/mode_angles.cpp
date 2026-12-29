#include "Utility/Math/AffineMatrix.h"
#include <cassert>
#include <cmath>
int main() {
    CreateTrigonometricTable();
    assert(std::abs(ClientSine(90)-1.0f)<1e-6f);
    assert(std::abs(ClientCosine(180)+1.0f)<1e-6f);
    assert(ClientSine(450)==ClientSine(90));
    assert(ClientSine(-721)==ClientSine(-1));
    const float endpoint=g_sinTable[721];
    assert(endpoint==-g_sinTable[360]);
    g_sinTable[721]=123;
    CreateTrigonometricTable();
    assert(g_sinTable[721]==endpoint);
}
