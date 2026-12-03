# Bornes à la souris et envoi vers les stems — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ajuster les bornes des samples directement dans les rectangles et envoyer un sample rendu au séparateur de stems.

**Architecture:** Les deux éditeurs de bornes passent par `SampleState` ; la vue des rectangles traduit le geste en millisecondes. Le menu d’envoi réutilise le moteur d’export, puis l’interface lance le processus externe.

**Tech Stack:** Python 3.12, PySide6, pyqtgraph, SoundFile, pytest.

**Spec:** [Bornes à la souris et envoi au séparateur](../specs/2026-11-27-sample-edges-and-stems-design.md).

## Global Constraints

- Python 3.12, aucun Qt dans `core/` ; audio source en lecture seule.
- Deux étapes indépendantes, dans l’ordre ci-dessous. Après chacune : tests, commit local en français, compte rendu et arrêt jusqu’à validation. Aucun push.
- Tests avec audio synthétique et dossiers isolés ; pas d’installation réelle ni de lancement du séparateur réel.
- Aucun calage sur la mesure ou un zéro du signal ; si le besoin se présente, consigner la question dans `docs/DECISIONS.md`.
- Aucune dépendance ni aucun code du séparateur n’est ajouté.

## Review Focus

1. Un bord pressé avec un décalage déjà saisi ne saute pas ; un changement de rangée en cours de glisser ne change pas le sample ciblé (tâche 1).
2. Un rectangle très étroit reste éditable : côté visible le plus proche, milieu exact départagé vers la gauche ; un bord hors champ ne crée pas de poignée au bord de la vue (tâche 1).
3. Un changement de piste ou une redécoupe supprime la cible du geste ; le relâchement n’agit pas sur les nouveaux résultats (tâche 1).
4. Le menu peut rendre le contrôle pendant le choix du dossier : revérifier la cible avant d’écrire et ne pas utiliser la nouvelle piste par erreur (tâche 2).
5. Un export réussi mais un lancement refusé laisse un WAV lisible ; refaire l’action ne l’écrase pas (tâche 2).

### Task 1: Ajuster les deux bords depuis les rectangles

**Files:**
- Modifier `src/chopper/gui/sample_lanes.py` (geste, curseur, conversion temps/pixels) et `src/chopper/gui/sample_state.py` (édition bornée et préécoute au relâchement).
- Tester dans `tests/test_sample_lanes.py`, `tests/test_sample_state.py`, `tests/test_main_window.py` ; mettre à jour `README.md`.

**Interfaces:**
- Réutiliser `SampleState.set_boundary_offset(item_id: int, boundary: Literal["start", "end"], offset_ms: int) -> bool` et `adjust_candidate_bounds(...)`. La saisie numérique conserve son refus des entrées invalides.
- Ajouter `SampleState.drag_boundary_to(item_id: int, boundary: Literal["start", "end"], offset_ms: int) -> bool` : `False` si la cible n’existe plus ; sinon appliquer le décalage demandé, ramené à la limite valide si nécessaire, par le même état et la même validation que la saisie numérique.
- Utiliser `SampleState.navigate(item_id)` à la fin d’un ajustement effectif ; demander la lecture ensuite seulement si `auto_play` est vrai. La navigation normale et la lecture du sample actif restent réutilisables.

- [x] **Écrire les tests Qt et d’état, puis constater le rouge.** Déclencher de vrais événements dans la vue avec la piste synthétique et un axe de temps connu.
  - `test_edges_update_table_during_drag_and_preview_on_release` : paramétrer bord et préécoute. Depuis `+20 ms`, déplacer de `+100 ms` ; avant relâchement, la cellule et l’état valent `120`, l’autre borne et les marques n’ont pas changé et aucune demande de lecture n’est partie. Au relâchement, `active_id == item_id` et le nombre de demandes est `int(auto_play)`, avec les bornes ajustées.
  - `test_mouse_boundary_limits_reuse_table_validation` : sur 2 s à 1 000 Hz, avec un extrait de 0,5 à 1,5 s, début demandé à `-900 ms` → `-500`, fin demandée à `+900 ms` → `+500`. Déplacer ensuite la fin au-delà du début → fin au moins une trame après celui-ci. Revenir à un décalage valide ; vérifier aussi que le tableau refuse la valeur hors piste et qu’une vitesse déjà réglée est conservée.
  - `test_edge_drag_escape_and_stale_target` : après un déplacement réel, **Échap** restaure la valeur de départ et le relâchement ne joue rien ; remplacer les résultats en cours d’un autre geste laisse leurs décalages à zéro. Inclure le changement de rangée pendant le glisser.
  - `test_edge_hover_narrow_rectangles_and_navigation` : vérifier `SizeHorCursor` sur les deux bords visibles, le choix du côté pour un rectangle étroit, la sortie de survol et l’absence de bord fictif au zoom. Vérifier qu’un clic sans mouvement conserve le comportement de sélection, que le bouton du milieu déplace l’axe sans éditer et que la molette zoome sans éditer.

  Exécuter `QT_QPA_PLATFORM=offscreen uv run --no-sync pytest -q tests/test_sample_lanes.py tests/test_sample_state.py tests/test_main_window.py -k 'edges_update or mouse_boundary or edge_drag or edge_hover'`. Attendu : échecs sur l’absence du geste et de l’édition bornée.

