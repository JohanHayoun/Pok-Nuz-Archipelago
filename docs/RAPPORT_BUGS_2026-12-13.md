# Nuz' bêta C250 — rapport de bêta-test Windows et deux correctifs

13 décembre 2026 · reprise du projet à partir de la passation C250 · candidat proposé : **C251** (C250 + 2 correctifs)

## Résumé

Premier test sous **Windows natif** (Windows 11, Python 3.14, Archipelago 0.6.8, BizHawk 2.11.1 win-x64/mGBA, PopTracker 0.36.0). Deux défauts trouvés et corrigés :

1. **Windows : aucune partie ne démarre.** Le connecteur ne trouve pas la fenêtre principale de BizHawk ; le lanceur refuse chaque session. Propre à Windows.
2. **Toutes plateformes : arrêt silencieux de la sauvegarde sécurisée.** Après une sauvegarde native ordinaire, plus aucune sauvegarde n'est sécurisée jusqu'à la fin de la session, sans message ; à la fermeture, le lanceur refuse avec `EXIT CHECKPOINT MISMATCH` et la partie suivante ne démarre plus.

Correctif : **3 fichiers du kit** modifiés (`connector/nuz_flush.lua`, `connector/connector_c127.lua`, `save_worker.py`). APWorld, trackers, ROM et format de sauvegarde **inchangés** : les seeds et ROM déjà générées restent valables, aucune migration de profil. Aucune règle de gameplay modifiée.

## Bug 1 — Windows : `NUZ START HANDSHAKE REFUSED … nuz_flush.lua:72`

**Symptôme.** `nuz.py play` lance BizHawk, puis :
`NUZ START HANDSHAKE REFUSED: …/connector/nuz_flush.lua:72: attempt to index a nil value (local 'x')`, code 3. Le refus est propre (verrou retiré, profil intact).

**Cause.** `nuz_flush.lua` (snap) et `connector_c127.lua` (nuz_snapshot) parcourent `Application.OpenForms` par index (`OpenForms[i]`). Sous BizHawk 2.11.1 / .NET Framework (Windows), l'accès indexé depuis Lua renvoie `nil`, y compris `OpenForms:get_Item(i)`. Sous Mono (Linux), il fonctionne, d'où l'absence de détection dans les qualifications.

**Preuve.** Script de diagnostic exécuté dans BizHawk Windows : `Count = 2`, `OpenForms[0]` et `[1]` → `nil`, alors que l'énumérateur renvoie `MainForm, LuaConsole` et le cœur `MGBAHawk`.

**Correctif.** Parcourir la collection avec `GetEnumerator()` / `MoveNext()` / `Current` (fonctionne sous les deux runtimes). Mêmes conditions qu'avant : exactement une `MainForm`.

## Bug 2 — sauvegarde sécurisée bloquée par l'octet 9 du bloc dresseur

**Symptôme (reproduit deux fois en jeu réel).** Les premières sauvegardes affichent « Nuz: save secured », puis plus rien : les sauvegardes manuelles et automatiques suivantes ne sont pas sécurisées, sans suspension ni message. À la fermeture : `NUZ EXIT CHECKPOINT MISMATCH: primary/checkpoint mismatch; no automatic recovery`.
- Session 1 : générations 1–3 sécurisées, 4–7 non ; primaire gen 7 (écrit par BizHawk à la fermeture), checkpoint gen 3.
- Session 2, avec journal de diagnostic : gen 1 sécurisée, puis
  `SKIP not next: gen 1->2 (slot 1->0) adjacent=true trainer_same=false old_slot_untouched=true`,
  puis toutes les générations suivantes `adjacent=false`.

**Cause.** `slot()` dans `nuz_flush.lua` et `selected()` dans `save_worker.py` prennent comme identité du dresseur les **14 premiers octets** du secteur 0 (SaveBlock2) : nom (0–7), genre (8), **octet 9**, ID dresseur (10–13). L'octet 9 n'est pas une donnée d'identité : c'est un octet de drapeaux de warp que le jeu modifie lui-même lors de sauvegardes ordinaires.

