# Nuz' views for PopTracker (C267, experiment)

Goal: the "Atlas" layout of Piway's Nuz' Studio (P1W4Y/Nuz-Studio) on Windows: several tracker panels around the game
(map that follows the player, pinned Kanto map, items, events, fly destinations), all showing ONE tracker.

The official PopTracker shows one layout per window. `patch_poptracker.py` adds one feature to PopTracker v0.36.0:
with `NUZ_VIEWS=key1,key2,...` in the environment it opens one extra window per pack layout key, titled
`PopTracker view: <key>`, sharing the tracker of the main window (same pack, Lua state and Archipelago connection).
Without `NUZ_VIEWS` PopTracker is unchanged.

Checked on Windows 11 (2026-12-15): five views (`map_layout_vertical,overworld,item_grid,event_grid,fly_unlock_grid`)
open with the Nuz' pack; a click on an item in the `item_grid` view lights it in the main window too (shared state).
Map tabs follow the player in every view: each view's tabs listen to the pack's `ActivateTab` hint (trackerview.cpp).
C273: a hovered item shows its name in a tooltip (the views have no toolbar, where PopTracker's main window writes it).

PopTracker is GPL-3.0: a build we ship must come with this patch and these steps (source of the changes).

## Build (Windows, MSYS2) — keep every path free of spaces

The GNU tools (libtool, windres, meson) break on `D:\Apps\Beta LeafGreen`; the build lives in `D:\Apps\nuzbuild`.

1. MSYS2 base (`msys2-base-x86_64-latest.sfx.exe -y -oD:\Apps\nuzbuild`), then in `msys64\usr\bin\bash -lc` with
   `MSYSTEM=MINGW64`: `pacman -Syu` (twice), then
   `pacman -S base-devel coreutils make wget autotools mingw-w64-x86_64-toolchain mingw-w64-x86_64-freetype
   mingw-w64-x86_64-libpng mingw-w64-x86_64-libjpeg-turbo mingw-w64-x86_64-libwebp mingw-w64-x86_64-zlib
   mingw-w64-x86_64-meson mingw-w64-x86_64-ninja mingw-w64-x86_64-pkgconf p7zip jq`.
2. OpenSSL 3.x: MSYS2 now ships OpenSSL 4, whose opaque ASN1 types break PopTracker's bundled asio.
   `pacman -U https://repo.msys2.org/mingw/mingw64/mingw-w64-x86_64-openssl-3.6.5-1-any.pkg.tar.zst`
3. `git clone --depth 1 --branch v0.36.0 --recurse-submodules --shallow-submodules https://github.com/black-sliver/PopTracker.git poptracker-src`
4. SDL2, SDL2_image, SDL2_ttf (MSYS2 dropped the SDL2 packages; PopTracker's release script builds them):
   `export LD=ld` (gcc reports an ld path that libtool misreads otherwise), then in `poptracker-src/win32-lib-src`:
   `bash ../win32/native-compile-libs-win32.sh`. SDL_image/SDL_ttf look for an installed SDL2: configure SDL2 once more
   in `build/x86_64/sdl` with `--prefix=/mingw64` (same flags as the script) and `make install`, then rerun the script.
5. `py -3 patch_poptracker.py poptracker-src`
6. `meson setup build -Dcpp_args="-I$L/include" -Dcpp_link_args="-L$L/lib -lpng -ljpeg -limm32 -lwinmm -lversion"`
   with `L=D:/Apps/nuzbuild/poptracker-src/win32-lib/x86_64` (no `realpath`), then `meson compile -C build`.
   Result: `build/poptracker.exe`, static (system DLLs only); `strip -o poptracker_nuz.exe build/poptracker.exe`
   (94 MB with debug symbols, 15 MB stripped). Run it next to PopTracker's `assets/` folder.

First start of a portable PopTracker asks two questions; pre-answer them in
`portable-config/PopTracker/PopTracker.json`: `{"check_for_updates": false, "add_emo_packs": false}`.
