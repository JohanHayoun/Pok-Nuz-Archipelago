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

## Validation

**Bancs automatiques (Windows) : 150/150.**

| Banc | Résultat |
|---|---|
| Installation/protection (`test_distribution.py`) | 11/11 |
| Sauvegarde/reprise (`test_c241.py`) | 42/42 |
| Lua sur 4 ROM réelles (`test_real_rom.lua`) — ROM régénérées sous Windows, **SHA identiques** à `rom_identity.json` C242 | 43/43 |
| Pont simulé (`test_bridge_c243.lua`) — le mock offre désormais aussi `GetEnumerator`, comme la vraie `FormCollection` | 27/27 |
| **Nouveau** : identité octet 9, Python | 5/5 |
| **Nouveau** : identité octet 9, Lua | 6/6 |
| **Nouveau** : régression génération, 16 jeux d'options (0/16 sur C250) | 16/16 |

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

## Références

| | SHA-256 |
|---|---|
| `connector/nuz_flush.lua` (C251) | `6da6b0a825a45bd5641cbf340cb97676326f460470ebe58ac59e00ac40cd9e54` |
| `connector/connector_c127.lua` (C251) | `7a3d968ad5e7e33d0042c9dceda41b95b9685571f68a24d28f1e5a940a09aa22` |
| `save_worker.py` (C251) | `73122a6fff357428395f19582c46fee4b6837d61a648e565dba2321c24c8f29d` |
| `Nuz_Beta1_C251.zip` | `6b1d6a95ede4f0f519880f782e0a5e312687b000ec167feb77883aba1b0fa4a4` |

Commits : `989e395` (Windows), `edfe635` (octet 9), fusion `e19c914`.