Relevé sur les fichiers réels :

```
gen 1  bb bb ff ff ff ff ff ff 00 00 56 74 bd 2e
gen 2  bb bb ff ff ff ff ff ff 00 02 56 74 bd 2e   <- refusée : "trainer changed"
gen 3  bb bb ff ff ff ff ff ff 00 00 56 74 bd 2e
```

Une seule bascule suffit. La sauvegarde adjacente est refusée, la suivante a un écart de 2 générations, et la règle d'adjacence (correcte) bloque ensuite tout jusqu'à la fin de la session. Aucun `revoke` n'étant déclenché, le joueur n'est pas averti. Le code est identique sous Linux. Les bancs C242–C250 n'ont pas déclenché cette bascule.

**Correctif.** Identité = nom + genre + ID dresseur (octets 0–8 et 10–13), dans les deux fichiers. Adjacence stricte, slot précédent intact, checkpoint, refus des générations non adjacentes : **inchangés**.

**Non modifié volontairement.** `apworld/pokemon_nuz/candidate_bizhawk_save.py` (ligne 30, `ca[0][:0xe]`) contient la même comparaison, mais ne sert que le chemin expérimental `NUZ_MANAGED_PILOT`, qui doit rester désactivé. À corriger le jour où ce chemin serait activé.

## Correctif 3 — échecs aléatoires de génération (4 % des seeds)

Un balayage de 400 seeds, une valeur tirée au hasard pour chaque option du modèle joueur (`tools/gen_sweep.py`), a donné 16 échecs :

- **11 avec `accessibility: minimal`** : Archipelago peut alors laisser des emplacements inaccessibles, et l'audit C70 refuse la seed (toutes les zones Nuzlocke doivent rester atteignables). Nuz force désormais `full` dans `apply_nuzlocke_options`, avec un avertissement, comme ses autres options forcées.
- **5 avec un filtre d'espèces sur les dresseurs** (ex. `completely_random_except_legendaries`) : un starter aléatoire pouvait être légendaire, le rival utilise toujours les starters, et le filtre C71 refusait l'équipe du rival. Les starters sont maintenant tirés parmi les espèces dont toute la lignée passe le filtre des dresseurs (seulement quand ce filtre est actif).

Les seeds sans ces réglages sont identiques (167/167 spoilers inchangés). Après correctif : 401/401 seeds OK. Multiworld généré sans erreur avec ChecksFinder, Hollow Knight, Stardew Valley + The Witness, et deux joueurs Nuz. `skip_intro: true` reste refusé par conception sauf en Connecté sans Turn-Over.

## Retours bêta Chima / Piway (seed C250 AP_00102058207186207126) — C252

Seed et YAML fournis par les joueurs analysés (Chima : Connecté, Challenge, Turn-Over ; Piway : Connecté, Challenge, sans Turn-Over).

### Défauts corrigés

