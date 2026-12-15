"""Pokémon Nuz' one-button play launcher (Archipelago Launcher component).

Runs inside Archipelago's own Python (no separate install). Flows:
  Solo  : options form or YAML -> generate -> local hidden server -> patch -> Nuz launcher + client
  Host  : players = name + recommended settings (PRESETS) or a received YAML -> generate ->
          archipelago.gg upload page or server on this PC
  Join  : patch file + address -> patch -> Nuz launcher + client
  YAML  : options form -> save a YAML to send to the host

Command line (also used by the automated tests), after the component name:
  --solo <yaml>  |  --host [<yaml dir>] [--player NAME=PRESET ...] [--local-server PORT]
  |  --join <patch> --connect <addr>  |  --slot <name> --connect <addr or room link>  |  --resume last|<id>
  [--bizhawk <dir>] [--poptracker <exe>|install|none] [--lang fr|en] [--no-client] [--wait] [--upload (with --host)]
  [--one-window (C265: BizHawk, PopTracker and the client gathered in one window, Windows) [--layout atlas|classic]]
The Nuz launcher kit (launch_nuz.py, save_worker.py, connector/) is embedded in this apworld under
kit/ and extracted to <Archipelago user dir>/nuz_kit/<hash>/ before use.
"""
import hashlib, json, locale, os, pkgutil, runpy, shutil, socket, subprocess, sys, threading, time, zipfile
from pathlib import Path

GAME = "Pokemon Nuz'"
PATCH_SUFFIX = '.apnuzleafgreen'
NO_WINDOW = 0x08000000 if os.name == 'nt' else 0

# ----------------------------------------------------------------------------------- texts
T = {
    'title': ("Pokémon Nuz' — Jouer", "Pokémon Nuz' — Play"),
    'solo': ('Jouer en solo', 'Play solo'),
    'solo_d': ('Crée une partie pour vous seul et lance le jeu.', 'Creates a game just for you and starts it.'),
    'host': ('Héberger une partie', 'Host a game'),
    'host_d': ('Entrez le nom des joueurs et choisissez leurs réglages (ou leurs YAML), puis créez la partie.',
               "Enter the players' names and pick their settings (or use their YAML), then create the game."),
    'join': ('Rejoindre une partie', 'Join a game'),
    'join_d': ("Il suffit de l'adresse (ou du lien de la salle) envoyée par l'hôte et de votre nom de joueur.",
               'All you need is the address (or room link) from the host and your player name.'),
    'resume': ('Reprendre une partie', 'Resume a game'),
    'resume_d': ("Rouvre une partie récente là où vous l'avez laissée (serveur, jeu et tracker).",
                 'Reopens a recent game where you left it (server, game and tracker).'),
    'no_games': ('Aucune partie récente à reprendre.', 'No recent game to resume.'),
    'col_when': ('Dernière fois', 'Last played'), 'col_kind': ('Type', 'Type'), 'col_player': ('Joueur', 'Player'),
    'col_game': ('Partie', 'Game'),
    'kind_solo': ('Solo', 'Solo'), 'kind_host': ('Hébergée sur ce PC', 'Hosted on this PC'), 'kind_join': ('Rejointe', 'Joined'),
    'resume_btn': ('Reprendre', 'Resume'), 'forget': ('Retirer de la liste', 'Remove from the list'),
    'resume_address': ("Adresse du serveur. Si la salle archipelago.gg s'est endormie, son port a pu changer : "
                       "collez plutôt le lien de la salle (https://archipelago.gg/room/...), elle se réveillera toute seule.",
                       'Server address. If the archipelago.gg room went to sleep, its port may have changed: '
                       'paste the room link instead (https://archipelago.gg/room/...), it will wake up by itself.'),
    'waking': ('Connexion à la salle archipelago.gg (réveil si elle dort, jusqu\'à 2 min)…',
               'Connecting to the archipelago.gg room (waking it up if needed, up to 2 min)…'),
    'unreachable': ("Le serveur ne répond pas, ou une autre partie utilise maintenant cette adresse.\n"
                    "Si c'est une salle archipelago.gg endormie, utilisez le lien de la salle (https://archipelago.gg/room/...) : "
                    "elle se réveillera toute seule. Sinon, demandez la nouvelle adresse à l'hôte.",
                    'The server does not answer, or another game now uses this address.\n'
                    'If it is a sleeping archipelago.gg room, use the room link (https://archipelago.gg/room/...): '
                    'it will wake up by itself. Otherwise ask the host for the new address.'),
    'yaml': ('Créer mon YAML', 'Make my YAML'),
    'yaml_d': ("Choisissez vos options et enregistrez le fichier à envoyer à l'hôte.", 'Choose your options and save the file to send to the host.'),
    'settings': ('Dossier BizHawk…', 'BizHawk folder…'),
    'poptracker_btn': ('PopTracker…', 'PopTracker…'),
    'pop_title': ('Ouvrir aussi le tracker PopTracker ? Il montre la carte et vos checks, et se connecte tout seul.',
                  'Also open the PopTracker map tracker? It shows the map and your checks, and connects by itself.'),
    'pop_install': ('Le télécharger et l\'installer (7 Mo, GitHub officiel)', 'Download and install it (7 MB, official GitHub)'),
    'pop_choose': ('Je l\'ai déjà : choisir poptracker.exe…', 'I have it: choose poptracker.exe…'),
    'pop_no': ('Non merci', 'No thanks'),
    'pop_installing': ('Téléchargement de PopTracker…', 'Downloading PopTracker…'),
    'pop_failed': ("PopTracker n'a pas pu être installé. Le jeu se lance sans tracker.",
                   'PopTracker could not be installed. The game starts without a tracker.'),
    'pick_poptracker': ('Choisissez poptracker.exe', 'Choose poptracker.exe'),
    'poptracker_off': ('PopTracker désactivé.', 'PopTracker turned off.'),
    'lang': ('English', 'Français'),
    'name': ('Nom du joueur', 'Player name'),
    'start': ('Lancer', 'Start'),
    'save': ('Enregistrer…', 'Save…'),
    'use_yaml': ('Utiliser un fichier YAML…', 'Use a YAML file…'),
    'cancel': ('Annuler', 'Cancel'),
    'advanced': ('Options avancées…', 'Advanced options…'),
    'advanced_title': ('Options avancées', 'Advanced options'),
    'advanced_d': ("Toutes les autres options du YAML (textes du jeu, en français). Les listes (blanches, noires, "
                   "inventaire de départ…) se règlent dans un fichier YAML. Passez la souris sur une option pour son explication.",
                   'Every other YAML option (labels from the game, in French). Lists (whitelists, blacklists, starting '
                   'inventory…) are set in a YAML file. Hover an option to see what it does.'),
    'advanced_n': ('{n} option(s) avancée(s) modifiée(s)', '{n} advanced option(s) changed'),
    'advanced_short': ('{n} avancée(s)', '{n} advanced'),
    'defaults': ('Valeurs par défaut', 'Defaults'),
    'ok': ('OK', 'OK'), 'yes': ('Oui', 'Yes'), 'no': ('Non', 'No'),
    'pick_bizhawk': ('Choisissez le dossier de BizHawk (celui qui contient EmuHawk.exe)', 'Choose the BizHawk folder (the one with EmuHawk.exe)'),
    # C271: BizHawk must be 2.11.1 (the save protection reads BizHawk's internals and refuses other versions)
    'biz_none': ("Nuz' a besoin de BizHawk 2.11.1 (l'émulateur).", "Nuz' needs BizHawk 2.11.1 (the emulator)."),
    'biz_wrong': ("Votre BizHawk est la version {v}. Nuz' a besoin exactement de la version 2.11.1 : la protection des "
                  "sauvegardes refuse les autres versions.",
                  "Your BizHawk is version {v}. Nuz' needs exactly version 2.11.1: the save protection refuses other versions."),
    'biz_install': ("Installer BizHawk 2.11.1 pour Nuz' (98 Mo, GitHub officiel ; votre BizHawk n'est pas touché)",
                    "Install BizHawk 2.11.1 for Nuz' (98 MB, official GitHub; your BizHawk is not touched)"),
    'biz_choose': ("J'ai BizHawk 2.11.1 : choisir son dossier…", 'I have BizHawk 2.11.1: choose its folder…'),
    'biz_installing': ('Téléchargement de BizHawk 2.11.1 (98 Mo)…', 'Downloading BizHawk 2.11.1 (98 MB)…'),
    'biz_failed': ("BizHawk n'a pas pu être installé.", 'BizHawk could not be installed.'),
    'biz_installed': ('BizHawk 2.11.1 installé dans {d}', 'BizHawk 2.11.1 installed in {d}'),
    'biz_not_started': ("BizHawk n'a pas démarré. Sur un PC neuf, installez d'abord ses prérequis Windows "
                        "(BizHawk-Prereqs sur github.com/TASEmulators/BizHawk-Prereqs/releases), puis réessayez.",
                        "BizHawk did not start. On a fresh PC, first install its Windows prerequisites "
                        "(BizHawk-Prereqs at github.com/TASEmulators/BizHawk-Prereqs/releases), then try again."),
    'ap_newer': ("Archipelago {v} : Nuz' a été testé avec la 0.6.8. Si quelque chose ne marche pas, dites-le-nous.",
                 "Archipelago {v}: Nuz' was tested with 0.6.8. If something does not work, please tell us."),
    'no_emuhawk': ("EmuHawk.exe est introuvable dans ce dossier.", 'EmuHawk.exe is not in this folder.'),
    'first_bizhawk': ("BizHawk va s'ouvrir une fois pour créer ses réglages.\nFermez-le ensuite, le jeu se lancera.",
                      'BizHawk will open once to create its settings.\nClose it afterwards and the game will start.'),
    'generating': ('Génération de la partie…', 'Generating the game…'),
    'gen_failed': ('La génération a échoué :', 'Generation failed:'),
    'gen_no_room': ("Les autres jeux de la partie n'ont pas assez de place pour les Pokémon de {name} : "
                    "dans une partie à plusieurs, les {need} Pokémon d'un joueur Nuz' sont cachés dans les mondes des autres "
                    "joueurs, qui n'ont que {have} emplacements libres.\n\n"
                    "Ajoutez un joueur, ou utilisez des jeux plus grands (ou des réglages avec plus d'emplacements).",
                    "The other games in this multiworld do not have enough room for {name}'s Pokémon: in a multiplayer "
                    "game, a Nuz' player's {need} Pokémon are hidden in the other players' worlds, which only have {have} "
                    "free locations.\n\nAdd a player, or use bigger games (or settings with more locations)."),
    'patching': ('Création de la ROM…', 'Building the ROM…'),
    'patch_failed': ('La création de la ROM a échoué :', 'Building the ROM failed:'),
    'server': ('Démarrage du serveur…', 'Starting the server…'),
    'starting': ('Lancement de BizHawk…', 'Starting BizHawk…'),
    'playing': ('Bonne partie ! Fermez BizHawk pour terminer.', 'Have fun! Close BizHawk when you are done.'),
    'launch_failed': ('Le lancement a échoué :', 'Launch failed:'),
    'done': ('Partie terminée. Votre sauvegarde est conservée.', 'Session over. Your save is kept.'),
    'pick_yamls': ('Choisissez les YAML que des joueurs vous ont envoyés', 'Choose the YAML files players sent you'),
    'host_how': ('Comment héberger ?', 'How do you want to host?'),
    'uploading': ('Envoi de la partie sur archipelago.gg et création de la salle…', 'Uploading the game to archipelago.gg and creating the room…'),
    'upload_failed': ("L'envoi automatique sur archipelago.gg a échoué. La page d'envoi et le dossier de la partie vont s'ouvrir.",
                      'The automatic upload to archipelago.gg failed. The upload page and the game folder will open.'),
    'room_ready': ('La partie est prête sur archipelago.gg', 'The game is ready on archipelago.gg'),
    'room_ready_d': ("Envoyez ce lien aux joueurs : chacun clique « Rejoindre une partie », colle le lien et entre son nom. "
                     "Le lien marche aussi quand la salle s'est endormie (elle se réveille toute seule).",
                     'Send this link to the players: each clicks "Join a game", pastes the link and enters their name. '
                     'The link also works after the room went to sleep (it wakes up by itself).'),
    'copy': ('Copier', 'Copy'), 'copied': ('Lien copié !', 'Link copied!'), 'close': ('Fermer', 'Close'),
    'play_as': ('Vous jouez aussi ? Joueur :', 'Playing too? Player:'), 'play_now': ('Jouer maintenant', 'Play now'),
    'host_web': ('Sur archipelago.gg (recommandé : envoi automatique, rien à configurer)', 'On archipelago.gg (recommended: uploaded for you, nothing to set up)'),
    'host_local': ('Sur ce PC (port à ouvrir sur la box, ou Tailscale/ZeroTier)', 'On this PC (open a port on your router, or use Tailscale/ZeroTier)'),
    'host_web_steps': ("1. La page archipelago.gg/uploads va s'ouvrir, ainsi que le dossier de la partie.\n"
                       "2. Envoyez le fichier {zip} sur la page.\n"
                       "3. Cliquez « Create New Room » et copiez le lien de la page de la salle (https://archipelago.gg/room/...).\n"
                       "4. Envoyez ce lien aux joueurs : chacun clique « Rejoindre une partie » avec son nom.\n"
                       "   Le lien marche aussi quand la salle s'est endormie (elle se réveille toute seule).\n"
                       "5. Pour jouer vous-même : « Rejoindre une partie » avec votre fichier.",
                       "1. The archipelago.gg/uploads page and the game folder will open.\n"
                       "2. Upload the file {zip} on that page.\n"
                       "3. Click \"Create New Room\" and copy the link of the room page (https://archipelago.gg/room/...).\n"
                       "4. Send that link to the players: each clicks \"Join a game\" with their name.\n"
                       "   The link also works after the room went to sleep (it wakes up by itself).\n"
                       "5. To play yourself: \"Join a game\" with your file."),
    'host_local_steps': ("Le serveur tourne dans la fenêtre « Archipelago Server » (ne la fermez pas).\n"
                         "Adresse pour les joueurs : {addr}\n"
                         "Chaque joueur clique « Rejoindre une partie » avec cette adresse et son nom.\n"
                         "Le port {port} doit être ouvert sur votre box, ou utilisez l'adresse Tailscale/ZeroTier.\n"
                         "Pour jouer vous-même : « Rejoindre une partie », adresse localhost:{port}.",
                         "The server runs in the \"Archipelago Server\" window (keep it open).\n"
                         "Address for the players: {addr}\n"
                         "Each player clicks \"Join a game\" with this address and their name.\n"
                         "Port {port} must be open on your router, or use your Tailscale/ZeroTier address.\n"
                         "To play yourself: \"Join a game\", address localhost:{port}."),
    'slot': ('Votre nom de joueur dans la partie (celui de votre YAML)', 'Your player name in the game (the one in your YAML)'),
    'downloading': ('Téléchargement de votre partie depuis le serveur…', 'Downloading your game from the server…'),
    'download_failed': ("Impossible de récupérer votre partie depuis le serveur.\nChoisir un fichier .apnuzleafgreen à la place ?",
                        "Could not get your game from the server.\nChoose an .apnuzleafgreen file instead?"),
    'pick_patch': ('Choisissez votre fichier .apnuzleafgreen', 'Choose your .apnuzleafgreen file'),
    'address': ('Adresse du serveur ou lien de la salle\n(ex. archipelago.gg:38281 ou https://archipelago.gg/room/...)',
                'Server address or room link\n(e.g. archipelago.gg:38281 or https://archipelago.gg/room/...)'),
    'password': ('Mot de passe (facultatif)', 'Password (optional)'),
    'yaml_saved': ('YAML enregistré :', 'YAML saved:'),
    'busy': ('Une partie est déjà en cours dans cette fenêtre.', 'A game is already running from this window.'),
    'preset': ('Réglages recommandés', 'Recommended settings'),
    'custom': ('Personnalisés', 'Custom'),
    'custom_edit': ('Personnalisés…', 'Custom…'),
    'custom_d': ('Vos propres choix ci-dessous.', 'Your own choices below.'),
    'players': ('Joueurs de la partie', 'Players in the game'),
    'players_d': ("Ajoutez chaque joueur (vous compris) : son nom et ses réglages. Il rejoindra ensuite avec ce nom,\n"
                  "sans rien vous envoyer. Si un joueur vous a envoyé son YAML, ajoutez plutôt le fichier.",
                  "Add each player (yourself included): their name and their settings. They then join with that name,\n"
                  "nothing to send you. If a player sent you their YAML, add the file instead."),
    'col_name': ('Nom', 'Name'),
    'col_settings': ('Réglages', 'Settings'),
    'add_player': ('Ajouter', 'Add'),
    'add_yamls': ('Ajouter des YAML…', 'Add YAML files…'),
    'remove': ('Retirer', 'Remove'),
    'create': ('Créer la partie', 'Create the game'),
    'bad_name': ('Nom invalide ou déjà utilisé : {name}\n(16 caractères max : lettres, chiffres, espace, _ ou -)',
                 'Invalid or already used name: {name}\n(16 characters max: letters, digits, space, _ or -)'),
    'no_players': ('Ajoutez au moins un joueur.', 'Add at least one player.'),
    'one_window': ('Tout dans une fenêtre (Atlas)', 'All in one window (Atlas)'),
    'rom_note': ("Si Archipelago demande la ROM, choisissez votre Pokémon Version Vert Feuille (USA/Europe, Rev 1).",
                 'If Archipelago asks for the ROM, choose your Pokémon LeafGreen (USA/Europe, Rev 1).'),
}

