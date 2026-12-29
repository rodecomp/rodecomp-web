#pragma once
#include <BasicExcel.hpp>
#include <array>
#include <map>
#include <optional>
#include <string>
#include <variant>

namespace data {
// Preserve byte strings and UTF-16 code units separately until locale selection.
using ExcelText = std::variant<std::string, std::wstring>;
struct EntryQueue {
    ExcelText name, description;
    int minLevel, maxLevel;
    std::array<unsigned char, 4> flags;
    unsigned char limitType;
    int limitValue, limitValueEnd;
    ExcelText details, rules, reward, extra, bitmap;
};
using Queues = std::map<unsigned, EntryQueue>;

// Only use worksheets from trusted workbooks. BasicExcel does not validate OLE bounds.
inline std::optional<Queues> importQueues(YExcel::BasicExcelWorksheet& sheet) {
    using Cell = YExcel::BasicExcelCell;
    Queues rows;
    if (sheet.GetTotalCols() < 17 || sheet.GetTotalRows() < 3) return {};
    for (size_t r = 3; r < sheet.GetTotalRows(); ++r) {
        auto cell = [&](size_t col) { return sheet.Cell(r, col); };
        if (cell(0)->Type() == Cell::UNDEFINED) continue;
        if (cell(0)->Type() != Cell::INT) return {};
        int id = cell(0)->GetInteger();
        if (!id) continue;
        auto [it, inserted] = rows.try_emplace(id);
        if (!inserted) return {};
        auto& row = it->second;
        auto text = [&](size_t col, ExcelText& out) {
            auto c = cell(col);
            switch (c->Type()) {
                case Cell::STRING: out = c->GetString(); return true;
                case Cell::WSTRING: out = c->GetWString(); return true;
                case Cell::UNDEFINED: return true;
                default: return false;
            }
        };
        if (!text(1,row.name) || !text(2,row.description) || !text(12,row.details) ||
            !text(13,row.rules) || !text(14,row.reward) || !text(15,row.extra) ||
            !text(16,row.bitmap)) return {};
        for (int col = 3; col <= 11; ++col)
            if (cell(col)->Type() != Cell::INT) return {};
        row.minLevel = cell(3)->GetInteger();
        row.maxLevel = cell(4)->GetInteger();
        for (int i = 0; i < 4; ++i) row.flags[i] = static_cast<unsigned char>(cell(5+i)->GetInteger());
        row.limitType = static_cast<unsigned char>(cell(9)->GetInteger());
        row.limitValue = cell(10)->GetInteger();
        row.limitValueEnd = cell(11)->GetInteger();
    }
    return rows;
}
}