| Retour | Cause | Correctif |
|---|---|---|
| Piway : captures illimitées au Parc Safari | En Connecté **sans** Turn-Over, l'action « Ball » du Safari restait celle du jeu : la garde Safari n'existe que dans le patch embarqué Turn-Over. | Nouvelle étape `apply_nuz_safari_connected` (`native/safari_connected/guard.s`, 0x08f3f000) : lancer refusé avec la séquence de refus déjà vérifiée du profil Turn-Over (aucune Safari Ball consommée, le tour passe), sauf Pokémon chromatique si la Shiny Clause est active (`nz_capture_allowed` certifié). |
| Piway : pas toujours de notification de réception d'un Pokémon | Le client applique la règle AP d'origine : notification seulement pour un objet de progression ou venant de son propre monde. Les récompenses Pokémon sont « useful » et, avec `non_local_items` par défaut, viennent toujours d'un autre monde. | Règle commune `receipt_display` : les récompenses Pokémon sont toujours annoncées (client, publication Turn-Over, pilote). |
| Chima : module « Équipe par ancienneté » vide ; Les deux : « Objectifs de zone » vidés pendant les combats | Le jeu ne publie l'équipe et l'objectif qu'en exploration ; les deux panneaux s'effaçaient 5 s après le dernier paquet, donc à chaque combat ou menu. | Les panneaux gardent la dernière vue valide tant que la même session AP reste connectée (EN et FR). Un nouveau paquet, une sortie de zone, une déconnexion ou un changement de seed remplacent ou effacent toujours. |
| Les deux : objectifs de zone en vert sans moyen de les réussir | En mode Challenge, le tracker demandait seulement d'atteindre une partie de la zone. Le générateur (catalogue C68) exige tous les dresseurs de la zone, ou une méthode de rencontre utilisable (sol, Surf, une canne). | `tools/gen_zone_challenge_lua.py` génère les mêmes règles pour 76 zones (28 sauvages, 42 dresseurs, 6 arènes) ; appliquées seulement en Challenge. Exploration et Safari inchangés. |