- [x] **Implémenter le geste.** Capturer l’identifiant, le côté, le décalage initial et la position temporelle au pressé ; convertir le déplacement depuis ce point avec la transformation de l’axe partagé, puis arrondir en millisecondes. Ne pas refaire le ciblage pendant le geste. Dans `SampleState`, réutiliser la validation existante : si la valeur demandée est invalide, rechercher par dichotomie le dernier décalage entier valide entre la valeur courante et la demande ; appliquer une seule mise à jour. Annuler avec Échap sans lecture ; ne pas jouer à la suite d’un geste terminé sur la valeur initiale. Un clic sans mouvement conserve le parcours actuel.
- [x] **Mettre à jour le README.** Documenter les bords déplaçables, les valeurs communes avec le tableau, Échap et la préécoute au relâchement.
- [x] **Vérifier et livrer localement.** Relancer le ciblage, puis `QT_QPA_PLATFORM=offscreen uv run --no-sync pytest -q` avec XDG isolé. Attendu : aucun échec, y compris navigation et sélection existantes. Exécuter `git diff --check` et committer avec les hooks : `Permet d’ajuster les bornes d’un sample à la souris`. Rendre compte et s’arrêter.

#### Retouche de l’étape 1 : crans de 5 ms avec Maj

Modifier `src/chopper/gui/sample_lanes.py` et `README.md`. Tester les gestes
dans `tests/test_sample_lanes.py`. `SampleState.drag_boundary_to(...)` reste
le seul chemin de validation et d’application pendant le geste.

- [x] **Écrire la régression.** Dans `test_shift_edge_drag_uses_fixed_steps_at_any_zoom`, paramétrer deux zooms, les deux bords et les deux directions. Depuis un décalage de `+17 ms`, envoyer un mouvement de `3`, `4` puis `8` pixels dans la direction testée : attendre `17`, `17 ± 5`, puis `17 ± 10 ms`. Relâcher Maj après le pressé et vérifier les mêmes crans ; l’autre borne ne bouge pas. Vérifier qu’aucune lecture ne part pendant le geste et qu’au relâchement le sample ajusté devient actif et joue une fois si la préécoute est activée. Dans `test_shift_edge_drag_can_reach_track_boundary_and_cancel`, partir à `+2 ms` d’un début de sample situé à `0`, déplacer de `-4` pixels : attendre `0 ms`, puis `+2 ms` après Échap et aucune lecture.
- [x] **Constater le rouge.** `QT_QPA_PLATFORM=offscreen uv run --no-sync pytest -q tests/test_sample_lanes.py -k shift_edge_drag`. Attendu : le déplacement suit encore l’axe du temps au lieu des crans.
- [x] **Appliquer le mode précis au geste.** Dans `SampleLanesView.mousePressEvent`, capturer le mode Maj et l’abscisse de départ en pixels logiques. Dans `_move_boundary(self, point: QPointF) -> None`, en mode précis, ajouter `5 × trunc((x - x_initial) / 4)` au décalage initial. Conserver le calcul existant sans Maj, la validation commune et le traitement d’Échap et du relâchement. Aucun rendu audio pendant le déplacement.
- [x] **Documenter le raccourci.** Dans le README, préciser que Maj doit être maintenue au début et qu’un cran vaut 5 ms, quel que soit le zoom.
- [x] **Vérifier et livrer localement.** Relancer les tests de la retouche, les régressions du glisser normal et du zoom, puis `QT_QPA_PLATFORM=offscreen uv run --no-sync pytest -q` avec XDG isolé. Attendu : aucun échec. Vérifier `git diff --check`, committer avec les hooks (`Affine le réglage des bornes avec Maj`), puis rendre compte et s’arrêter avant l’étape 2.

