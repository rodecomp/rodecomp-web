#pragma once
// How the game's window text is drawn. A plugin may change each one before it is used.
struct TextStyle {
    const char* face; // A font of the system, or empty for the page's Korean one.
    int height;       // Of the line, or of the letters when negative, as in CreateFont.
    int weight;       // 1 to 1000
    bool italic;
    unsigned page;    // The code page of the text.
};
extern void (*adjustTextStyle)(TextStyle&);