Vérification Safari dans BizHawk (ROM de seed réelle, sauvegarde jetable placée à l'entrée du Safari, `tools/native_safari/`) : ROM gardée → 4 lancers refusés, 30/30 Safari Balls, menu de combat de retour, sur les deux entrées (Shiny Clause et refus seul) ; ROM témoin non gardée → balle lancée (30 → 29). **Non vérifié en jeu :** capture d'un chromatique au Safari, et le cas exact du module Turn-Over FR de Chima. Les tables FR et EN du module sont complètes et identiques hors libellés ; la seule cause trouvée est l'effacement après 5 s, qui touche les deux langues. À revérifier en partie Turn-Over.

### Par conception (pas modifié)

- **Pokémon statiques non capturables (Ronflex…)** : en Connecté, les Pokémon viennent des récompenses de zone ; les captures sauvages sont refusées sauf chromatique. Les joueurs préfèrent ce comportement, il est conservé.

### Amélioration possible (décision de conception)

- **Objets « avancés » très tôt** : dans leur spoiler, Badge Âme en sphère 1 (objectif Route 22), CS Surf en sphère 3, Cascade et Badge Marais en sphère 4. C'est le placement Archipelago : les objectifs de zone sont de nombreux emplacements accessibles tôt, et `progression_balancing: normal` avance les objets clés. Pistes : baisser `progression_balancing` dans les YAML, ou limiter les objets de progression sur les premiers objectifs de zone (changement de règle, à décider).

## Validation

**Bancs automatiques (Windows) : 158/158.**

| Banc | Résultat |
|---|---|
| Installation/protection (`test_distribution.py`) | 11/11 |
| Sauvegarde/reprise (`test_c241.py`) | 42/42 |
| Lua sur 4 ROM réelles (`test_real_rom.lua`) — ROM régénérées sous Windows, **SHA identiques** à `rom_identity.json` C242 | 43/43 |
| Pont simulé (`test_bridge_c243.lua`) — le mock offre désormais aussi `GetEnumerator`, comme la vraie `FormCollection` | 27/27 |
| **Nouveau** : identité octet 9, Python | 5/5 |
| **Nouveau** : identité octet 9, Lua | 6/6 |
| **Nouveau** : régression génération, 16 jeux d'options (0/16 sur C250) | 16/16 |
| **Nouveau C252** : garde Safari (binaire = source, deux entrées, refus double patch et ROM Turn-Over), règle de notification | 6/6 |
| **Nouveau C252** : règle d'accès des objectifs de zone Challenge, trackers EN et FR | 2/2 |

Les nouveaux bancs utilisent les sauvegardes réelles de la session 2. Ils vérifient que les bascules 00→02 et 02→00 sont acceptées, qu'un nom ou un ID dresseur modifié et une génération sautée restent refusés, et que la version C250 de référence reproduit bien le refus.

**Jeu réel sous Windows (seed solo 4242, `on_check`) :** sauvegarde manuelle, check local (PC) et sauvegarde automatique, réception d'objets AP, sauvegardes sécurisées à travers les deux bascules de l'octet 9, fermeture normale (code 0), audit conforme, reprise de la génération sécurisée puis nouvelle sauvegarde sécurisée.

**Non testé :** autotracking PopTracker, sessions longues, multiworld avec un autre jeu, fin de partie, mode `timed`/`both` en jeu réel.

## Impact sur les bêta-testeurs existants

- Tout joueur peut avoir été touché, sous Windows ou Linux. Un profil touché est refusé au lancement (`CHECKPOINT MISMATCH`).
- **Rien n'est perdu** : la sauvegarde native la plus récente est dans le primaire, la dernière sécurisée dans le checkpoint et les backups.
- **Aucune procédure de récupération n'a été ajoutée** : conformément à vos règles, pas de restauration automatique. Il faut décider d'une procédure de récupération manuelle (audit puis choix explicite du joueur). Point ouvert.
- Pour continuer : remplacer le kit par C251. Même APWorld, donc pas besoin de regénérer la seed.

## Autres observations (pas des défauts Nuz')

- Pendant une pause de BizHawk (menus), le client AP affiche `Lost connection to BizHawk: Connection timed out`, puis se reconnecte seul. C'est le comportement standard AP/BizHawk.
- Lors d'un test automatisé, une première demande de fermeture de BizHawk est restée sans effet ; la seconde a fermé normalement (code 0). À surveiller.

## Outils ajoutés pour la reprise

- `restore_c250_windows.py` : restauration complète de l'historique **sans Linux** (zstd via Python 3.14 ; zlib classique via Python 3.10, car zlib-ng de 3.14 change les octets DEFLATE). Résultat : 33 968 fichiers et 33 967 contrôles d'inventaire, identiques à votre restauration. Seule différence Windows : un fichier ne différant que par la casse, suffixé `.__casedup1`.
- Clang 19.1.7 Windows reproduit à l'octet près `candidate_autosave_c228.bin`.
- `run_tests.py` / `run_lua_win.py` : vos bancs sous Windows, avec la `lua54.dll` de BizHawk.
- Branche `diag/save-bridge` : journal opt-in des décisions du pont (`NUZ_DIAG_LOG`). Outil de diagnostic, à ne jamais distribuer.

## Bugs constatés en jeu le 14 décembre — C259, C260

**Touches et manette BizHawk perdues à chaque nouvelle partie (C259).** Chaque ROM a son propre profil BizHawk ; une nouvelle seed partait de la configuration de BizHawk et perdait les réglages faits pendant une autre partie. Le lanceur garde maintenant entrées, raccourcis et son dans `nuz_profiles/bizhawk_prefs.json`, appliqués à chaque partie et enregistrés à la fermeture de BizHawk. La première fois, ils sont repris de la partie la plus récente qui avait des réglages personnalisés. Test : `tests/test_shared_prefs.py`.

**Tracker : « Équipe par ancienneté » vide dans une nouvelle partie (C260).** Avec Team Turn-Over, le panneau restait sur « En attente des données » tant que la partie n'avait pas été reprise par CONTINUER. Le client n'envoyait l'équipe que si le statut de sauvegarde du jeu (`0x030052f0`) valait 1 ; il vaut 0 dans une nouvelle partie, même après une sauvegarde, et ne passe à 1 qu'au chargement d'une sauvegarde au démarrage. Le niveau limite et l'objectif de zone n'étaient pas concernés. Correctif : `candidate_tracker_heartbeat.py` accepte 0 et 1 ; la valeur lue sert de garde à l'échantillon (aucun changement en cours de lecture), les autres statuts restent refusés. Lecture seule, aucune incidence sur le jeu ni les sauvegardes. Vérifié en jeu (nouvelle partie, PopTracker affiche l'équipe et « Le plus ancien ») ; test `tests/test_tracker_heartbeat.py` (échoue sur C259, passe sur C260).

**Progression perdue côté serveur en solo (C261).** En solo, le lanceur fermait le serveur local caché en le tuant : le serveur ne sauvegardait que périodiquement, donc les checks et objets envoyés depuis sa dernière sauvegarde étaient perdus (constaté par le nouveau test de reprise : aucun fichier `.apsave` après une courte partie). Le serveur reçoit maintenant la commande `/exit`, qui sauvegarde avant de quitter. Ajouté en même temps : « Reprendre une partie » (parties récentes, serveur local relancé sur la même partie) et les liens de salle archipelago.gg, qui réveillent une salle endormie et retrouvent son nouveau port. Tests : `tests/test_resume.py`, `tools/ingame/run_play.py --flow resume|room`. Vérifié sur le vrai archipelago.gg : partie de test envoyée, rejointe par le lien de la salle, salle endormie (serveur arrêté par `/exit` du propriétaire), puis « Reprendre » l'a réveillée et le client s'est reconnecté.

**Parties mélangées avec d'autres jeux (C264).** Héberger avec des YAML d'autres jeux fonctionne si leurs mondes sont installés (testé avec Hollow Knight). Deux corrections : la fenêtre de la salle ne plante plus quand aucun joueur n'est un joueur Nuz' ; quand les autres jeux sont trop petits pour accueillir les Pokémon d'un joueur Nuz' (règle par défaut « Objets non locaux » en partie à plusieurs, ex. ChecksFinder et ses 25 emplacements pour 43 Pokémon), le lanceur l'explique clairement au lieu d'afficher l'erreur brute. Test : `tests/test_presets.py`.

**Tout dans une fenêtre (C265, à tester).** Nouvelle case « Tout dans une fenêtre » dans le lanceur, d'après Nuz' Studio de Piway : le jeu, le tracker, le client Archipelago et la console Lua réunis dans une seule fenêtre. Chaque programme garde sa propre fenêtre (sans bord, posée sur sa zone), pour que BizHawk reçoive toujours le clavier. « Détacher les fenêtres » ou la fermeture de la fenêtre commune rendent les fenêtres séparées sans arrêter la partie. Vérifié : 17 tests avec des programmes de substitution et une vraie partie jusqu'à Jadielle. Clavier et manette confirmés par un joueur. C266 : le tracker était coupé dans la fenêtre commune (PopTracker ne réduit pas sa disposition à deux colonnes). Les packs FR/EN ont maintenant une disposition verticale (objets au-dessus, carte en dessous), choisie automatiquement par PopTracker quand sa fenêtre est haute et étroite, et la zone du tracker garde sa largeur.

**Disposition Atlas (C267, à tester).** Avec « Tout dans une fenêtre », la nouvelle case « Panneaux de tracker autour du jeu (Atlas) » (cochée par défaut) reprend la disposition Atlas de Nuz' Studio : à gauche la carte qui suit le joueur, la carte de Kanto et les destinations de Vol ; au centre le jeu ; à droite l'équipe, l'objectif de zone et les objets. Le tracker complet, le client et la console Lua sont dans le tiroir du bas. Elle utilise notre version de PopTracker (0.36.0 + un petit correctif qui ouvre un panneau par disposition du pack, tous sur le même tracker), fournie dans l'apworld avec son correctif (licence GPL). Sans elle, la fenêtre commune reprend la disposition classique.

**Historique des objets (C268).** Sous la colonne de droite de la disposition Atlas, un panneau « Historique des objets » montre qui a envoyé quel objet à qui, comme le client texte d'Archipelago (couleurs : vous, les autres joueurs, les objets, les lieux ; case « Seulement les miens »). Il lit le journal du client Archipelago, sans connexion supplémentaire au serveur.

**Version de BizHawk (C271).** La protection des sauvegardes n'accepte que BizHawk 2.11.1. Le lanceur vérifie maintenant la version : si BizHawk manque ou n'est pas en 2.11.1, il propose d'installer la version officielle 2.11.1 pour Nuz' (98 Mo, vérifiée ; le BizHawk du joueur n'est pas touché, ses touches et sa manette sont reprises) ou de choisir un autre dossier. Avec un Archipelago plus récent que la 0.6.8, une ligne orange prévient que Nuz' a été testé avec la 0.6.8.

**Une seule case (C270).** Le lanceur n'a plus qu'une case, « Tout dans une fenêtre (Atlas) », cochée par défaut. La décocher redonne les fenêtres séparées.

**Pokémon reçus bloqués avec la Rotation d'équipe (C272).** Bêta du 15/12 à trois joueurs : les objets envoyés par les autres joueurs n'arrivaient jamais (Pokémon, puis tout ce qui suivait) ; le client affichait « delivery suspended (journal-unavailable) ». Depuis C252, l'avis en jeu s'affiche pour chaque Pokémon reçu, mais le journal de réception de la Rotation d'équipe vérifiait encore l'ancienne règle et refusait donc les Pokémon trouvés par un autre joueur. Corrigé : la file reprend dès la mise à jour, sans rien perdre (les objets en attente arrivent dans l'ordre). Les objets envoyés par le serveur lui-même (`/send`, inventaire de départ) sont aussi acceptés. Le niveau limite du tracker ne disparaît plus pendant les combats.

**Retours de la bêta du 15/12 (C273).** Atlas : la ligne « Niveau limite + Équipe par ancienneté » était trop large pour la colonne de droite, le 6e Pokémon était coupé ; elle est plus compacte (Pokémon un peu plus petits, titre « Niveau limite »). Atlas : survoler un objet affiche maintenant son nom dans une bulle (la fenêtre classique l'écrit dans sa barre d'outils, que les panneaux de l'Atlas n'ont pas). Normal, pas un bug : pas d'objectif de zone à Argenta, Safrania et Lavanville (aucun Pokémon sauvage, donc pas de check, règle C53) ; l'expérience « Gen VIII » donne 100 % aux Pokémon qui n'ont pas combattu seulement quand le Multi Exp est obtenu (objet du multiworld) et activé depuis le sac ; les Pokémon offerts (Lokhlass, Magicarpe…) suivent l'option « Cadeaux, fossiles et autres rencontres », Vanilla par défaut.

**Multi Exp et Pokémon offerts (C274, décision du propriétaire).** Le Multi Exp n'est plus mélangé : chaque joueur l'a dans son sac dès le départ, l'active ou le désactive depuis le sac et choisit la distribution (Gen III, VI ou VIII) dans les options du jeu ; l'assistant du Prof. Chen de la Route 15 donne un autre objet à la place. Les Pokémon offerts (Lokhlass, Magicarpe, fossiles…) sont maintenant aléatoires par défaut (stats proches). Les CT et les maîtres des capacités sont réutilisables par défaut (C275).

## Références

| | SHA-256 |
|---|---|
| `connector/nuz_flush.lua` (C251) | `6da6b0a825a45bd5641cbf340cb97676326f460470ebe58ac59e00ac40cd9e54` |
| `connector/connector_c127.lua` (C251) | `7a3d968ad5e7e33d0042c9dceda41b95b9685571f68a24d28f1e5a940a09aa22` |
| `save_worker.py` (C251) | `73122a6fff357428395f19582c46fee4b6837d61a648e565dba2321c24c8f29d` |
| `Nuz_Beta1_C251.zip` | `6b1d6a95ede4f0f519880f782e0a5e312687b000ec167feb77883aba1b0fa4a4` |

Commits : `989e395` (Windows), `edfe635` (octet 9), fusion `e19c914`.
