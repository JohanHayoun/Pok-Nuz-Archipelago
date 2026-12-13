"""Windows port of integration_c243/evidence/run_lua.py: run a plain-Lua test
harness (no emulator) with BizHawk's own lua54.dll instead of Linux liblua5.4.

  py -3 tools/run_lua_win.py <bizhawk dir> <test.lua> arg1 arg2 ...
"""
import ctypes as c, json, os, sys
from pathlib import Path

biz = Path(sys.argv[1]).resolve()
os.add_dll_directory(str(biz / 'dll'))
lib = c.CDLL(str(biz / 'dll' / 'lua54.dll')); P = c.c_void_p
lib.luaL_newstate.restype = P; lib.luaL_openlibs.argtypes = [P]; lib.luaL_loadstring.argtypes = [P, c.c_char_p]
lib.lua_pcallk.argtypes = [P, c.c_int, c.c_int, c.c_int, c.c_longlong, P]
lib.lua_tolstring.argtypes = [P, c.c_int, P]; lib.lua_tolstring.restype = c.c_char_p; lib.lua_close.argtypes = [P]
L = lib.luaL_newstate(); lib.luaL_openlibs(L)
try:
    script = 'arg={' + ','.join(json.dumps(a, ensure_ascii=False) for a in sys.argv[3:]) + '}; dofile(' + json.dumps(sys.argv[2]) + ')'
    rc = lib.luaL_loadstring(L, script.encode()) or lib.lua_pcallk(L, 0, 0, 0, 0, None)
    if rc: raise RuntimeError(lib.lua_tolstring(L, -1, None).decode())
finally:
    lib.lua_close(L)
