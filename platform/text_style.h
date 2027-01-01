#pragma once
#include <cstdint>
#include <vector>
// How the game's window text is drawn. A plugin may change each one before it is used.
struct TextStyle {
    const char* face; // A font of the system, or empty for the page's Korean one.
    int height;       // Of the line, or of the letters when negative, as in CreateFont.
    int weight;       // 1 to 1000
    bool italic;
    unsigned page;    // The code page of the text.
};
extern void (*adjustTextStyle)(TextStyle&);

// An empty pixel of a surface that a text touches. The surface itself can only be empty or filled there.
struct SoftPixel {
    std::uint32_t index;    // In the surface, row by row.
    std::uint32_t coverage; // 1 to 255
};
// A plugin may take these after each text: the surface's pixels, the text's color (0xffRRGGBB) and what it touched.
extern void (*keepSoftText)(const std::uint32_t* pixels,std::uint32_t color,const std::vector<SoftPixel>& touched);
