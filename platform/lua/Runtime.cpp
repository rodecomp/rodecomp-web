#include "Runtime.h"

extern "C" {
#include <lua.h>
#include <lauxlib.h>
#include <lualib.h>
}
#include <algorithm>
#include <cstdlib>
#include <cstring>
#include <limits>
#include <type_traits>

namespace web::lua {
namespace {
using namespace std::literals;
static_assert(LUA_RELEASE == "Lua 5.1.4"sv && sizeof(size_t) == 4);
static_assert(std::is_same_v<lua_Number, double> && std::numeric_limits<double>::is_iec559);
constexpr auto header = "\033Lua\x51\0\1\4\4\4\10\0"sv;

struct Context {
    std::string_view source, binary;
    std::span<const Resource> resources;
    Limits left;
    Result result{Status::ok};
};

Context& context(lua_State* L) {
    void* data;
    lua_getallocf(L, &data);
    return *static_cast<Context*>(data);
}

void* allocate(void* data, void* block, size_t oldSize, size_t size) {
    auto& left = static_cast<Context*>(data)->left.memory;
    if (size > oldSize && size - oldSize > left) return nullptr;
    if (!size) std::free(block);
    else {
        block = std::realloc(block, size);
        if (!block) return nullptr;
    }
    left += oldSize - size;
    return size ? block : nullptr;
}

int fail(lua_State* L, Status status, const char* message) {
    context(L).result.status = status;
    return luaL_error(L, "%s", message);
}

void count(lua_State* L, lua_Debug*) {
    if (!context(L).left.instructions--) fail(L, Status::instructions, "instruction quota");
}

bool valid(std::string_view name) {
    if (name.empty() || name.size() > 512) return false;
    for (unsigned char c : name)
        if (c < 33 || c > 126 || std::strchr("\\:*?\"<>|", c)) return false;
    for (;;) {
        auto slash = name.find('/');
        auto part = name.substr(0, slash);
        if (part.empty() || part.back() == '.') return false;
        if (slash == name.npos) return true;
        name.remove_prefix(slash + 1);
    }
}

Status availability(const Resource& resource) {
    if (!valid(resource.name)) return Status::denied;
    if (resource.state == Availability::pending) return Status::pending;
    if (resource.state != Availability::ready) return Status::missing;
    return Status::ok;
}

int readResource(lua_State* L) {
    auto& ctx = context(L);
    size_t size;
    auto path = luaL_checklstring(L, 1, &size);
    std::string_view name(path, size);
    if (valid(name)) {
        for (auto& item : ctx.resources) {
            if (item.name != name) continue;
            auto status = availability(item);
            if (status != Status::ok) return fail(L, status, "resource not ready");
            if (!ctx.left.reads-- || item.bytes.size() > ctx.left.readBytes)
                return fail(L, Status::readLimit, "resource quota");
            ctx.left.readBytes -= item.bytes.size();
            lua_pushlstring(L, item.bytes.empty() ? "" : item.bytes.data(), item.bytes.size());
            return 1;
        }
    }
    return fail(L, Status::denied, "resource denied");
}

int compare(lua_State*, const void* bytes, size_t size, void* data) {
    auto& rest = *static_cast<std::string_view*>(data);
    if (size > rest.size() || (size && std::memcmp(rest.data(), bytes, size))) return 1;
    rest.remove_prefix(size);
    return 0;
}

int execute(lua_State* L) {
    auto& ctx = context(L);
    // Do not open base (loaders, environment access, protected calls), debug,
    // package, coroutine, io, os or string patterns (unmetered C recursion).
    lua_settop(L, 0);
    luaopen_math(L);
    for (auto key : {"random", "randomseed"}) {
        lua_pushnil(L);
        lua_setfield(L, -2, key);
    }
    lua_pop(L, 1);
    lua_register(L, "readResource", readResource);
    if (int code = luaL_loadbuffer(L, ctx.source.empty() ? "" : ctx.source.data(), ctx.source.size(), "buf")) {
        ctx.result.status = code == LUA_ERRMEM ? Status::memory : Status::syntax;
        return lua_error(L);
    }
    if (!ctx.binary.empty()) {
        auto rest = ctx.binary;
        if (lua_dump(L, compare, &rest) || !rest.empty())
            return fail(L, Status::bytecodeMismatch, "binary does not match source");
        lua_pop(L, 1);
        if (int code = luaL_loadbuffer(L, ctx.binary.data(), ctx.binary.size(), "buf")) {
            ctx.result.status = code == LUA_ERRMEM ? Status::memory : Status::bytecodeMismatch;
            return lua_error(L);
        }
    }
    lua_sethook(L, count, LUA_MASKCOUNT, 1);
    lua_call(L, 0, 1);
    if (lua_type(L, -1) == LUA_TNUMBER) ctx.result.number = lua_tonumber(L, -1);
    else if (!lua_isnil(L, -1)) return fail(L, Status::badResult, "expected number or nil");
    return 0;
}
} // namespace

Result run(const Resource& source, std::span<const Resource> resources, Limits limits,
           const Resource* binary) {
    if (auto status = availability(source); status != Status::ok) return {status};
    if (source.bytes.size() > 65536) return {Status::sourceLimit};
    if (source.bytes.starts_with('\033')) return {Status::denied};
    if (binary) {
        if (auto status = availability(*binary); status != Status::ok) return {status};
        if (!binary->bytes.starts_with(header)) return {Status::bytecodeMismatch};
    }
    Context ctx{source.bytes, binary ? binary->bytes : ""sv, resources, limits};
    auto L = lua_newstate(allocate, &ctx);
    if (!L) return {Status::memory};
    int code = lua_cpcall(L, execute, nullptr);
    if (code) {
        if (code == LUA_ERRMEM) ctx.result.status = Status::memory;
        else if (ctx.result.status == Status::ok) ctx.result.status = Status::runtime;
        if (lua_type(L, -1) == LUA_TSTRING) {
            size_t length;
            auto text = lua_tolstring(L, -1, &length);
            std::memcpy(ctx.result.error, text, std::min(length, sizeof(ctx.result.error) - 1));
        }
    }
    lua_close(L);
    return ctx.result;
}
} // namespace web::lua
