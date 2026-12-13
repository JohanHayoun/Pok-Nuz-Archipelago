# Pokemon Nuz' — beta setup

Based on the original Pokemon FireRed and LeafGreen APWorld by Vyneras.

1. Install Archipelago and BizHawk. Install **pokemon_nuz.apworld** in custom_worlds (one Nuz' build only). The original pokemon_frlg.apworld can remain installed separately.
2. Generate template options in Archipelago Launcher and select **Pokemon Nuz'**. Edit the resulting YAML and generate the multiworld. Nuz' supports the English LeafGreen Rev 1 ROM (MD5 `9d33a02159e018d09073e700e1fd10fd`). The FireRed suffix is reserved, not a supported Nuz' ROM.
3. Open the `.apnuzleafgreen` patch with the Archipelago Launcher / BizHawk Client and select your original LeafGreen Rev 1 ROM when prompted. Keep the `.gba` produced for this seed separate from previous builds and classic Pokemon.
4. Open the patched ROM in BizHawk. In Tools > Lua Console, open Archipelago's `data/lua/connector_bizhawk_generic.lua` and keep it open. The client should report the Pokemon Nuz' handler. Connect to the room address and port.
5. For PopTracker install the matching Nuz' English tracker pack, select it, and connect with the Nuz' slot name. Do not select the original FRLG tracker for this slot.

Legacy seeds, ROMs and saves are not migrated automatically. Keep the matching original APWorld and tracker in a separate environment for them. This is a beta identity candidate; gameplay and supported ROM revision are inherited from C220.
