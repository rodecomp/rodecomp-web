// ReShade's compiler writes GLSL 4.30. WebGL2 takes GLSL ES 3.00.
#pragma once
#include <string>
#include <utility>
#include <vector>

namespace webgl {
struct Translated {
    std::string text;
    std::vector<std::pair<std::string,int>> samplers; // Each with its texture unit.
};
Translated translate(const std::string& source,bool vertex);
}
