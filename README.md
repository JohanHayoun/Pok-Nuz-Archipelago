# Pokémon Nuz'

**Nuzlocke rules for Archipelago, in Pokémon LeafGreen.** Pokémon Nuz' is an [Archipelago](https://archipelago.gg)
world for Pokémon LeafGreen (USA/Europe, Rev 1), built on the Pokémon FireRed/LeafGreen APWorld. The Nuzlocke
rules are enforced by the game itself: one Pokémon per zone, level caps, what happens when a Pokémon faints,
and safe saves, solo or in a multiworld with other games.

> Beta. Bugs are expected: see "Found a bug?" below. Testers welcome!

## What you get
- **A one-button launcher** in the Archipelago Launcher (the "Pokemon Nuz'" card, French or English):
  play solo with recommended settings, host a game (on archipelago.gg or your PC), join one by address or room
  link, resume a recent game, or make your YAML.
- **All in one window (Atlas)** (Windows): the game, the tracker and the Archipelago client in one window, the
  tracker split into panels around the game (map that follows you, Kanto, Fly, team, zone objective, items) and an
  item history showing who sent what to whom.
- **Tracker packs** for [PopTracker](https://github.com/black-sliver/PopTracker), English and French, connected
  automatically.
- **Save protection**: saves are secured by the launcher; always start the game from the card.

## Download and install
Download **`pokemon_nuz.apworld`** from the latest [release](../../releases/latest) (one file: the world, the
tracker packs, the launcher and the all-in-one window).

You need Windows, [Archipelago](https://github.com/ArchipelagoMW/Archipelago/releases) 0.6.8,
[BizHawk](https://github.com/TASEmulators/BizHawk/releases) 2.11.1 and **your own Pokémon LeafGreen ROM
(USA/Europe, Rev 1). No ROM is provided.**

1. Double-click `pokemon_nuz.apworld` (or Archipelago Launcher > "Install APWorld").
2. Open the Archipelago Launcher and click the **Pokemon Nuz'** card.
3. The first time, give the BizHawk folder and your ROM. No BizHawk 2.11.1? The card installs it for you
   (official build), and PopTracker too.

Every button is explained in [LISEZ-MOI_README.txt](kit_testers/LISEZ-MOI_README.txt) (French and English).

## Found a bug?
Press **F12** (or hold **L + R + Select** for one second) right when it happens. The game saves a screenshot, the
game state and your save in the `nuz_logs` folder of your Archipelago folder. Send that session folder (zipped)
with one sentence: what happened and what you expected.

## Credits
- **Vyneras**: Pokémon Nuz', the Pokémon FireRed/LeafGreen APWorld and its tracker pack it is built on.
- **Piway** (P1W4Y): [Nuz' Studio](https://github.com/P1W4Y/Nuz-Studio), where the all-in-one window and its
  Atlas layout come from, and beta testing.
- **Chima**: beta testing.
- [Archipelago](https://github.com/ArchipelagoMW/Archipelago) (MIT), [BizHawk](https://github.com/TASEmulators/BizHawk),
  [PopTracker](https://github.com/black-sliver/PopTracker) by black-sliver (GPL-3.0; our small change is in
  `native/poptracker_views`), [LuaSocket](https://github.com/lunarmodules/luasocket) (MIT).

Pokémon is © Nintendo, Creatures Inc. and Game Freak. This is a fan project, not affiliated with them. No ROM or
copyrighted game file is distributed here. Code under the MIT licence: see [LICENSE](LICENSE); third-party parts: [NOTICE.md](NOTICE.md).

## For developers
Repo map, build, tests and status: [DEVELOPMENT.md](DEVELOPMENT.md). Make a release: `py -3 tools/make_release.py --version <version> --build <C-number> --publish`.