# Options shown in the form: (yaml key, label fr, label en, [(value, fr, en)...], default value)
OPTIONS = [
    ('game_mode', 'Mode de jeu', 'Game mode',
     [('nuzlocke_connected', 'Connecté (Pokémon reçus par zone)', 'Connected (Pokémon received per zone)'),
      ('nuzlocke', 'Standard (captures classiques)', 'Standard (normal captures)')], 'nuzlocke_connected'),
    ('nuzlocke_check_mode', 'Validation des zones', 'Zone checks',
     [('zone_challenge', 'Challenge (battre les dresseurs)', 'Challenge (beat the trainers)'),
      ('enter_zone', 'Exploration (traverser la zone)', 'Exploration (cross the zone)')], 'zone_challenge'),
    ('nuzlocke_item_randomization', 'Objets mélangés', 'Shuffled items',
     [('objets_de_progression_uniquement', 'Objets de progression', 'Progression items'),
      ('pokemon_uniquement', 'Pokémon uniquement', 'Pokémon only'),
      ('complet', 'Tous les objets', 'All items')], 'objets_de_progression_uniquement'),
    ('nuzlocke_team_turnover', 'Team Turn-Over', 'Team Turn-Over',
     [('true', 'Oui', 'Yes'), ('false', 'Non', 'No')], 'true'),
    ('nuzlocke_level_cap', 'Level Cap', 'Level cap',
     [('true', 'Oui', 'Yes'), ('false', 'Non', 'No')], 'true'),
    ('nuzlocke_shiny_clause', 'Shiny Clause', 'Shiny clause',
     [('true', 'Oui', 'Yes'), ('false', 'Non', 'No')], 'true'),
    ('nuzlocke_allow_duplicates', 'Doublons autorisés', 'Duplicates allowed',
     [('true', 'Oui', 'Yes'), ('false', 'Non', 'No')], 'true'),
    ('nuzlocke_set_mode', 'Mode Set', 'Set mode',
     [('true', 'Oui', 'Yes'), ('false', 'Non', 'No')], 'true'),
    ('nuzlocke_no_battle_items', 'Pas d’objets en combat', 'No items in battle',
     [('true', 'Oui', 'Yes'), ('false', 'Non', 'No')], 'false'),
    ('wild_pokemon', 'Pokémon sauvages', 'Wild Pokémon',
     [('match_base_stats', 'Aléatoires (stats proches)', 'Random (similar stats)'),
      ('vanilla', 'Originaux', 'Original'),
      ('completely_random_except_legendaries', 'Aléatoires (sans légendaires)', 'Random (no legendaries)'),
      ('completely_random', 'Complètement aléatoires', 'Completely random')], 'match_base_stats'),
    ('starters', 'Starters', 'Starters',
     [('vanilla', 'Originaux', 'Original'), ('match_base_stats', 'Aléatoires (stats proches)', 'Random (similar stats)'),
      ('completely_random_except_legendaries', 'Aléatoires (sans légendaires)', 'Random (no legendaries)')], 'vanilla'),
    ('trainers', 'Pokémon des dresseurs', "Trainers' Pokémon",
     [('vanilla', 'Originaux', 'Original'), ('match_base_stats', 'Aléatoires (stats proches)', 'Random (similar stats)'),
      ('completely_random_except_legendaries', 'Aléatoires (sans légendaires)', 'Random (no legendaries)'),
      ('completely_random', 'Complètement aléatoires', 'Completely random')], 'match_base_stats'),
]

# Recommended settings: (key, name fr, name en, description fr, description en, values for every OPTIONS key).
# The first one is the default. Tested by tools/run_tests.py (every preset must generate).
_BASE = {'game_mode': 'nuzlocke_connected', 'nuzlocke_check_mode': 'zone_challenge',
         'nuzlocke_item_randomization': 'objets_de_progression_uniquement', 'nuzlocke_team_turnover': 'true',
         'nuzlocke_level_cap': 'true', 'nuzlocke_shiny_clause': 'true', 'nuzlocke_allow_duplicates': 'true',
         'nuzlocke_set_mode': 'true', 'nuzlocke_no_battle_items': 'false', 'wild_pokemon': 'match_base_stats',
         'starters': 'match_base_stats', 'trainers': 'match_base_stats'}
PRESETS = [
    ('recommended', "Recommandé (Nuz' classique)", "Recommended (classic Nuz')",
     'Connecté, Challenge, Team Turn-Over, objets de progression, Level Cap, Set, objets en combat autorisés, '
     'starters, dresseurs et cadeaux aléatoires (stats proches).',
     'Connected, Challenge, Team Turn-Over, progression items, level cap, Set mode, items allowed in battle, '
     "random starters, trainers' and gift Pokémon (similar stats).", dict(_BASE)),
    ('challenge', 'Défi', 'Challenge',
     'Comme Recommandé, sans doublons ni objets en combat, starters aléatoires (sans légendaires), '
     'sauvages et dresseurs complètement aléatoires.',
     "Like Recommended, no duplicates or items in battle, random starters (no legendaries), "
     "completely random wild and trainers' Pokémon.",
     dict(_BASE, nuzlocke_allow_duplicates='false', nuzlocke_no_battle_items='true', wild_pokemon='completely_random',
          starters='completely_random_except_legendaries', trainers='completely_random')),
    ('relaxed', 'Détente', 'Relaxed',
     'Exploration (traverser la zone suffit), sans Turn-Over ni Level Cap, objets en combat autorisés, '
     'starters, dresseurs et cadeaux aléatoires (stats proches).',
     "Exploration (crossing a zone is enough), no Turn-Over or level cap, items allowed in battle, "
     "random starters, trainers' and gift Pokémon (similar stats).",
     dict(_BASE, nuzlocke_check_mode='enter_zone', nuzlocke_team_turnover='false', nuzlocke_level_cap='false',
          nuzlocke_set_mode='false', nuzlocke_no_battle_items='false')),
    ('pokemon_only', 'Pokémon uniquement', 'Pokémon only',
     'Comme Recommandé, mais seuls des Pokémon sont mélangés : les objets restent à leur place.',
     'Like Recommended, but only Pokémon are shuffled: items stay where they are.',
     dict(_BASE, nuzlocke_item_randomization='pokemon_uniquement')),
]


def preset_values(key: str) -> dict:
    return dict(next(p for p in PRESETS if p[0] == key)[5])


def matching_preset(values: dict):
    return next((p for p in PRESETS if all(values.get(k) == v for k, v in p[5].items())), None)


def explain_generation_error(text: str, fr: bool):
    """C264: a readable message for known generation failures, else None."""
    import re
    # Accents may arrive mangled (generator output decoded with the Windows code page): match around them.
    m = re.search(r'Nuz: ([^\n:]+?): (\d+) r\S{1,3}compenses Pok\S{1,3}mon non locales, mais seulement (\d+) emplacements', text or '')
    if m:
        return T['gen_no_room'][0 if fr else 1].format(name=m.group(1), need=m.group(2), have=m.group(3))
    return None


def advanced_options():
    """[(group, [(yaml key, option class), ...]), ...]: the world's option groups (options.OPTION_GROUPS) minus the
    options of the main form, hidden ones, lists/sets/dicts (YAML only) and the Archipelago group."""
    from Options import Choice, Range, Toggle
    from .options import OPTION_GROUPS, PokemonFRLGOptions
    key_of = {cls: key for key, cls in PokemonFRLGOptions.__annotations__.items()}
    main = {o[0] for o in OPTIONS}
    out = []
    for group in OPTION_GROUPS:
        if group.name == 'Paramètres Archipelago': continue
        rows = [(key_of[cls], cls) for cls in group.options
                if cls in key_of and key_of[cls] not in main and getattr(cls, 'visibility', 1)
                and issubclass(cls, (Toggle, Choice, Range))]
        if rows: out.append((group.name, rows))
    return out


