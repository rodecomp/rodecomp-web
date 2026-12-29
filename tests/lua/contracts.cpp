#include "platform/lua/Runtime.h"
extern "C" {
#include <lua.h>
#include <lauxlib.h>
}
#include <cstdio>
#include <cstdlib>
#include <string>

using namespace web::lua;
using namespace std::literals;
#define CHECK(x) do { if (!(x)) { std::fprintf(stderr, "line %d: %s\n", __LINE__, #x); std::abort(); } } while (0)

Resource script(std::string_view code) { return {"data/main.lua", Availability::ready, code}; }

int main() {
    Resource files[] = {{"data/value", Availability::ready, "a\0b"sv},
                        {"data/pending", Availability::pending, "secret"},
                        {"data/missing", Availability::missing},
                        {"../outside", Availability::ready, "secret"}};
    auto source = script("local x = readResource('data/value'); if x == 'a\\000b' then "
                         "return 4294967296.125 + math.sqrt(9) end");
    auto result = run(source, files);
    CHECK(result.status == Status::ok && result.number == 4294967299.125);
    auto L = luaL_newstate();
    CHECK(L && !luaL_loadbuffer(L, source.bytes.data(), source.bytes.size(), "buf"));
    std::string bytes;
    CHECK(!lua_dump(L, [](lua_State*, const void* p, size_t n, void* dest) {
        if (n) static_cast<std::string*>(dest)->append(static_cast<const char*>(p), n);
        return 0;
    }, &bytes));
    lua_close(L);
    CHECK(bytes.starts_with("\x1bLua\x51\x00\x01\x04\x04\x04\x08\x00"sv));
    CHECK(bytes.find("\x00\x00\x02\x00\x00\x00\xf0\x41"sv) != bytes.npos);
    auto binary = script(bytes);
    auto compiled = run(source, files, {}, &binary);
    CHECK(compiled.status == Status::ok && compiled.number == result.number);
    CHECK(run(binary).status == Status::denied);
    for (size_t i : {size_t(4), size_t(8), size_t(10), bytes.size()-1}) {
        bytes[i] ^= 1;
        CHECK(run(source, files, {}, &binary).status == Status::bytecodeMismatch);
        bytes[i] ^= 1;
    }
    binary.bytes.remove_suffix(1);
    CHECK(run(source, files, {}, &binary).status == Status::bytecodeMismatch);
    CHECK(run(files[1]).status == Status::pending);
    CHECK(run(files[2]).status == Status::missing);
    CHECK(run(files[3]).status == Status::denied);
    CHECK(run(script("readResource('data/pending')"), files).status == Status::pending);
    CHECK(run(script("readResource('data/missing')"), files).status == Status::missing);
    for (auto path : {"../outside", "data/unlisted", "/etc/passwd", "C:/file", "https://example.org", "data/value\\000"})
        CHECK(run(script("readResource('"s + path + "')"), files).status == Status::denied);
    for (auto code : {"os.execute('x')", "io.open('x')", "require('x')", "loadfile('x')", "dofile('x')",
                      "loadstring('x')", "package.loadlib('x')", "debug.getregistry()", "js.eval('x')",
                      "fetch('x')", "pcall(function() end)", "math.random()"}) {
        result = run(script(code));
        CHECK(result.status == Status::runtime && result.error[0]);
    }
    CHECK(run(script("return {}")).status == Status::badResult);
    CHECK(run(script("return (")).status == Status::syntax);
    CHECK(run(script("return '" + std::string(40000, 'a') + "'"), {}, {.memory=32768}).status == Status::memory);
    CHECK(run(script(std::string(65537, ' '))).status == Status::sourceLimit);
    CHECK(run(script("while true do end"), {}, {.instructions=500}).status == Status::instructions);
    CHECK(run(source, files, {.memory=1}).status == Status::memory);
    CHECK(run(script("local s='a'; while true do s=s..s end"), {}, {.memory=32768}).status == Status::memory);
    CHECK(run(source, files, {.readBytes=2}).status == Status::readLimit);
    CHECK(run(source, files, {.reads=0}).status == Status::readLimit);
    CHECK(run(script("x=7")).status == Status::ok);
    CHECK(run(script("return x or 12")).number == 12);
    std::puts("Lua 5.1.4 wasm32: source/binary, double, capabilities, readiness, limits and isolation passed");
}