### Task 2: Envoyer un sample au séparateur de stems

**Files:**
- Modifier `src/chopper/gui/candidates_panel.py`, `src/chopper/gui/sample_lanes.py` (menus) et `src/chopper/gui/main_window.py` (export, résolution du programme et lancement).
- Tester dans `tests/test_main_window.py` et `tests/test_sample_drag.py` ; documenter le menu dans `README.md`.

**Interfaces:**
- Ajouter `sample_stem_requested = Signal(int)` aux vues et relayer le signal du tableau dans `CandidatesPanel`. Connecter `MainWindow._on_sample_stem_requested(self, item_id: int) -> None`.
- Réutiliser `_ensure_export_directory() -> Path | None` et `export_batch(..., destination=directory / "stems", file_format="wav")`, qui utilise le WAV PCM 24 bits par défaut. Réutiliser la protection de l’exporteur contre les collisions.
- Conserver `start_file_drag(source: QWidget, path: Path) -> Qt.DropAction` ; vérifier le transfert jusqu’à la lecture du WAV correspondant au sample de la poignée.

- [x] **Écrire les tests, puis constater le rouge.**
  - `test_stem_context_menu_targets_clicked_sample` : paramétrer tableau et rectangle ; le menu envoie l’identité sous le clic sans modifier sample actif ni marques. Un menu annulé, une cible remplacée pendant le choix du dossier ou un dossier non choisi n’écrit rien et ne lance rien.
  - `test_send_stem_writes_permanent_24_bit_wav_and_starts_detached` : avec préférence FLAC, dossier avec espaces, bornes et BPM modifiés, vérifier `format == "WAV"`, `subtype == "PCM_24"` et les trames, canaux et fréquence du rendu partagé à la quantification près. Vérifier les arguments exacts `["--file", str(wav.resolve())]` et que le WAV est déjà lisible à l’appel du lanceur. Deux envois produisent deux fichiers ; le premier ne change pas.
  - `test_send_stem_reports_each_failure` : simuler commande introuvable, WAV supprimé après écriture, lanceur refusant de démarrer et échec d’export ; vérifier le message distinct et le nombre d’appels au lanceur (`0`, `0`, `1`, `0`). Le fichier est conservé lorsqu’il existe encore.
  - `test_handle_drag_transfers_readable_local_wav` : compléter le test MIME existant par un départ depuis la poignée ⠿ ; intercepter le `QDrag` natif juste avant `exec`. Vérifier `text/uri-list`, une seule URL locale, `Path(url.toLocalFile()) == wav.resolve()` avec espaces, copie autorisée seule et WAV ouvrable, encore présent après le geste. Ce test de régression peut réussir dès le départ.

  Exécuter `QT_QPA_PLATFORM=offscreen uv run --no-sync pytest -q tests/test_main_window.py tests/test_sample_drag.py -k 'stem or handle_drag'`. Attendu : échecs du menu et de l’envoi ; les contrôles du glisser-déposer existants restent verts.

- [x] **Implémenter l’action.** Appliquer la garde existante de l’édition, revérifier la cible après le dialogue, puis exporter le candidat courant. Signaler l’échec d’export et s’arrêter si aucun WAV valide n’a été produit. Chercher `separateur-de-stems-ui` via `shutil.which`, vérifier l’existence du WAV et transmettre son chemin absolu en un seul argument après `--file`. Utiliser `QProcess.startDetached` sans shell et vérifier son résultat ; si le WAV a disparu, le signaler distinctement. Ne pas supprimer le fichier en cas d’échec.
- [x] **Documenter et vérifier.** Mentionner la commande requise dans le `PATH` et la conservation du WAV dans `stems/`. Relancer les tests ciblés, puis `QT_QPA_PLATFORM=offscreen uv run --no-sync pytest -q` avec XDG isolé. Attendu : aucun échec, dont le contrôle du dépôt natif. Exécuter `git diff --check` et committer avec les hooks : `Ajoute l’envoi d’un sample vers le séparateur de stems`. Rendre compte et s’arrêter.

La revue des deux étapes a ajouté quatre tests de régression du glisser :
priorité d’Échap sur le raccourci global, choix du bord entre deux rectangles
contigus, zoom sans changement de borne tant que la souris ne bouge pas, et
annulation si la vue perd la capture de la souris.