def option_yaml_value(cls, value) -> str:
    """How make_yaml writes an option value: true/false, the choice's name, or the number."""
    from Options import Choice, Toggle
    if isinstance(value, str): return value
    if issubclass(cls, Toggle): return 'true' if value else 'false'
    if issubclass(cls, Choice): return cls.name_lookup[value]
    return str(value)


def clean_name(name: str) -> str:
    """Archipelago slot name as make_yaml writes it ('' when nothing usable is left)."""
    return ''.join(c for c in name if c.isalnum() or c in ' _-').strip()[:16]


def describe(values: dict, fr: bool) -> str:
    """Short label for a settings choice: the preset name, or 'Custom: <what differs from Recommended>'."""
    p = matching_preset(values)
    diffs = []
    for key, lfr, len_, choices, _ in OPTIONS:
        if values.get(key) != PRESETS[0][5].get(key):
            c = next((c for c in choices if c[0] == values.get(key)), None)
            diffs.append(f"{lfr if fr else len_}: {(c[1] if fr else c[2]) if c else values.get(key)}")
    extra = sum(1 for k in values if k not in {o[0] for o in OPTIONS})
    label = (p[1] if fr else p[2]) if p else ('Personnalisés' if fr else 'Custom') + (' — ' + ', '.join(diffs) if diffs else '')
    return label + (' + ' + T['advanced_short'][0 if fr else 1].format(n=extra) if extra else '')


def write_players(players: Path, rows) -> None:
    """rows: (name, values, None) for a preset/custom player, or (name, None, yaml_path) for a received YAML."""
    players.mkdir(parents=True, exist_ok=True)
    for i, (name, values, path) in enumerate(rows):
        if path: shutil.copy2(path, players / f'{i:02d}_{Path(path).name}')
        else: (players / f'{i:02d}_{clean_name(name)}.yaml').write_text(make_yaml(name, values), encoding='utf-8')


def yaml_player_name(path: Path) -> str:
    import re
    m = re.search(r'^name:\s*["\']?([^"\'\n#]*?)["\']?\s*(#.*)?$', path.read_text(encoding='utf-8-sig', errors='replace'), re.M)
    return m.group(1).strip() if m else path.stem


# ----------------------------------------------------------------------------------- helpers
def ap_dir() -> Path:
    import Utils
    return Path(Utils.local_path('.'))


def user_dir(*parts) -> Path:
    import Utils
    p = Path(Utils.user_path(*parts)); return p


def ap_exe(name: str) -> str:
    exe = ap_dir() / (name + ('.exe' if os.name == 'nt' else ''))
    if exe.exists():
        return str(exe)
    raise FileNotFoundError(f'{exe} not found')


def config_path() -> Path:
    return user_dir('nuz_play.json')


def load_config() -> dict:
    try:
        return json.loads(config_path().read_text(encoding='utf-8'))
    except (OSError, ValueError):
        lang = 'fr' if (locale.getlocale()[0] or '').lower().startswith('fr') else 'en'
        return {'lang': lang, 'name': 'Joueur' if lang == 'fr' else 'Player'}


def save_config(cfg: dict) -> None:
    config_path().write_text(json.dumps(cfg, indent=1), encoding='utf-8')


def make_yaml(name: str, values: dict) -> str:
    safe = clean_name(name) or 'Player'
    lines = [f'name: {safe}', f'game: "{GAME}"', f'"{GAME}":']
    lines += [f'  {k}: {v}' for k, v in values.items()]
    return '\n'.join(lines) + '\n'


def free_port() -> int:
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0)); return s.getsockname()[1]


def extract_kit() -> Path:
    """Copy the embedded launcher kit to the user dir (once per kit version)."""
    manifest = pkgutil.get_data(__package__, 'kit/MANIFEST').decode('utf-8').split()
    digest = hashlib.sha256(''.join(manifest).encode() + b''.join(pkgutil.get_data(__package__, 'kit/' + n) for n in manifest)).hexdigest()[:16]
    dest = user_dir('nuz_kit', digest)
    if not (dest / 'launch_nuz.py').exists():
        tmp = dest.with_name(dest.name + '.tmp'); shutil.rmtree(tmp, ignore_errors=True)
        for n in manifest:
            t = tmp / n; t.parent.mkdir(parents=True, exist_ok=True)
            t.write_bytes(pkgutil.get_data(__package__, 'kit/' + n))
        shutil.rmtree(dest, ignore_errors=True); tmp.rename(dest)
    test_wrapper = os.environ.get('NUZ_PLAY_TEST_WRAPPER')
    if test_wrapper:  # automated tests only: chain a scenario wrapper in front of the real connector
        test_dir = user_dir('nuz_kit', digest + '-test'); shutil.rmtree(test_dir, ignore_errors=True)
        shutil.copytree(dest, test_dir)
        conn = test_dir / 'connector'
        (conn / 'connector_nuz.lua').rename(conn / 'connector_nuz_real.lua')
        shutil.copy2(test_wrapper, conn / 'connector_nuz.lua')
        return test_dir
    return dest


def tracker_pack(lang: str):
    """The PopTracker pack embedded in this apworld (build_pack.py), copied to the user dir when it changed."""
    name = f'pokemon-nuz-{"fr" if lang == "fr" else "en"}.zip'
    try:
        data = pkgutil.get_data(__package__, 'tracker/' + name)
    except OSError:
        return None
    dest = user_dir('nuz_tracker', name)
    if not dest.exists() or dest.stat().st_size != len(data) or dest.read_bytes() != data:
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_suffix('.tmp'); tmp.write_bytes(data); os.replace(tmp, dest)
    return dest


# Official PopTracker 0.36.0 portable build for Windows; the download must match this SHA-256.
POPTRACKER_URL = 'https://github.com/black-sliver/PopTracker/releases/download/v0.36.0/poptracker_0-36-0_win64.zip'
POPTRACKER_SHA256 = '18113909ac6008386b477b7bead6d9b8cf6809aa679667e6c0fd23efb63db127'


def installed_poptracker() -> Path:
    return user_dir('nuz_poptracker', 'poptracker', 'poptracker.exe')


def install_poptracker(log=print, url=POPTRACKER_URL, sha256=POPTRACKER_SHA256, dest=None) -> Path:
    """Download the official portable PopTracker, check its SHA-256, unpack it to <Archipelago>/nuz_poptracker."""
    import io, urllib.request
    dest = Path(dest) if dest else user_dir('nuz_poptracker')
    log(f'downloading {url}')
    with urllib.request.urlopen(url, timeout=60) as r:
        data = r.read(50 * 1024 * 1024)
    got = hashlib.sha256(data).hexdigest()
    if got != sha256:
        raise ValueError(f'PopTracker download refused: SHA-256 {got} is not the expected {sha256}')
    tmp = dest.with_name(dest.name + '.tmp'); shutil.rmtree(tmp, ignore_errors=True); tmp.mkdir(parents=True)
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for n in z.namelist():   # no absolute paths or '..' (zip slip)
            if n.startswith(('/', '\\')) or '..' in Path(n).parts or ':' in n: raise ValueError(f'bad path in zip: {n}')
        z.extractall(tmp)
    if not (tmp / 'poptracker' / 'poptracker.exe').is_file(): raise ValueError('poptracker.exe missing from the zip')
    shutil.rmtree(dest, ignore_errors=True); tmp.rename(dest)
    log(f'PopTracker installed in {dest}')
    return dest / 'poptracker' / 'poptracker.exe'


# C271: official BizHawk 2.11.1 for Windows (the only version the save protection accepts); must match this SHA-256.
BIZHAWK_VERSION = '2.11.1'
BIZHAWK_URL = 'https://github.com/TASEmulators/BizHawk/releases/download/2.11.1/BizHawk-2.11.1-win-x64.zip'
BIZHAWK_SHA256 = 'dd7cbd5e205b09c5bce6afabc4f8aa525acc0bbeb9753b198a8db3fe6a5e5717'
AP_TESTED = (0, 6, 8)


def bizhawk_version(biz) -> str:
    """EmuHawk.exe's file version ('2.11.1'), read from its version resource (any OS); '' if unknown."""
    import struct
    try:
        data = (Path(biz) / 'EmuHawk.exe').read_bytes()
    except OSError:
        return ''
    i = data.find(b'\xbd\x04\xef\xfe')   # VS_FIXEDFILEINFO signature
    if i < 0 or i + 16 > len(data):
        return ''
    ms, ls = struct.unpack_from('<II', data, i + 8)
    parts = [ms >> 16, ms & 0xffff, ls >> 16, ls & 0xffff]
    while len(parts) > 3 and parts[-1] == 0:
        parts.pop()
    return '.'.join(map(str, parts))


def installed_bizhawk() -> Path:
    return user_dir('nuz_bizhawk', 'BizHawk-' + BIZHAWK_VERSION)


def install_bizhawk(log=print, url=BIZHAWK_URL, sha256=BIZHAWK_SHA256, dest=None, old=None) -> Path:
    """Download the official BizHawk 2.11.1, check its SHA-256, unpack it to <Archipelago>/nuz_bizhawk. old: the
    player's other BizHawk folder, whose config.ini (keys, gamepad) is copied when it is from 2.10 or newer."""
    import tempfile, urllib.request
    dest = Path(dest) if dest else installed_bizhawk()
    log(f'downloading {url}')
    h = hashlib.sha256()
    with tempfile.TemporaryFile() as tmpf:
        with urllib.request.urlopen(url, timeout=60) as r:
            total = 0
            while True:
                chunk = r.read(1 << 20)
                if not chunk: break
                total += len(chunk)
                if total > 300 * 1024 * 1024: raise ValueError('BizHawk download too big')
                h.update(chunk); tmpf.write(chunk)
        if h.hexdigest() != sha256:
            raise ValueError(f'BizHawk download refused: SHA-256 {h.hexdigest()} is not the expected {sha256}')
        tmpf.seek(0)
        tmp = dest.with_name(dest.name + '.tmp'); shutil.rmtree(tmp, ignore_errors=True); tmp.mkdir(parents=True)
        with zipfile.ZipFile(tmpf) as z:
            for n in z.namelist():   # no absolute paths or '..' (zip slip)
                if n.startswith(('/', '\\')) or '..' in Path(n).parts or ':' in n: raise ValueError(f'bad path in zip: {n}')
            z.extractall(tmp)
    if bizhawk_version(tmp) != BIZHAWK_VERSION: raise ValueError('EmuHawk.exe 2.11.1 missing from the zip')
    if old and (Path(old) / 'config.ini').is_file():
        v = bizhawk_version(old).split('.')
        if len(v) >= 2 and v[0].isdigit() and v[1].isdigit() and (int(v[0]), int(v[1])) >= (2, 10):
            shutil.copy2(Path(old) / 'config.ini', tmp / 'config.ini')
            log(f'keys and gamepad settings copied from {old}')
    shutil.rmtree(dest, ignore_errors=True); tmp.rename(dest)
    log(f'BizHawk {BIZHAWK_VERSION} installed in {dest}')
    return dest


def ap_version():
    try:
        import Utils
        return tuple(int(x) for x in Utils.__version__.split('.')[:3])
    except Exception:
        return None


def nuz_poptracker(official: Path):
    """C267: our PopTracker build (native/poptracker_views: PopTracker 0.36.0 + the NUZ_VIEWS patch, GPL-3.0; the
    patch and build steps ride in this apworld next to it), put next to the player's PopTracker, whose assets
    folder and settings it uses. None if this apworld has no build or the copy fails."""
    try:
        data = pkgutil.get_data(__package__, 'poptracker_nuz/poptracker_nuz.exe')
        dest = Path(official).parent / 'poptracker_nuz.exe'
        if not (Path(official).parent / 'assets').is_dir(): return None
        if not dest.is_file() or dest.stat().st_size != len(data) or dest.read_bytes() != data:
            tmp = dest.with_name(dest.name + '.tmp'); tmp.write_bytes(data); os.replace(tmp, dest)
        return dest
    except (OSError, TypeError):
        return None


