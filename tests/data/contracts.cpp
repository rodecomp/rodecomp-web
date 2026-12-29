#include <cassert>
#include <fstream>
#include <json/json.h>
#include <jsoncons/json.hpp>
#include "platform/data/EntryQueue.h"
#include "platform/data/Decode.h"
#include "platform/data/Matrix.h"
#include <vector>

// The pin supplies this constructor in the Windows-only TableMng.cpp.
YExcel::BasicExcel::BasicExcel() = default;

void spreadsheet() {
    {
        YExcel::BasicExcel book;
        book.New(1);
        auto sheet = book.GetWorksheet(size_t{0});
        sheet->Cell(0, 0)->SetString("header");
        for (int r : {3, 5}) {
            sheet->Cell(r, 0)->SetInteger(r);
            sheet->Cell(r, 1)->SetString("Arena");
            sheet->Cell(r, 2)->SetWString(L"서울");
            for (int i = 3; i <= 11; ++i) sheet->Cell(r, i)->SetInteger(i);
            for (int i = 12; i <= 16; ++i) sheet->Cell(r, i)->SetString("probe");
        }
        assert(book.SaveAs("queue.xls"));
    }
    YExcel::BasicExcel book;
    assert(book.Load("queue.xls"));
    auto sheet = book.GetWorksheet(size_t{0});
    assert(sheet && sheet->GetTotalRows() == 6);
    auto entries = data::importQueues(*sheet);
    assert(entries && entries->size() == 2 && entries->contains(5));
    const auto& row = entries->at(3);
    assert(std::get<std::wstring>(row.description) == L"서울");
    assert(std::get<std::string>(row.name) == "Arena" && std::get<std::string>(row.bitmap) == "probe");
    assert(row.minLevel == 3 && row.maxLevel == 4 && row.flags[3] == 8 && row.limitType == 9);
    assert(row.limitValue == 10 && row.limitValueEnd == 11);
    sheet->Cell(5, 0)->SetInteger(3);
    assert(!data::importQueues(*sheet));
    sheet->Cell(5, 0)->SetInteger(5);
    sheet->Cell(5, 4)->SetString("invalid");
    assert(!data::importQueues(*sheet));
}

void json() {
    Json::Reader reader;
    Json::Value response;
    assert(reader.parse(R"({"code":1,"version":23})", response));
    assert(response["code"].asInt() == 1 && response["version"].asInt() == 23);
    assert(reader.parse("{}", response) && !response.isMember("version"));
    assert(!reader.parse("{\"version\":", response));
    auto config = jsoncons::json::parse(R"({"id":9,"scale":1.25,"text":"\u2603"})");
    assert(config["id"].as<int>() == 9 && config["scale"].as<double>() == 1.25);
    assert(config["text"].as<std::string>() == "☃" && !config.contains("missing"));
    try {
        jsoncons::json::parse("[1,");
        assert(false);
    } catch (const jsoncons::ser_error&) {}
}

std::vector<uint8_t> fixture(const char* name) {
    std::ifstream file(name, std::ios::binary);
    assert(file);
    return {std::istreambuf_iterator<char>(file), {}};
}

void decode() {
    using namespace data;
    auto z = fixture("probe.z");
    uint8_t bytes[20];
    assert(inflateBlock(z, bytes) && !memcmp(bytes, "probeprobeprobeprobe", 20));
    assert(!inflateBlock(z, Buffer(bytes).first(19)));
    z.pop_back();
    assert(!inflateBlock(z, bytes));
    // Five literals, ten-byte match at offset five, five final literals.
    uint8_t block[]{0x56,'p','r','o','b','e',5,0,0x50,'p','r','o','b','e'};
    memset(bytes, 0, sizeof bytes);
    assert(lz4Block(block, bytes) && !memcmp(bytes, "probeprobeprobeprobe", 20));
    assert(!lz4Block(block, Buffer(bytes).first(19)));
    assert(!lz4Block(Bytes(block).first(7), bytes));
    auto png = fixture("palette.png");
    uint8_t pixels[16];
    constexpr uint8_t expected[]{255,0,0,128, 0,255,0,0, 0,255,0,0, 255,0,0,128};
    assert(pngRgba(png, 2, 2, pixels) && !memcmp(pixels, expected, 16));
    assert(!pngRgba(png, 1, 4, pixels));
    assert(!pngRgba(Bytes(png).first(png.size()-20), 2, 2, pixels));
    png[0] = 0;
    assert(!pngRgba(png, 2, 2, pixels));
    uint8_t abc[]{'a','b','c'};
    assert(XXH32(abc, 3, 0) == 0x32d153ff && XXH32(abc, 0, 1) == 0x0b2cb792);
    assert(XXH3_64bits(abc, 3) == 0x78af5f94892f3950ULL);
    constexpr uint64_t low = 0x78af5f94892f3950ULL, high = 0x06b05ab6733a6185ULL;
    assert(matches128(abc, low, high) && !matches128(abc, high, low));
    abc[2] ^= 1;
    assert(!matches128(abc, low, high));
}

void matrices() {
    using namespace data;
    Matrix scale{{{2,0,0,0},{0,3,0,0},{0,0,4,0},{0,0,0,1}}};
    Matrix move{{{1,0,0,0},{0,1,0,0},{0,0,1,0},{5,6,7,1}}};
    Row point{1,2,3,1};
    assert((transform(point, multiply(scale, move)) == Row{7,12,19,1}));
    assert((transform(point, multiply(move, scale)) == Row{12,24,40,1}));
    auto proj = perspectiveLH(2, 4, 1, 2);
    assert(proj && (transform({1,2,1,1}, *proj) == Row{1,1,0,1}));
    assert((transform({0,0,2,1}, *proj) == Row{0,0,2,2}));
    assert(transform({0,0,-1,1}, *proj)[3] < 0);
    assert(!perspectiveLH(2,4,1,1) && !perspectiveLH(0,4,1,2));
    // Single-precision ties to even, including negative values.
    assert((transform({0x1p24f,-0x1p24f,0x1p24f,1}, Matrix{{{1,0,0,0},{0,1,0,0},
        {0,0,1,0},{1,-1,3,1}}}) == Row{16777216,-16777216,16777220,1}));
}

int main() {
    matrices();
    decode();
    json();
    spreadsheet();
}
