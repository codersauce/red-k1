/* User code runs in a worker with an instruction hook and a deadline.
 * Compiling a settings rule in the editor never invokes its chunk. */
#include <stdint.h>
#include <stdlib.h>
#include "lua.h"
#include "lauxlib.h"
#include "lualib.h"
#include "../vendor/utf8proc/utf8proc.h"

/* Lua keeps the allocator context until its last free in lua_close. */
struct heap { size_t used, limit; };

static void *bounded_alloc(void *ud, void *p, size_t old, size_t n) {
    struct heap *heap = ud;
    if (p == NULL) old = 0;
    size_t base = heap->used - old;
    if (!n) {
        free(p);
        heap->used = base;
        return NULL;
    }
    if (n > heap->limit - base) return NULL;
    void *q = realloc(p, n);
    if (q) heap->used = base + n;
    return q;
}
static void stop_loop(lua_State *s, lua_Debug *ar) {
    (void)ar;
    luaL_error(s, "plugin instruction limit exceeded");
}
/* Only the trusted loader needs source locations. Expose neither the debug
 * library nor access to a function's environment to the plugin. */
static int source_trace(lua_State *s) {
    luaL_traceback(s, s, lua_tostring(s, 1), 0);
    return 1;
}
static int source_location(lua_State *s) {
    luaL_checktype(s, 1, LUA_TFUNCTION);
    lua_Debug info;
    lua_pushvalue(s, 1);
    if (!lua_getinfo(s, ">S", &info)) return 0;
    lua_pushstring(s, info.source[0] == '@' ? info.source + 1 : info.source);
    lua_pushinteger(s, info.linedefined);
    return 2;
}

/* Lua's string case conversion is byte-oriented. Husk strings contain
 * scalars, including when no UTF-8 locale is installed on the host. */
static int scalar_case(lua_State *s) {
    size_t n;
    const char *text = luaL_checklstring(s, 1, &n);
    int upper = lua_toboolean(s, 2);
    luaL_Buffer out;
    luaL_buffinit(s, &out);
    for (size_t i = 0; i < n;) {
        int32_t cp;
        utf8proc_ssize_t length = utf8proc_iterate((const uint8_t *)text + i,
                                                  (utf8proc_ssize_t)(n - i), &cp);
        if (length < 1) return luaL_error(s, "expected UTF-8");
        i += (size_t)length;
        if (upper && cp == 0xdf) {
            luaL_addstring(&out, "SS");
            continue;
        }
        uint8_t encoded[4];
        cp = upper ? utf8proc_toupper(cp) : utf8proc_tolower(cp);
        size_t bytes = (size_t)utf8proc_encode_char(cp, encoded);
        luaL_addlstring(&out, (const char *)encoded, bytes);
    }
    luaL_pushresult(&out);
    return 1;
}

lua_State *rk_lua_new(size_t limit) {
    struct heap *heap = malloc(sizeof *heap);
    if (!heap) return NULL;
    *heap = (struct heap){0, limit};
    lua_State *s = lua_newstate(bounded_alloc, heap, luaL_makeseed(NULL));
    if (!s) free(heap);
    return s;
}
void rk_lua_close(lua_State *s) {
    void *heap;
    lua_getallocf(s, &heap);
    lua_close(s);
    free(heap);
}
void rk_lua_libraries(lua_State *s) {
    luaL_requiref(s, "_G", luaopen_base, 1);
    luaL_requiref(s, LUA_TABLIBNAME, luaopen_table, 1);
    luaL_requiref(s, LUA_MATHLIBNAME, luaopen_math, 1);
    luaL_requiref(s, LUA_STRLIBNAME, luaopen_string, 1);
    luaL_requiref(s, LUA_UTF8LIBNAME, luaopen_utf8, 1);
    lua_settop(s, 0);
}
lua_State *rk_lua_worker(void) {
    lua_State *s = rk_lua_new(64 * 1024 * 1024);
    if (!s) return NULL;
    rk_lua_libraries(s);
    luaL_requiref(s, LUA_COLIBNAME, luaopen_coroutine, 1);
    lua_settop(s, 0);
    lua_pushcfunction(s, source_trace);
    lua_setglobal(s, "source_trace");
    lua_pushcfunction(s, source_location);
    lua_setglobal(s, "source_location");
    lua_pushcfunction(s, scalar_case);
    lua_setglobal(s, "scalar_case");
    return s;
}
int rk_lua_load(lua_State *s, const char *src, size_t n, const char *name) {
    if (luaL_loadbufferx(s, src, n, name, "t") || lua_pcall(s, 0, 1, 0)) return 0;
    lua_setglobal(s, name);
    return 1;
}
int rk_lua_invoke(lua_State *s, int args, int instructions) {
    lua_sethook(s, stop_loop, LUA_MASKCOUNT, instructions);
    int rc = lua_pcall(s, args, 1, 0);
    lua_sethook(s, NULL, 0, 0);
    return rc == LUA_OK;
}
int rk_lua_call(lua_State *s, const char *name, const char *data, size_t len) {
    lua_settop(s, 0);
    lua_getglobal(s, name);
    lua_pushlstring(s, data, len);
    return rk_lua_invoke(s, 1, 4000000);
}