def tracker_for_layout(pop, one_window: bool, layout: str, log=print):
    """(PopTracker exe, views, dock layout): Atlas needs our build; without it the dock falls back to classic."""
    if not (pop and one_window and layout == 'atlas' and os.name == 'nt'):
        return pop, None, 'classic'
    from .one_window import atlas_views
    ours = nuz_poptracker(pop)
    if not ours:
        log('Atlas layout: our PopTracker build is not available, classic layout instead')
        return pop, None, 'classic'
    return ours, list(atlas_views()), 'atlas'


def find_poptracker(cfg: dict):
    """poptracker.exe: the saved choice ('' = the player said no), else a quick look in usual places."""
    if 'poptracker' in cfg:
        p = cfg['poptracker']
        return Path(p) if p and Path(p).is_file() else None
    if installed_poptracker().is_file(): return installed_poptracker()
    exe = 'poptracker.exe' if os.name == 'nt' else 'poptracker'
    roots = [ap_dir().parent, Path.home() / 'Downloads', Path.home() / 'Desktop']
    if cfg.get('bizhawk'): roots.insert(0, Path(cfg['bizhawk']).parent)
    for root in roots:
        for pattern in (exe, '*/' + exe, '*/*/' + exe):
            try:
                hit = next((h for h in root.glob(pattern) if h.is_file()), None)
            except OSError:
                hit = None
            if hit: return hit
    return None


def patch_slot(patch: Path) -> str:
    """The slot (player) name written in a patch file."""
    try:
        with zipfile.ZipFile(patch) as z:
            return json.loads(z.read('archipelago.json')).get('player_name', '')
    except (OSError, KeyError, ValueError, zipfile.BadZipFile):
        return ''


def generate(players: Path, out: Path, log) -> tuple:
    out.mkdir(parents=True, exist_ok=True)
    r = subprocess.run([ap_exe('ArchipelagoGenerate'), '--player_files_path', str(players), '--outputpath', str(out)],
                       cwd=ap_dir(), capture_output=True, text=True, creationflags=NO_WINDOW)
    zips = sorted(out.glob('AP_*.zip'))
    if r.returncode or not zips:
        raise RuntimeError((r.stdout + r.stderr)[-3000:])
    with zipfile.ZipFile(zips[-1]) as z:
        z.extractall(out)
    log(f'seed: {zips[-1].name}')
    return zips[-1], sorted(out.glob('*' + PATCH_SUFFIX)), next(out.glob('*.archipelago'))


class Unreachable(RuntimeError):
    """The server did not answer, or another game is now on that address (archipelago.gg room ports change)."""


def fetch_patch(address: str, slot: str, password: str = '', log=print, expect_seed=None) -> Path:
    """Download this slot's patch from the AP server (world.py puts it in slot_data as 'nuz_patch') and
    rebuild the .apnuzleafgreen with the static base patches shipped in this apworld. Cached per seed+slot,
    so the same ROM (and the same Nuz save profile) is used on every reconnect."""
    import base64, io, uuid
    from websockets.sync.client import connect
    addr = address.strip()
    urls = [addr] if '://' in addr else [f'wss://{addr}', f'ws://{addr}']
    errors = []
    for url in urls:
        try:
            with connect(url, max_size=None, open_timeout=10, close_timeout=2) as ws:
                seed = next(p for p in json.loads(ws.recv(timeout=20)) if p.get('cmd') == 'RoomInfo')['seed_name']
                if expect_seed and seed != expect_seed:
                    raise Unreachable(f'another game is on {addr} now (seed {seed}, expected {expect_seed})')
                dest = user_dir('nuz_play', 'seeds', f'{seed}_{slot}{PATCH_SUFFIX}')
                if dest.exists():
                    log(f'patch already downloaded: {dest.name}'); return dest
                ws.send(json.dumps([{'cmd': 'Connect', 'game': GAME, 'name': slot, 'password': password or None,
                                     'uuid': uuid.uuid4().hex, 'items_handling': 0, 'tags': ['Tracker', 'NuzPatchDownload'],
                                     'version': {'major': 0, 'minor': 6, 'build': 8, 'class': 'Version'}, 'slot_data': True}]))
                deadline = time.time() + 60
                while time.time() < deadline:
                    for pkt in json.loads(ws.recv(timeout=60)):
                        if pkt.get('cmd') == 'ConnectionRefused':
                            raise RuntimeError('server refused: ' + ', '.join(pkt.get('errors', [])))
                        if pkt.get('cmd') == 'Connected':
                            blob = (pkt.get('slot_data') or {}).get('nuz_patch')
                            if not blob:
                                raise RuntimeError('this game was generated without patch download (older Nuz version)')
                            out = io.BytesIO()
                            with zipfile.ZipFile(io.BytesIO(base64.b64decode(blob))) as src, zipfile.ZipFile(out, 'w', zipfile.ZIP_STORED) as dst:
                                for info in src.infolist():
                                    dst.writestr(info.filename, src.read(info.filename))
                                for name, data_file in (('base_patch_rev0.bsdiff4', 'base_patch_leafgreen.bsdiff4'),
                                                        ('base_patch_rev1.bsdiff4', 'base_patch_leafgreen_rev1.bsdiff4')):
                                    dst.writestr(name, pkgutil.get_data(__package__, 'data/' + data_file))
                            dest.parent.mkdir(parents=True, exist_ok=True)
                            tmp = dest.with_suffix('.tmp'); tmp.write_bytes(out.getvalue()); tmp.replace(dest)
                            log(f'patch downloaded: {dest.name}')
                            return dest
                raise RuntimeError('no answer from the server')
        except RuntimeError:
            raise
        except Exception as e:  # wrong scheme (wss on a plain server), unreachable, timeout
            errors.append(f'{url}: {type(e).__name__}: {e}')
    raise Unreachable('could not reach the server\n' + '\n'.join(errors))


def patch_seed(patch: Path, slot: str):
    """Seed name of a patch downloaded by fetch_patch (<seed>_<slot>.apnuzleafgreen), else None."""
    tail = f'_{slot}{PATCH_SUFFIX}'
    return patch.name[:-len(tail)] if patch.name.endswith(tail) else None


# ----------------------------------------------------------------------------------- archipelago.gg rooms (C261)
# A room link (https://archipelago.gg/room/<id>) is better than its address: a room sleeps after a while
# without players and may get another port when it wakes. Opening the room page wakes it (WebHost
# host_room() sets last_activity, the autolauncher then starts the server), and /api/room_status/<id> gives
# its port (last_port).
import re as _re
ROOM_LINK = _re.compile(r'^\s*(https?://)?([A-Za-z0-9.-]+(?::\d+)?)/room/([A-Za-z0-9_-]{22})/?\s*$')


def room_link(text: str):
    """(base url, room id) for a room link, else None."""
    m = ROOM_LINK.match(text or '')
    return ((m.group(1) or 'https://') + m.group(2), m.group(3)) if m else None


def _http_get(url: str, timeout=15) -> bytes:
    import urllib.request
    req = urllib.request.Request(url, headers={'User-Agent': 'PokemonNuz-launcher'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(2_000_000)


WEBHOST = os.environ.get('NUZ_WEBHOST', 'https://archipelago.gg')   # tests point this at a fake site


def upload_game(zip_path: Path, log=print, base=None, timeout=180) -> str:
    """C263: upload a generated game to archipelago.gg and open a room, as the /uploads page and its
    "Create New Room" button do (anonymous). Returns the room link."""
    import urllib.request, http.cookiejar, uuid, re
    base = (base or WEBHOST).rstrip('/')
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    hdr = {'User-Agent': 'PokemonNuz-launcher'}
    b = uuid.uuid4().hex
    body = (f'--{b}\r\nContent-Disposition: form-data; name="file"; filename="{zip_path.name}"\r\n'
            f'Content-Type: application/zip\r\n\r\n').encode() + zip_path.read_bytes() + f'\r\n--{b}--\r\n'.encode()
    log(f'uploading {zip_path.name} ({len(body) // 1024} KB) to {base}')
    req = urllib.request.Request(base + '/uploads', data=body, headers=dict(hdr, **{'Content-Type': f'multipart/form-data; boundary={b}'}))
    with op.open(req, timeout=timeout) as r:
        url, page = r.geturl(), r.read(200_000)
    m = re.search(r'/seed/([A-Za-z0-9_-]{22})', url)
    if not m:   # the upload page again, with the site's message (flash) in it
        text = re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', page.decode('utf-8', 'replace')))
        msg = next((t for t in re.findall(r'[^.]*(?:error|invalid|not|fail)[^.]*\.', text, re.I)), text[:300])
        raise RuntimeError(f'upload refused: {msg.strip()[:300]}')
    with op.open(urllib.request.Request(f'{base}/new_room/{m.group(1)}', headers=hdr), timeout=60) as r:
        url = r.geturl()
    if not room_link(url):
        raise RuntimeError(f'no room was created (ended on {url})')
    log(f'room created: {url}')
    return url


def room_address(link, log=print, wake=True, get=_http_get) -> str:
    """Wake the room (open its page) and return host:port from its status, or raise Unreachable."""
    base, rid = link
    try:
        if wake: get(f'{base}/room/{rid}'); log('room page opened (wakes the room up)')
        status = json.loads(get(f'{base}/api/room_status/{rid}'))
    except Exception as e:
        raise Unreachable(f'room {rid}: {type(e).__name__}: {e}')
    port = status.get('last_port')
    if not isinstance(port, int) or port <= 0:
        raise Unreachable(f'room {rid} has no port yet')
    return f'{base.split("://", 1)[1].rsplit(":", 1)[0]}:{port}'


def connect_game(address: str, slot: str, password: str = '', log=print, expect_seed=None, timeout=150,
                 fetch=None, get=_http_get) -> tuple:
    """(server address, patch). With a room link: wake the room and retry until its server answers."""
    fetch = fetch or fetch_patch
    link = room_link(address)
    if not link:
        addr = address.strip()
        return addr, fetch(addr, slot, password, log, expect_seed=expect_seed)
    deadline, woke = time.time() + timeout, 0.0
    while True:
        wake = time.time() - woke > 30
        if wake: woke = time.time()
        try:
            addr = room_address(link, log, wake=wake, get=get)
            return addr, fetch(addr, slot, password, log, expect_seed=expect_seed)
        except Unreachable as e:
            if time.time() > deadline: raise
            log(f'waiting for the room to wake up… ({str(e).splitlines()[0][:80]})')
            time.sleep(3)


# ----------------------------------------------------------------------------------- recent games (C261)
# <Archipelago>/nuz_play/games.json, newest first. kind: solo (local hidden server), host (server on this PC),
# join (address or room link). Solo/host keep their multidata: the server reloads its .apsave next to it.
MAX_GAMES = 30


def games_file() -> Path:
    return user_dir('nuz_play', 'games.json')


def load_games(path=None) -> list:
    try:
        games = json.loads((path or games_file()).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return []
    ok = lambda g: (g['kind'] == 'host' or Path(g.get('patch') or '').is_file()) and \
                   (g['kind'] == 'join' or Path(g.get('multidata') or '').is_file())
    return [g for g in games if isinstance(g, dict) and g.get('kind') in ('solo', 'host', 'join') and ok(g)]


def record_game(entry: dict, path=None) -> dict:
    """Add or refresh a game (same kind + patch + room/address = same game) and return it."""
    path = path or games_file()
    entry = {k: (str(v) if isinstance(v, Path) else v) for k, v in entry.items() if v is not None and v != '' and v is not False}
    same = lambda g: (g.get('kind'), g.get('patch'), g.get('room') or g.get('address')) == \
                     (entry.get('kind'), entry.get('patch'), entry.get('room') or entry.get('address'))
    games = load_games(path)
    old = next((g for g in games if same(g)), None)
    games = [g for g in games if g is not old]
    entry['id'] = (old or {}).get('id') or entry.get('id') or hashlib.sha1(repr(sorted(entry.items())).encode()).hexdigest()[:8]
    entry['when'] = time.strftime('%Y-%m-%d %H:%M')
    games.insert(0, entry)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix('.tmp'); tmp.write_text(json.dumps(games[:MAX_GAMES], indent=1), encoding='utf-8'); tmp.replace(path)
    return entry


def port_free(port) -> bool:
    try:
        with socket.socket() as s:
            s.bind(('0.0.0.0', int(port))); return True
    except (OSError, ValueError, TypeError):
        return False


def patch_rom(patch: Path) -> Path:
    import Patch
    _, rom = Patch.create_rom_file(str(patch))
    return Path(rom)


def bizhawk_ready(biz: Path, ask) -> bool:
    if not (biz / 'EmuHawk.exe').exists():
        return False
    if not (biz / 'config.ini').exists():
        ask('first_bizhawk')
        subprocess.run([str(biz / 'EmuHawk.exe')], cwd=biz)
    return (biz / 'config.ini').exists()


class Session:
    """One play session: Nuz launcher (BizHawk + save bridge) + AP client (+ local server)."""

    def __init__(self, log):
        self.log, self.server, self.client, self.thread, self.result = log, None, None, None, None
        self.tracker = None
        self.out = None   # the Nuz launcher's output while it runs (BizHawk's pid: 'NUZ EMU PID')

    def pids(self) -> dict:
        """Process ids of this session's programs, for the all-in-one window (C265)."""
        import re
        m = re.search(r'^NUZ EMU PID (\d+)', self.out.getvalue() if self.out else '', re.M)
        alive = lambda p: p.pid if p and p.poll() is None else None
        return {'game': int(m.group(1)) if m else None, 'tracker': alive(self.tracker), 'client': alive(self.client)}

    def start_server(self, multidata: Path, port: int, visible=False):
        cmd = [ap_exe('ArchipelagoServer'), '--port', str(port), str(multidata)]
        # Hidden server: stdin is a pipe so stop() can send /exit, which saves the game state (.apsave).
        # Killing it lost everything since its last periodic save (C261: found by the resume test).
        self.server = subprocess.Popen(cmd, cwd=ap_dir(), creationflags=0 if visible else NO_WINDOW,
                                       stdin=None if visible else subprocess.PIPE,
                                       stdout=None if visible else subprocess.DEVNULL, stderr=None if visible else subprocess.DEVNULL)

    def play(self, rom: Path, biz: Path, address: str, password: str = '', client=True):
        kit = extract_kit()
        profiles = user_dir('nuz_profiles'); profiles.mkdir(exist_ok=True)
        args = [str(kit / 'launch_nuz.py'), str(rom), '--bizhawk', str(biz), '--config-source', str(biz / 'config.ini'),
                '--profiles', str(profiles)]

        # C257: play log, one folder per session in <Archipelago>/nuz_logs (events + bug snapshots: kit nuz_log.lua)
        os.environ['NUZ_LOG_ROOT'] = str(user_dir('nuz_logs'))
        started = time.time()

        import io
        buf = self.out = io.StringIO()

        def run():
            import contextlib
            old_argv, old_path = sys.argv, list(sys.path)
            sys.argv = args; sys.path.insert(0, str(kit))
            sys.modules.pop('save_worker', None)
            code = 0
            try:
                with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
                    runpy.run_path(str(kit / 'launch_nuz.py'), run_name='__main__')
            except SystemExit as e:
                code = e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
                if not isinstance(e.code, int) and e.code: buf.write(str(e.code))
            except Exception as e:  # launcher refusal (ValueError/OSError) or bug
                code = 2; buf.write(f'{type(e).__name__}: {e}')
            finally:
                sys.argv, sys.path[:] = old_argv, old_path
            self.result = (code, buf.getvalue())
            save_session_logs(self.result[1], started)

        self.thread = threading.Thread(target=run, daemon=True); self.thread.start()
        if client:
            cmd = [ap_exe('ArchipelagoBizHawkClient'), '--connect', address]
            if password: cmd += ['--password', password]
            self.client = subprocess.Popen(cmd, cwd=ap_dir())

    def start_tracker(self, exe: Path, lang: str, address: str, slot: str, password: str = '', views=None):
        """PopTracker with the Nuz pack in the player's language, auto-connected to the same game and slot.
        views (C267): pack layout keys our PopTracker build opens as extra windows (NUZ_VIEWS)."""
        pack = tracker_pack(lang)
        if not pack or not slot: self.log(f'PopTracker not started (pack {pack}, slot {slot!r})'); return
        cmd = [str(exe), '--pack-variant', 'standard', '--ap-host', address, '--ap-slot', slot]
        if password: cmd += ['--ap-password', password]
        env = dict(os.environ, NUZ_VIEWS=','.join(views)) if views else None
        try:
            self.tracker = subprocess.Popen(cmd + [str(pack)], cwd=exe.parent, env=env)
        except OSError as e:
            self.log(f'PopTracker failed to start: {e}')

    def running(self):
        return self.thread is not None and self.thread.is_alive()

    def stop(self, keep_client=False):
        if self.tracker and not keep_client and self.tracker.poll() is None: self.tracker.terminate()
        if self.client and not keep_client and self.client.poll() is None: self.client.terminate()
        if self.server and self.server.poll() is None:
            try:
                self.server.stdin.write(b'/exit\n'); self.server.stdin.flush(); self.server.wait(20)
            except Exception:   # visible server (no pipe), or it did not stop
                pass
            if self.server.poll() is None: self.server.terminate()


def save_session_logs(launcher_out: str, started: float):
    """Put the launcher output and this session's Archipelago logs (client, server) next to events.txt."""
    try:
        import re
        m = re.search(r'^NUZ LOG (.+)$', launcher_out, re.M)
        if not m: return
        dest = Path(m.group(1).strip())
        (dest / 'launcher.txt').write_text(launcher_out, encoding='utf-8')
        logs = user_dir('logs')
        for f in (logs.glob('*.txt') if logs.is_dir() else []):
            if f.stat().st_mtime >= started - 5: shutil.copy2(f, dest / ('ap_' + f.name))
    except OSError:
        pass


def resolve_bizhawk(cfg: dict, explicit=None):
    if explicit: return Path(explicit)
    if cfg.get('bizhawk'): return Path(cfg['bizhawk'])
    # Read host.yaml as text: touching settings.bizhawkclient_options.emuhawk_path opens a file picker
    # when it is unset.
    try:
        import re
        text = user_dir('host.yaml').read_text(encoding='utf-8')
        m = re.search(r'^\s*emuhawk_path:\s*"?([^"\n]+)"?', text, re.M)
        if m and m.group(1).strip() not in ('None', '') and Path(m.group(1).strip()).exists():
            return Path(m.group(1).strip()).parent
    except OSError:
        pass
    return None


def join_entry(typed: str, address: str, patch: Path, slot: str, password: str) -> dict:
    return {'kind': 'join', 'slot': slot, 'patch': patch, 'address': address, 'password': bool(password),
            'room': typed.strip() if room_link(typed) else None, 'seed': patch_seed(Path(patch), slot)}


def resume_server(s, g: dict, log, visible=None) -> tuple:
    """Solo/host: restart the local server on the same game (it reloads its .apsave). (address, patch)."""
    if g['kind'] == 'join':
        return None, None
    port = g.get('port')
    if not port_free(port):
        if g['kind'] == 'host': raise RuntimeError(f'port {port} is already in use (is the server still open?)')
        port = free_port()
    s.start_server(Path(g['multidata']), port, visible=g['kind'] == 'host' if visible is None else visible)
    log(f'server restarted on port {port}')
    record_game(dict(g, port=port))
    return f'localhost:{port}', Path(g['patch']) if g.get('patch') else None


def resume_join(g: dict, target: str, password: str = '', log=print, **kw) -> tuple:
    """Joined game: (address, patch). A patch downloaded by slot name is checked against the server's seed
    (a room's old port may now host another game); a patch file the player was given is reused as is."""
    fetch = kw.pop('fetch', None) or (None if g.get('seed') else (lambda addr, slot, pw, lg, expect_seed=None: Path(g['patch'])))
    return connect_game(target, g['slot'], password, log, expect_seed=g.get('seed'), fetch=fetch, **kw)


# ----------------------------------------------------------------------------------- command line
def run_cli(argv) -> int:
    import argparse
    a = argparse.ArgumentParser(prog="Pokémon Nuz'")
    g = a.add_mutually_exclusive_group(required=True)
    g.add_argument('--solo'); g.add_argument('--host', nargs='?', const='', help='folder of received YAML files (optional with --player)')
    g.add_argument('--join', help='patch file, or omit with --slot')
    g.add_argument('--slot', help='join by slot name: the patch is downloaded from the server')
    g.add_argument('--resume', help="'last' or a game id from <Archipelago>/nuz_play/games.json")
    a.add_argument('--connect', default=''); a.add_argument('--password', default='')
    a.add_argument('--local-server', type=int, default=0); a.add_argument('--bizhawk')
    a.add_argument('--poptracker', help="poptracker.exe, 'install' (download it if needed) or 'none' (default: the GUI's saved choice)")
    a.add_argument('--no-client', action='store_true'); a.add_argument('--lang', default='en')
    a.add_argument('--upload', action='store_true', help='host: upload to archipelago.gg (NUZ_WEBHOST) and print ROOM <link>')
    a.add_argument('--one-window', action='store_true', help='gather BizHawk, PopTracker and the client in one window (Windows)')
    a.add_argument('--layout', choices=('atlas', 'classic'), default='atlas', help='with --one-window (C267)')
    a.add_argument('--work'); a.add_argument('--wait', action='store_true', help='keep a local server alive after BizHawk exits')
    a.add_argument('--player', action='append', default=[], metavar='NAME=PRESET',
                   help='host: add a player with recommended settings (' + ', '.join(p[0] for p in PRESETS) + ')')
    args = a.parse_args(argv)
    cfg = load_config()
    log = lambda m: print('[nuz-play]', m, flush=True)
    work = Path(args.work) if args.work else user_dir('nuz_play', time.strftime('%Y%m%d_%H%M%S'))
    work.mkdir(parents=True, exist_ok=True)
    if args.bizhawk == 'install':   # C271: official BizHawk 2.11.1 in <Archipelago>/nuz_bizhawk
        try: args.bizhawk = str(installed_bizhawk() if bizhawk_version(installed_bizhawk()) == BIZHAWK_VERSION else install_bizhawk(log))
        except Exception as e: log(f'BizHawk install failed: {e}'); return 2
    biz = resolve_bizhawk(cfg, args.bizhawk) if args.host is None else None
    s = Session(log)
    if args.resume:
        games = load_games()
        g = games[0] if games and args.resume == 'last' else next((x for x in games if x['id'] == args.resume), None)
        if not g: log(f'no game to resume: {args.resume}'); return 2
        log(f"resume {g['kind']} game {g['id']} ({g.get('slot', '')})")
        address, patch = resume_server(s, g, log, visible=False)
        if g['kind'] == 'host':
            if args.wait: s.server.wait()
            return 0
        if g['kind'] == 'join':
            address, patch = resume_join(g, args.connect or g.get('room') or g['address'], args.password, log)
            record_game(dict(g, address=address, patch=patch))
    elif args.solo or args.host is not None:
        players = work / 'players'
        rows = [(None, None, Path(args.solo))] if args.solo else [(None, None, y) for y in sorted(Path(args.host).glob('*.y*ml'))] if args.host else []
        for spec in args.player:
            n, _, key = spec.partition('=')
            if clean_name(n) != n.strip() or not n.strip(): log(f'bad player name: {n!r}'); return 2
            rows.append((n.strip(), preset_values(key or PRESETS[0][0]), None))
        if not rows: log('no players'); return 2
        write_players(players, rows)
        try:
            z, patches, multidata = generate(players, work / 'out', log)
        except RuntimeError as e:
            nice = explain_generation_error(str(e), args.lang == 'fr')
            if not nice: raise
            log('generation failed: ' + nice); return 2
        log(f'patches: {[p.name for p in patches]}')
        if args.host is not None:
            if args.upload:
                print('ROOM', upload_game(z, log), flush=True)
            if args.local_server:
                s.start_server(multidata, args.local_server); log(f'server on port {args.local_server}')
                record_game({'kind': 'host', 'multidata': multidata, 'port': args.local_server,
                             'players': [patch_slot(p) for p in patches]})
                if args.wait:
                    s.server.wait()
            print('ZIP', z); return 0
        port = args.local_server or free_port()
        s.start_server(multidata, port); log(f'local server on port {port}')
        address, patch = f'localhost:{port}', patches[0]
        record_game({'kind': 'solo', 'slot': patch_slot(patch), 'patch': patch, 'multidata': multidata, 'port': port})
    elif args.slot:
        address, patch = connect_game(args.connect, args.slot, args.password, log)
        record_game(join_entry(args.connect, address, patch, args.slot, args.password))
    else:
        address, patch = args.connect, Path(args.join)
        record_game(join_entry(args.connect, address, patch, patch_slot(patch), args.password))
    log(f'server address: {address}')
    rom = patch_rom(patch); log(f'rom: {rom}')
    if biz is None or not (biz / 'EmuHawk.exe').exists():
        log('BizHawk folder unknown (use --bizhawk)'); s.stop(); return 2
    if bizhawk_version(biz) != BIZHAWK_VERSION:   # C271: the save protection would refuse it
        log(f'BizHawk {bizhawk_version(biz) or "?"} in {biz}: Nuz needs {BIZHAWK_VERSION} (--bizhawk install)'); s.stop(); return 2
    s.play(rom, biz, address, args.password, client=not args.no_client)
    if args.poptracker == 'install':
        try: args.poptracker = str(installed_poptracker() if installed_poptracker().is_file() else install_poptracker(log))
        except Exception as e: log(f'PopTracker install failed: {e}'); args.poptracker = 'none'
    pop = None if args.poptracker == 'none' else Path(args.poptracker) if args.poptracker else find_poptracker(cfg)
    pop, views, layout = tracker_for_layout(pop, args.one_window, args.layout, log)
    if pop and not args.no_client: s.start_tracker(pop, args.lang, address, patch_slot(patch), args.password, views)
    dock = None
    if args.one_window and os.name == 'nt':
        import tkinter as tk
        from .one_window import Dock
        tk_root = tk.Tk(); tk_root.withdraw()
        log(f'one window: {layout} layout')
        dock = Dock(tk_root, s.pids, args.lang, cfg.get('one_window_layout'), log=log, layout=layout,
                    history={'logs': user_dir('logs'), 'me': patch_slot(patch)})
        while s.running(): tk_root.update(); time.sleep(0.03)
        dock.close(); tk_root.destroy()
    while s.running(): time.sleep(0.5)
    code, out = s.result
    log('launcher exit %s\n%s' % (code, out.strip()[-2000:]))
    s.stop()
    return 0 if code == 0 else 3


# ----------------------------------------------------------------------------------- GUI
def _capture_window(widget, path: str) -> None:
    """Test only (NUZ_PLAY_GUI_SELFTEST): save a Tk window to a 24-bit BMP with the Windows GDI."""
    import ctypes, struct
    from ctypes import wintypes
    widget.update()
    hwnd = ctypes.windll.user32.GetParent(widget.winfo_id()) or widget.winfo_id()
    rect = wintypes.RECT(); ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(rect))
    w, h = rect.right - rect.left, rect.bottom - rect.top
    user32, gdi32 = ctypes.windll.user32, ctypes.windll.gdi32
    src = user32.GetWindowDC(hwnd); mem = gdi32.CreateCompatibleDC(src)
    bmp = gdi32.CreateCompatibleBitmap(src, w, h); gdi32.SelectObject(mem, bmp)
    user32.PrintWindow(hwnd, mem, 2)
    header = struct.pack('<IiiHHIIiiII', 40, w, -h, 1, 24, 0, 0, 0, 0, 0, 0)
    stride = (w * 3 + 3) & ~3
    buf = ctypes.create_string_buffer(stride * h)
    gdi32.GetDIBits(mem, bmp, 0, h, buf, ctypes.c_char_p(header), 0)
    with open(path, 'wb') as f:
        f.write(b'BM' + struct.pack('<IHHI', 14 + 40 + len(buf.raw), 0, 0, 54) + header + buf.raw)
    gdi32.DeleteObject(bmp); gdi32.DeleteDC(mem); user32.ReleaseDC(hwnd, src)


def run_gui(patch_file=None) -> int:
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox, simpledialog

    cfg = load_config()
    root = tk.Tk()
    L = lambda key: T[key][0 if cfg.get('lang', 'en') == 'fr' else 1]
    state = {'session': None}
    status = tk.StringVar()

    def log(msg):
        status.set(msg); root.update()

    def info(key, **fmt):
        messagebox.showinfo(L('title'), L(key).format(**fmt), parent=root)

    def error(key, detail=''):
        messagebox.showerror(L('title'), L(key) + ('\n\n' + detail if detail else ''), parent=root)

    def wait_bg(fn):
        """Run fn in a thread while keeping the window responsive; re-raise its exception."""
        box = {}
        th = threading.Thread(target=lambda: box.update(r=_try(fn)), daemon=True); th.start()
        while th.is_alive(): root.update(); time.sleep(0.05)
        ok, val = box['r']
        if not ok: raise val
        return val

    def _try(fn):
        try: return True, fn()
        except Exception as e: return False, e

    def gen_error(e):
        nice = explain_generation_error(str(e), cfg.get('lang') == 'fr')
        if nice: messagebox.showerror(L('title'), nice, parent=root)
        else: error('gen_failed', str(e))
        log('')

    def choose(title, labels):
        """Small dialog with one button per choice; returns the index, or None if closed."""
        w = tk.Toplevel(root); w.title(L('title')); w.transient(root); w.grab_set()
        f = ttk.Frame(w, padding=14); f.pack(fill='both', expand=True)
        ttk.Label(f, text=title, font=('Segoe UI', 11, 'bold')).pack(anchor='w', pady=(0, 8))
        picked = {}
        for i, text in enumerate(labels):
            ttk.Button(f, text=text, command=lambda i=i: (picked.update(i=i), w.destroy())).pack(fill='x', pady=3)
        root.wait_window(w)
        return picked.get('i')

    def need_bizhawk():
        """A BizHawk 2.11.1 folder (C271): the saved one, ours, or the player installs or picks one."""
        biz = resolve_bizhawk(cfg)
        while True:
            if biz is not None and (biz / 'EmuHawk.exe').exists() and bizhawk_version(biz) == BIZHAWK_VERSION:
                break
            if bizhawk_version(installed_bizhawk()) == BIZHAWK_VERSION:   # installed for Nuz' earlier
                biz = installed_bizhawk(); break
            if biz is not None and (biz / 'EmuHawk.exe').exists():
                title = L('biz_wrong').format(v=bizhawk_version(biz) or '?')
            else:
                if biz is not None: error('no_emuhawk')
                title = L('biz_none')
            pick = choose(title, [L('biz_install'), L('biz_choose')])
            if pick == 0:
                log(L('biz_installing'))
                old = biz if biz is not None and (biz / 'EmuHawk.exe').exists() else None
                try:
                    biz = wait_bg(lambda: install_bizhawk(log, old=old))
                    log(L('biz_installed').format(d=biz))
                except Exception as e:
                    error('biz_failed', str(e)[-600:]); return None
            elif pick == 1:
                d = filedialog.askdirectory(title=L('pick_bizhawk'), parent=root)
                if not d: return None
                biz = Path(d)
            else:
                return None
        cfg['bizhawk'] = str(biz); save_config(cfg)
        if not bizhawk_ready(biz, lambda key: info(key)):
            error('biz_not_started'); return None
        return biz

    def need_poptracker():
        """Found or saved PopTracker; asked once if neither (the answer is kept)."""
        if 'poptracker' not in cfg:
            found = find_poptracker(cfg)
            if found: cfg['poptracker'] = str(found); save_config(cfg)
            else: offer_poptracker()
        return find_poptracker(cfg)

    def offer_poptracker():
        pick = choose(L('pop_title'), [L('pop_install'), L('pop_choose'), L('pop_no')])
        if pick == 0:
            log(L('pop_installing'))
            try:
                cfg['poptracker'] = str(wait_bg(lambda: install_poptracker(log))); save_config(cfg)
            except Exception as e:
                error('pop_failed', str(e)[-600:])   # asked again next time
        elif pick == 1:
            set_poptracker()
        elif pick == 2:
            cfg['poptracker'] = ''; save_config(cfg)

    def set_poptracker():
        f = filedialog.askopenfilename(title=L('pick_poptracker'), parent=root, filetypes=[('PopTracker', 'poptracker.exe'), ('*', '*')])
        cfg['poptracker'] = f if f and Path(f).is_file() else ''; save_config(cfg)
        log(cfg['poptracker'] or L('poptracker_off'))

    def busy():
        s = state['session']
        if s and s.running(): error('busy'); return True
        return False

    def launch(patch: Path, address: str, password='', session=None):
        biz = need_bizhawk()
        if biz is None: return
        s = session or Session(log)
        log(L('patching'))
        try:
            rom = patch_rom(patch)        # may show Archipelago's own ROM picker: main thread
        except Exception as e:
            s.stop(); error('patch_failed', str(e)); log(''); return
        pop = need_poptracker()           # asked once, before BizHawk opens
        log(L('starting'))
        s.play(rom, biz, address, password)
        import logging
        plog = logging.getLogger('PokemonNuzPlay').info
        # C270: one box, ticked by default; the layout is Atlas (classic only when our PopTracker build is missing)
        pop, views, layout = tracker_for_layout(pop, bool(cfg.get('one_window', True)), 'atlas', plog)
        if pop: s.start_tracker(pop, cfg.get('lang', 'en'), address, patch_slot(patch), password, views)
        state['session'] = s
        log(L('playing'))
        dock = None
        if cfg.get('one_window', True) and os.name == 'nt':
            import logging
            from .one_window import Dock

            def keep_layout(d):
                cfg['one_window_layout'] = d; save_config(cfg)
            dock = Dock(root, s.pids, cfg.get('lang', 'en'), cfg.get('one_window_layout'), on_settings=keep_layout,
                        log=plog, layout=layout, history={'logs': user_dir('logs'), 'me': patch_slot(patch)})

        def watch():
            if s.running(): root.after(1000, watch); return
            if dock: dock.close()
            code, out = s.result
            s.stop(keep_client=s.server is None)
            if code: error('launch_failed', out.strip()[-1500:]); log('')
            else: log(L('done'))
        root.after(1000, watch)

    def options_form(title, on_ok, ok_label, ask_name=True, initial=None, allow_file=True):
        """Name + recommended-settings picker + every option. on_ok(name, values, yaml_path_or_None)."""
        fr = cfg.get('lang') == 'fr'
        w = tk.Toplevel(root); w.title(title); w.transient(root); w.grab_set()
        f = ttk.Frame(w, padding=12); f.pack(fill='both', expand=True)
        row = 0
        name = tk.StringVar(value=cfg.get('name', 'Player'))
        if ask_name:
            ttk.Label(f, text=L('name')).grid(row=row, column=0, sticky='w', pady=3)
            ttk.Entry(f, textvariable=name, width=24).grid(row=row, column=1, sticky='we'); row += 1
        preset_names = [p[1] if fr else p[2] for p in PRESETS]
        ttk.Label(f, text=L('preset'), font=('Segoe UI', 9, 'bold')).grid(row=row, column=0, sticky='w', pady=(8, 3))
        preset = tk.StringVar()
        pbox = ttk.Combobox(f, textvariable=preset, values=preset_names, state='readonly', width=36)
        pbox.grid(row=row, column=1, sticky='we', pady=(8, 3)); row += 1
        desc = tk.StringVar()
        ttk.Label(f, textvariable=desc, wraplength=420, foreground='#555').grid(row=row, column=0, columnspan=2, sticky='w', pady=(0, 6)); row += 1
        ttk.Separator(f).grid(row=row, column=0, columnspan=2, sticky='we', pady=4); row += 1
        start = dict(preset_values(PRESETS[0][0]))
        start.update(initial if initial is not None else cfg.get('options', {}))
        chosen = {}
        updating = {'on': False}
        main_keys = {o[0] for o in OPTIONS}
        advanced = {k: v for k, v in start.items() if k not in main_keys}   # changed advanced options only
        adv_label = tk.StringVar()

        def values():
            return dict({k: c[l.index(v.get())][0] for k, (v, c, l) in chosen.items()}, **advanced)

        def show_advanced():
            got = advanced_form(w, advanced)
            if got is not None:
                advanced.clear(); advanced.update(got)
                adv_label.set(L('advanced_n').format(n=len(advanced)) if advanced else '')

        def refresh(*_):
            if updating['on']: return
            p = matching_preset(values())
            preset.set((p[1] if fr else p[2]) if p else L('custom'))
            desc.set((p[3] if fr else p[4]) if p else L('custom_d'))

        def apply_preset(*_):
            if preset.get() not in preset_names: return
            vals = PRESETS[preset_names.index(preset.get())][5]
            updating['on'] = True
            for k, (v, c, l) in chosen.items():
                if k in vals: v.set(l[[x[0] for x in c].index(vals[k])])
            updating['on'] = False
            refresh()
        pbox.bind('<<ComboboxSelected>>', apply_preset)

        for key, lfr, len_, choices, default in OPTIONS:
            ttk.Label(f, text=lfr if fr else len_).grid(row=row, column=0, sticky='w', pady=3, padx=(0, 10))
            labels = [c[1] if fr else c[2] for c in choices]
            keys = [c[0] for c in choices]
            current = start.get(key, default)
            var = tk.StringVar(value=labels[keys.index(current)] if current in keys else labels[keys.index(default)])
            ttk.Combobox(f, textvariable=var, values=labels, state='readonly', width=36).grid(row=row, column=1, sticky='we')
            chosen[key] = (var, choices, labels); var.trace_add('write', refresh); row += 1
        refresh()

        def ok():
            vals = values()
            if ask_name:
                cfg['name'] = name.get(); cfg['options'] = vals; save_config(cfg)
            w.destroy(); on_ok(name.get(), vals, None)

        def use_file():
            p = filedialog.askopenfilename(parent=w, filetypes=[('YAML', '*.yaml *.yml')])
            if p: w.destroy(); on_ok(name.get(), None, Path(p))
        adv = ttk.Frame(f); adv.grid(row=row, column=0, columnspan=2, pady=(8, 0), sticky='w'); row += 1
        ttk.Button(adv, text=L('advanced'), command=show_advanced).pack(side='left')
        adv_label.set(L('advanced_n').format(n=len(advanced)) if advanced else '')
        ttk.Label(adv, textvariable=adv_label, foreground='#a05000').pack(side='left', padx=8)
        b = ttk.Frame(f); b.grid(row=row, column=0, columnspan=2, pady=(10, 0), sticky='e')
        if allow_file: ttk.Button(b, text=L('use_yaml'), command=use_file).pack(side='left', padx=4)
        ttk.Button(b, text=L('cancel'), command=w.destroy).pack(side='left', padx=4)
        ttk.Button(b, text=ok_label, command=ok).pack(side='left', padx=4)
        return w

    def advanced_form(parent, current, selftest_shot=None):
        """Every other scalar option, by group. Returns {key: yaml value} of the options that differ from their
        default, or None if cancelled."""
        from Options import Choice, Range, Toggle
        groups = advanced_options()
        w = tk.Toplevel(parent); w.title(L('advanced_title')); w.transient(parent); w.grab_set()
        outer = ttk.Frame(w, padding=10); outer.pack(fill='both', expand=True)
        ttk.Label(outer, text=L('advanced_d'), wraplength=620, foreground='#555').pack(anchor='w', pady=(0, 6))
        holder = ttk.Frame(outer); holder.pack(fill='both', expand=True)
        canvas = tk.Canvas(holder, highlightthickness=0, width=640, height=420)
        bar = ttk.Scrollbar(holder, orient='vertical', command=canvas.yview)
        inner = ttk.Frame(canvas); canvas.create_window((0, 0), window=inner, anchor='nw')
        inner.bind('<Configure>', lambda e: canvas.configure(scrollregion=canvas.bbox('all')))
        canvas.configure(yscrollcommand=bar.set); canvas.pack(side='left', fill='both', expand=True); bar.pack(side='right', fill='y')
        canvas.bind_all('<MouseWheel>', lambda e: canvas.yview_scroll(int(-e.delta / 120), 'units'))
        doc = tk.StringVar()
        ttk.Label(outer, textvariable=doc, wraplength=620, foreground='#333', justify='left').pack(anchor='w', pady=(6, 0), fill='x')
        fields = {}   # key -> (class, tk var, to_yaml)
        r = 0
        for gname, rows in groups:
            ttk.Label(inner, text=gname, font=('Segoe UI', 10, 'bold')).grid(row=r, column=0, columnspan=2, sticky='w', pady=(8, 2)); r += 1
            for key, cls in rows:
                default = option_yaml_value(cls, cls.default)
                cur = current.get(key, default)
                lab = ttk.Label(inner, text=getattr(cls, 'display_name', key))
                lab.grid(row=r, column=0, sticky='w', padx=(10, 12), pady=2)
                shown = {}   # label shown -> yaml value
                if issubclass(cls, Range):
                    var = tk.StringVar(value=str(cur))
                    widget = ttk.Spinbox(inner, from_=cls.range_start, to=cls.range_end, textvariable=var, width=12)
                else:
                    names = ['true', 'false'] if issubclass(cls, Toggle) else list(dict.fromkeys(cls.name_lookup.values()))
                    yes_no = {'true': L('yes'), 'false': L('no')}
                    shown = {yes_no.get(n) or n.replace('_', ' ').capitalize(): n for n in names}
                    back = {v: k for k, v in shown.items()}
                    var = tk.StringVar(value=back.get(cur, back[default]))
                    widget = ttk.Combobox(inner, textvariable=var, values=list(shown), state='readonly', width=34)
                widget.grid(row=r, column=1, sticky='w', pady=2)
                text = ' '.join((cls.__doc__ or '').split())
                for wd in (lab, widget):
                    wd.bind('<Enter>', lambda e, t=text, n=getattr(cls, 'display_name', key): doc.set(f'{n} : {t}'))
                fields[key] = (cls, var, default, shown); r += 1
        result = {}

        def collect():
            got = {}
            for key, (cls, var, default, shown) in fields.items():
                v = shown.get(var.get(), var.get().strip())
                if issubclass(cls, Range):
                    try: v = str(min(max(int(v), cls.range_start), cls.range_end))
                    except ValueError: v = default
                if v != default: got[key] = v
            return got

        def ok():
            result['v'] = collect(); canvas.unbind_all('<MouseWheel>'); w.destroy()

        def reset():
            for key, (cls, var, default, shown) in fields.items():
                var.set(next((k for k, v in shown.items() if v == default), default))

        def cancel():
            canvas.unbind_all('<MouseWheel>'); w.destroy()
        b = ttk.Frame(outer); b.pack(fill='x', pady=(8, 0))
        ttk.Button(b, text=L('defaults'), command=reset).pack(side='left')
        ttk.Button(b, text=L('ok'), command=ok).pack(side='right')
        ttk.Button(b, text=L('cancel'), command=cancel).pack(side='right', padx=6)
        w.protocol('WM_DELETE_WINDOW', cancel)
        if selftest_shot:
            w.update(); time.sleep(0.3); _capture_window(w, selftest_shot); cancel(); return None
        parent.wait_window(w)
        return result.get('v')

    def do_solo():
        if busy(): return

        def go(name, values, path):
            work = user_dir('nuz_play', time.strftime('solo_%Y%m%d_%H%M%S'))
            players = work / 'players'; players.mkdir(parents=True)
            if path: shutil.copy2(path, players / path.name)
            else: (players / 'player.yaml').write_text(make_yaml(name, values), encoding='utf-8')
            log(L('generating'))
            try:
                _, patches, multidata = wait_bg(lambda: generate(players, work / 'out', log))
            except Exception as e:
                gen_error(e); return
            s = Session(log); port = free_port()
            log(L('server')); s.start_server(multidata, port)
            record_game({'kind': 'solo', 'slot': patch_slot(patches[0]), 'patch': patches[0], 'multidata': multidata, 'port': port})
            launch(patches[0], f'localhost:{port}', session=s)
        options_form(L('solo'), go, L('start'))

    def do_yaml():
        def go(name, values, path):
            out = filedialog.asksaveasfilename(parent=root, defaultextension='.yaml', initialfile=f"{clean_name(name) or 'Player'}.yaml",
                                               filetypes=[('YAML', '*.yaml')])
            if out:
                Path(out).write_text(make_yaml(name, values), encoding='utf-8'); info('yaml_saved'); log(out)
        options_form(L('yaml'), go, L('save'), allow_file=False)

    def players_form(on_ok, prefill=()):
        """Host: one row per player = (name, preset values) or (name, YAML file). on_ok(rows)."""
        fr = cfg.get('lang') == 'fr'
        w = tk.Toplevel(root); w.title(L('players')); w.transient(root); w.grab_set()
        f = ttk.Frame(w, padding=12); f.pack(fill='both', expand=True)
        ttk.Label(f, text=L('players'), font=('Segoe UI', 11, 'bold')).pack(anchor='w')
        ttk.Label(f, text=L('players_d'), wraplength=560, foreground='#555').pack(anchor='w', pady=(2, 8))
        add = ttk.Frame(f); add.pack(fill='x')
        ttk.Label(add, text=L('name')).pack(side='left')
        name = tk.StringVar(value=cfg.get('name', ''))
        entry = ttk.Entry(add, textvariable=name, width=18); entry.pack(side='left', padx=6)
        choices = [p[1] if fr else p[2] for p in PRESETS] + [L('custom_edit')]
        setting = tk.StringVar(value=choices[0])
        ttk.Combobox(add, textvariable=setting, values=choices, state='readonly', width=30).pack(side='left', padx=6)
        rows = []
        tree = ttk.Treeview(f, columns=('name', 'settings'), show='headings', height=8, selectmode='browse')
        tree.heading('name', text=L('col_name')); tree.heading('settings', text=L('col_settings'))
        tree.column('name', width=160); tree.column('settings', width=380)
        tree.pack(fill='both', expand=True, pady=8)

        def taken(n):
            return any(r[0].lower() == n.lower() for r in rows)

        def push(n, values, path, label):
            rows.append((n, values, path)); tree.insert('', 'end', values=(n, label))

        def add_player(*_):
            n = clean_name(name.get())
            if not n or n != name.get().strip() or taken(n):
                messagebox.showerror(L('title'), L('bad_name').format(name=name.get()), parent=w)
                return
            i = choices.index(setting.get())
            if i < len(PRESETS):
                push(n, preset_values(PRESETS[i][0]), None, choices[i])
                name.set(''); entry.focus_set()
            else:
                def custom(_n, values, _p):
                    push(n, values, None, describe(values, fr)); name.set('')
                options_form(f'{L("custom")} — {n}', custom, L('add_player'), ask_name=False, initial=PRESETS[0][5], allow_file=False)
        for r in prefill: push(*r)
        entry.bind('<Return>', add_player)
        ttk.Button(add, text=L('add_player'), command=add_player).pack(side='left')

        def add_yamls():
            for fpath in filedialog.askopenfilenames(parent=w, title=L('pick_yamls'), filetypes=[('YAML', '*.yaml *.yml')]):
                n = yaml_player_name(Path(fpath))
                if taken(n): messagebox.showerror(L('title'), L('bad_name').format(name=n), parent=w); continue
                push(n, None, Path(fpath), 'YAML: ' + Path(fpath).name)

        def remove():
            for item in tree.selection():
                del rows[tree.index(item)]; tree.delete(item)

        def create():
            if not rows: messagebox.showerror(L('title'), L('no_players'), parent=w); return
            w.destroy(); on_ok(list(rows))
        b = ttk.Frame(f); b.pack(fill='x')
        ttk.Button(b, text=L('add_yamls'), command=add_yamls).pack(side='left')
        ttk.Button(b, text=L('remove'), command=remove).pack(side='left', padx=6)
        ttk.Button(b, text=L('create'), command=create).pack(side='right')
        ttk.Button(b, text=L('cancel'), command=w.destroy).pack(side='right', padx=6)
        entry.focus_set()
        return w

    def do_host():
        players_form(host_create)

    def host_create(rows):
        work = user_dir('nuz_play', time.strftime('host_%Y%m%d_%H%M%S'))
        players = work / 'players'; write_players(players, rows)
        log(L('generating'))
        try:
            z, patches, multidata = wait_bg(lambda: generate(players, work / 'out', log))
        except Exception as e:
            gen_error(e); return
        web = choose(L('host_how'), [L('host_web'), L('host_local')]) == 0
        if web:
            log(L('uploading'))
            try:
                link = wait_bg(lambda: upload_game(z, log))
            except Exception as e:   # site down, no internet, refused: the manual steps as before
                error('upload_failed', str(e)[-500:]); log('')
                if os.name == 'nt': os.startfile(str(work / 'out'))
                import webbrowser
                webbrowser.open('https://archipelago.gg/uploads')
                info('host_web_steps', zip=z.name)
                return
            (work / 'room_link.txt').write_text(link + '\n', encoding='utf-8')
            cfg['last_room'] = link; save_config(cfg); log(link)
            room_window(link, [patch_slot(pp) for pp in patches])
        else:
            port = 38281
            s = Session(log); s.start_server(multidata, port, visible=True)
            record_game({'kind': 'host', 'multidata': multidata, 'port': port, 'players': [patch_slot(p) for p in patches]})
            try:
                ip = socket.gethostbyname(socket.gethostname())
            except OSError:
                ip = '<IP>'
            info('host_local_steps', addr=f'{ip}:{port}', port=port)

    def do_join(patch_file=None):
        if busy(): return
        addr = simpledialog.askstring(L('join'), L('address'), initialvalue=cfg.get('address', 'archipelago.gg:'), parent=root)
        if not addr: return
        slot = None
        if not patch_file:
            slot = simpledialog.askstring(L('join'), L('slot'), initialvalue=cfg.get('name', ''), parent=root)
            if not slot: return
        pw = simpledialog.askstring(L('join'), L('password'), parent=root) or ''
        cfg['address'] = addr; save_config(cfg)
        join_game(addr, slot, pw, patch_file)

    def join_game(addr, slot, pw='', patch_file=None):
        server = addr.strip()
        if slot:
            log(L('waking') if room_link(addr) else L('downloading'))
            try:
                server, patch_file = wait_bg(lambda: connect_game(addr, slot.strip(), pw, log))
            except Exception as e:
                if room_link(addr): error('unreachable', str(e)[-600:]); log(''); return
                if not messagebox.askyesno(L('title'), L('download_failed') + '\n\n' + str(e)[-800:], parent=root): log(''); return
                patch_file = filedialog.askopenfilename(parent=root, title=L('pick_patch'), filetypes=[("Pokémon Nuz'", '*' + PATCH_SUFFIX)])
                if not patch_file: log(''); return
        elif room_link(addr):
            log(L('waking'))
            try: server = wait_bg(lambda: connect_game(addr, patch_slot(Path(patch_file)), pw, log)[0])
            except Exception as e: error('unreachable', str(e)[-600:]); log(''); return
        record_game(join_entry(addr, server, Path(patch_file), slot.strip() if slot else patch_slot(Path(patch_file)), pw))
        launch(Path(patch_file), server, pw)

    def room_window(link, players, selftest_shot=None):
        """C263: the room is ready: its link (Copy) for the players, and Play now for the host."""
        w = tk.Toplevel(root); w.title(L('title')); w.transient(root); w.grab_set()
        f = ttk.Frame(w, padding=14); f.pack(fill='both', expand=True)
        ttk.Label(f, text=L('room_ready'), font=('Segoe UI', 11, 'bold')).pack(anchor='w')
        ttk.Label(f, text=L('room_ready_d'), wraplength=520, foreground='#555').pack(anchor='w', pady=(4, 8))
        row = ttk.Frame(f); row.pack(fill='x')
        var = tk.StringVar(value=link)
        ttk.Entry(row, textvariable=var, state='readonly', width=58).pack(side='left', fill='x', expand=True)
        copied = tk.StringVar()

        def copy():
            root.clipboard_clear(); root.clipboard_append(link); copied.set(L('copied'))
        ttk.Button(row, text=L('copy'), command=copy).pack(side='left', padx=6)
        ttk.Label(f, textvariable=copied, foreground='#2a7a2a').pack(anchor='w')
        picked = {}
        if players:   # C264: a game hosted only for other games has no Nuz' player to play here
            play_row = ttk.Frame(f); play_row.pack(fill='x', pady=(10, 0))
            ttk.Label(play_row, text=L('play_as')).pack(side='left')
            me = tk.StringVar(value=cfg.get('name') if cfg.get('name') in players else players[0])
            ttk.Combobox(play_row, textvariable=me, values=players, state='readonly', width=18).pack(side='left', padx=6)
            ttk.Button(play_row, text=L('play_now'), command=lambda: (picked.update(slot=me.get()), w.destroy())).pack(side='left')
        ttk.Button(f, text=L('close'), command=w.destroy).pack(anchor='e', pady=(12, 0))
        if selftest_shot:
            w.update(); time.sleep(0.3); _capture_window(w, selftest_shot); w.destroy(); return
        root.wait_window(w)
        if picked.get('slot'):
            cfg['address'] = link; save_config(cfg)
            join_game(link, picked['slot'])

    def do_resume():
        if busy(): return
        games = load_games()
        if not games: info('no_games'); return
        fr = cfg.get('lang') == 'fr'
        w = tk.Toplevel(root); w.title(L('resume')); w.transient(root); w.grab_set()
        f = ttk.Frame(w, padding=12); f.pack(fill='both', expand=True)
        ttk.Label(f, text=L('resume'), font=('Segoe UI', 11, 'bold')).pack(anchor='w', pady=(0, 6))
        cols = ('when', 'kind', 'player', 'game')
        tree = ttk.Treeview(f, columns=cols, show='headings', height=min(10, max(4, len(games))), selectmode='browse')
        for c, width in zip(cols, (120, 130, 120, 260)):
            tree.heading(c, text=L('col_' + c)); tree.column(c, width=width)
        for g in games:
            where = g.get('room') or g.get('address') or Path(g.get('multidata', '')).stem
            who = g.get('slot') or ', '.join(g.get('players', []))
            tree.insert('', 'end', values=(g.get('when', ''), L('kind_' + g['kind']), who, where))
        tree.pack(fill='both', expand=True)
        tree.selection_set(tree.get_children()[0])
        picked = {}

        def go(*_):
            sel = tree.selection()
            if sel: picked['g'] = games[tree.index(sel[0])]; w.destroy()

        def forget():
            sel = tree.selection()
            if not sel: return
            g = games.pop(tree.index(sel[0])); tree.delete(sel[0])
            path = games_file(); kept = [x for x in load_games(path) if x.get('id') != g.get('id')]
            path.write_text(json.dumps(kept, indent=1), encoding='utf-8')
        tree.bind('<Double-1>', go)
        b = ttk.Frame(f); b.pack(fill='x', pady=(8, 0))
        ttk.Button(b, text=L('forget'), command=forget).pack(side='left')
        ttk.Button(b, text=L('resume_btn'), command=go).pack(side='right')
        ttk.Button(b, text=L('cancel'), command=w.destroy).pack(side='right', padx=6)
        if os.environ.get('NUZ_PLAY_GUI_SELFTEST'): return w
        root.wait_window(w)
        g = picked.get('g')
        if g: resume(g)

    def resume(g):
        s = Session(log)
        if g['kind'] in ('solo', 'host'):
            log(L('server'))
            try: address, patch = resume_server(s, g, log)
            except Exception as e: error('launch_failed', str(e)); log(''); return
            if g['kind'] == 'host':
                state['host_server'] = s
                try: ip = socket.gethostbyname(socket.gethostname())
                except OSError: ip = '<IP>'
                info('host_local_steps', addr=f"{ip}:{g['port']}", port=g['port']); log(''); return
            launch(patch, address, session=s); return
        target = g.get('room') or g.get('address')
        pw = ''
        if g.get('password'):
            pw = simpledialog.askstring(L('resume'), L('password'), parent=root) or ''
        while True:
            log(L('waking') if room_link(target) else L('downloading'))
            try:
                address, patch = wait_bg(lambda: resume_join(g, target, pw, log))
                break
            except Unreachable as e:
                error('unreachable', str(e)[-400:])
                target = simpledialog.askstring(L('resume'), L('resume_address'), initialvalue=target, parent=root)
                if not target: log(''); return
            except Exception as e:
                error('launch_failed', str(e)[-800:]); log(''); return
        record_game(dict(g, address=address, patch=patch, room=target.strip() if room_link(target) else g.get('room')))
        launch(patch, address, pw)

    def set_bizhawk():
        d = filedialog.askdirectory(title=L('pick_bizhawk'), parent=root)
        if d:
            if (Path(d) / 'EmuHawk.exe').exists():
                cfg['bizhawk'] = d; save_config(cfg); log(d)
                if bizhawk_version(Path(d)) != BIZHAWK_VERSION:   # C271: said now, fixed when the game starts
                    messagebox.showwarning(L('title'), L('biz_wrong').format(v=bizhawk_version(Path(d)) or '?'), parent=root)
            else: error('no_emuhawk')

    def toggle_lang():
        cfg['lang'] = 'en' if cfg.get('lang') == 'fr' else 'fr'; save_config(cfg); build()

    def build():
        for c in root.winfo_children(): c.destroy()
        root.title(L('title'))
        f = ttk.Frame(root, padding=16); f.pack(fill='both', expand=True)
        ttk.Label(f, text="Pokémon Nuz'", font=('Segoe UI', 18, 'bold')).pack(anchor='w')
        for key, cmd in (('resume', do_resume), ('solo', do_solo), ('host', do_host), ('join', do_join), ('yaml', do_yaml)):
            row = ttk.Frame(f); row.pack(fill='x', pady=4)
            ttk.Button(row, text=L(key), width=22, command=cmd).pack(side='left')
            ttk.Label(row, text=L(key + '_d'), wraplength=360).pack(side='left', padx=10)
        if os.name == 'nt':
            one = tk.BooleanVar(value=bool(cfg.get('one_window', True)))

            def set_one():
                cfg['one_window'] = one.get(); save_config(cfg)
            ttk.Checkbutton(f, text=L('one_window'), variable=one, command=set_one).pack(anchor='w', pady=(10, 0))
        ttk.Label(f, text=L('rom_note'), wraplength=520, foreground='#555').pack(anchor='w', pady=(10, 0))
        apv = ap_version()
        if apv and apv > AP_TESTED:   # C271: newer Archipelago than tested (older than 0.6.7 does not load the world)
            ttk.Label(f, text=L('ap_newer').format(v='.'.join(map(str, apv))), wraplength=520,
                      foreground='#b45309').pack(anchor='w', pady=(6, 0))
        bottom = ttk.Frame(f); bottom.pack(fill='x', pady=(10, 0))
        ttk.Button(bottom, text=L('settings'), command=set_bizhawk).pack(side='left')
        ttk.Button(bottom, text=L('poptracker_btn'), command=offer_poptracker).pack(side='left', padx=6)
        ttk.Button(bottom, text=L('lang'), command=toggle_lang).pack(side='right')
        ttk.Label(f, textvariable=status, wraplength=520).pack(anchor='w', pady=(8, 0))

    def on_close():
        s = state['session']
        if s and s.running() and not messagebox.askyesno(L('title'), L('busy') + '\n\nOK ?', parent=root): return
        root.destroy()
    root.protocol('WM_DELETE_WINDOW', on_close)
    build()
    if patch_file: root.after(200, lambda: do_join(patch_file))
    selftest = os.environ.get('NUZ_PLAY_GUI_SELFTEST')
    if selftest:
        def shoot():
            for lang in ('fr', 'en'):
                cfg['lang'] = lang; build(); root.update(); time.sleep(0.3)
                _capture_window(root, os.path.join(selftest, f'main_{lang}.bmp'))
                fr = lang == 'fr'
                for tag, init in (('solo', PRESETS[0][5]), ('relaxed', preset_values('relaxed')),
                                  ('custom', dict(PRESETS[0][5], nuzlocke_level_cap='false'))):
                    form = options_form(L('solo'), lambda *a: None, L('start'), initial=init); form.update(); time.sleep(0.3)
                    _capture_window(form, os.path.join(selftest, f'{tag}_{lang}.bmp')); form.destroy()
                custom = dict(PRESETS[0][5], nuzlocke_level_cap='false')
                form = players_form(lambda rows: None, prefill=[
                    ('Ash', preset_values('recommended'), None, describe(preset_values('recommended'), fr)),
                    ('Misty', preset_values('challenge'), None, describe(preset_values('challenge'), fr)),
                    ('Brock', custom, None, describe(custom, fr)),
                    ('Chima', None, Path('chima.yaml'), 'YAML: chima.yaml')])
                form.update(); time.sleep(0.3)
                _capture_window(form, os.path.join(selftest, f'host_{lang}.bmp')); form.destroy()
                room_window('https://archipelago.gg/room/AbCdEfGhIjKlMnOpQrStUv', ['Ash', 'Misty'],
                            selftest_shot=os.path.join(selftest, f'room_{lang}.bmp'))
                room_window('https://archipelago.gg/room/AbCdEfGhIjKlMnOpQrStUv', [],
                            selftest_shot=os.path.join(selftest, f'room_other_games_{lang}.bmp'))
                advanced_form(root, {'game_text_speed': 'fast'}, selftest_shot=os.path.join(selftest, f'advanced_{lang}.bmp'))
                if load_games():
                    form = do_resume(); form.update(); time.sleep(0.3)
                    _capture_window(form, os.path.join(selftest, f'resume_{lang}.bmp')); form.destroy()
            root.destroy()
        root.after(500, shoot)
    root.mainloop()
    s = state['session']
    if s:
        while s.running(): time.sleep(0.5)
        s.stop()
    return 0


def main(*args) -> None:
    import Utils
    Utils.init_logging('PokemonNuzPlay', exception_logger='Client')
    argv = [a for a in args if a]
    patch = argv[0] if argv and argv[0].endswith(PATCH_SUFFIX) else None   # opened with a patch file
    sys.exit(run_gui(patch) if patch or not argv else run_cli(argv))
