# Audit: Aktueller Stand von miniworlds (29.11.2026)

## 1. Rahmen und Methodik

- **Lokaler Stand:** `main` @ `a3c5005` (28.11.2026), Working Tree sauber.
  **Achtung: lokal 5 Commits hinter `origin/main`** (`494fe5e`, `d7cba36`,
  `7794e24`, `c06decf`, `41cb2eb`). Upstream enthält u. a. Pyodide 3.14
  (`v314.0.8`) mit Browser-Physik und eine überarbeitete GitHub-Startseite.
  Alle Aussagen unten beziehen sich auf den lokalen Stand, wo nötig mit Hinweis
  auf `origin/main`.
- **Version:** `source/pyproject.toml:7` = `4.4.0.18`, jüngster Tag
  `v4.4.0.18` (21.11.), Changelog-Spitze `4.4.0.19` (seit `8fb2ee3` bzw. auf
  `origin/main` auch Pyodide-314-Eintrag). Der Versatz ist laut
  `audit/CHANGESET_AUDIT_WEB_FULLSCREEN.md:82-84` bewusst: Der Bump erfolgt im
  separaten Release-Commit — für `deploy.release --revision` ist das aber ein
  Kollisionsrisiko (siehe 3.2).
- **Validierung:** Weder Docker noch venv noch `pygame` sind in dieser Umgebung
  vorhanden. `invoke tests.*`, `invoke build.docs` und echte Import-/Renderläufe
  konnten **nicht** ausgeführt werden. Alle Befunde sind statisch belegt; eine
  Aussage über Laufzeitverhalten ist damit nicht verbunden. Als leichter
  Ersatzcheck lief `python3 -m compileall` über Engine und Tests erfolgreich
  (nur Syntaxebene). Zwei vorhandene Changeset-Audits dokumentieren frühere
  vollständige Läufe (1.244 Docker-Tests, 23–31 Pyodide-Tests).
- **Hinweis:** `audit/` ist in `.gitignore` eingetragen; die beiden
  vorhandenen Audit-Dateien sind allerdings getrackt, dieser Bericht ist ein
  lokales Arbeitsdokument.

## 2. Gesamtbild / Positivbefunde

- Sehr aktive, fachlich tiefe Entwicklung: HexWorld/Kamera, IDE-Tools
  (`api_index`, `code_hints`, `class_model`, `ScenarioHost`), ActorPool,
  Pyodide-Performance, Fullscreen-Fix, jetzt Browser-Physik auf `origin/main`.
- Starke Testbasis: 99 Unit-Dateien (~1.434 Testfunktionen), 125
  Visuelltest-Dateien (~249 Tests, 307 References), Pyodide-Browser-Suite
  (~29–31 Tests) plus Performance-Budget-Gate, 20 Performance-Profile.
- Zwei Changeset-Audits mit Reproduktion, Fix und Verifikation — vorbildliche
  Dokumentation schwieriger Regressionen.
- Klare Grenzen zwischen Engine, Editor und Classroom-Backend, saubere
  zweisprachige Dokumentation mit aktivem Übersetzungs-Gate.
- **Kein** `TODO`/`FIXME`/`HACK` im Engine-Quellcode (`grep` über 160 `.py`-Dateien).
- `source/miniworlds/__init__.py:1-58` importiert 47 Namen, `__all__` (`:60-123`)
  enthält exakt dieselben — aktuell also konsistent. Echte Importzyklen werden
  über `TYPE_CHECKING`/lokale Importe vermieden; längste Funktionen sind 124
  Zeilen (`tools/code_hints.py:140`).

## 3. Befunde

### 3.1 Kritisch

**K1 — Release- und Testpfade sind im aktuellen Checkout blockiert.**
Alle 6 Submodule unter `libraries/` sind nicht initialisiert (`git submodule
status` zeigt überall `-`, Verzeichnisse leer, `.git/modules` fehlt).
`deploy.release`/`deploy.push` rufen `_current_branch()` auf das leere
`libraries/physics` auf (`tasks.py:625`, `:720`) und brechen ab; `build.physics`
(`:1233`), `env.check` (`:1181`), `tests.physics` (`:814`) und die Docker-Mounts
(`:160-167`) sind wirkungslos. `pytest.ini:4`, `conftest.py:12-14` erwarten
`physics/` im Root — real ist es `libraries/physics/`, erzeugt wird der Pfad nur
per Docker-Mount. **Erster Schritt: `git pull --ff-only` und
`git submodule update --init --recursive`.**

**K2 — Release ist nicht atomar; Branch-Rückstand wird nicht geprüft.**
`_ensure_clean_repo` (`tasks.py:307-310`) prüft nur uncommittete Änderungen,
nicht den Abgleich mit `origin` — lokal ist `main` 5 Commits hinterher.
`deploy_release` pusht zuerst Tags (`:695-696`), erzeugt dann das GitHub
Release (`:697`) und erst danach die Branches (`:698`). Bei Non-Fast-Forward
bleibt ein veröffentlichtes Tag/Release ohne den zugehörigen Branch-Zustand.
`gh` wird erst nach dem Tag-Push benötigt (`:360-370`); `deploy.push --tags`
schiebt außerdem *alle* lokalen Tags in beiden Repos (`:704`, `:355-357`).
Dry-Run zeigt Blocker, bricht aber nicht ab (`:650-666`).

**K3 — Visuelle Tests können still „grün“ werden.**
`test/visualtests/screenshot_tester.py:116-118` erzeugt bei fehlender Referenz
ein Bild aus dem laufenden Test selbst und vergleicht dagegen (`:120-132`).
Es gibt keinen CI-Check auf Baseline-Vollständigkeit;
`MINIWORLDS_GENERATE_BASELINES=1` (`:21-22`) kann neue Baselines unkontrolliert
schreiben. Gleichzeitig sind 757 generierte Debug-PNGs (~28 MB) in
`test/visualtests/outputfiles/` versioniert, obwohl die echten Referenzen in
`testfiles/` liegen (307 Dateien, ~2,3 MB).

### 3.2 Hoch / mittel

**M1 — Version, Changelog und PyPI-Workflow driftieren.**
`source/CHANGELOG.md:1` = `4.4.0.19`, `pyproject.toml:7` = `4.4.0.18`;
ein `--revision`-Bump erzeugt `4.4.0.19` und kollidiert semantisch mit dem
bereits vorhandenen Eintrag. `publish_to-pypi.yml` triggert auf jedes `v*`
ohne Prüfung `Tag == pyproject-Version`, ohne Tests und ohne `twine check`;
verwendet `checkout@v3`/`setup-python@v4`, Python 3.12 (Doku-CI: 3.10,
Dockerfile: 3.12), Token-Secret statt Trusted Publishing und ungepinnte
`build`/`twine`. Changelog springt außerdem von `4.4.0.6` direkt auf `3.1.0.2`
bzw. `2.18.x`, obwohl Tags für `4.4.0.0/.1/.2/.4/.7` existieren.

**M2 — Übersetzungs-Gate greift zu kurz.**
`tasks.py:60-71` prüft nur 10 „Priority API“-Seiten; von 103 DE-Katalogen
haben viele hunderte leere `msgstr ""`/fuzzy Einträge (z. B.
`locales/de/.../api/world_hex.po` ~153, `libraries/turtle/turtle.po` ~115).
Drei Kataloge sind verwaist (`api/apperances_manager.po`, `api/backgrounds.po`,
`api/music.po`). CI führt nur `invoke docs.check` aus
(`deploy-docs.yml:39`), nicht `docs.l10n-check`, und vergleicht neu generierte
Kataloge nicht mit den committeten. `docs_l10n_check` (`tasks.py:1054-1141`)
läuft auf dem Host mit lokalem Sphinx und `git checkout -- locales` (`:1141`)
kann Änderungen verwerfen.

**M3 — Dokumentation widerspricht dem Code.**
`instructions.md:91-93` behauptet, der PyPI-Workflow veröffentliche Core und
`miniworlds-data` — real baut er nur `./source` (`publish_to-pypi.yml:26-35`).
`instructions.md:102-103` sagt `build`/`twine` seien nicht in den
Requirements — sie sind es (`requirements-dev.txt:6-7`). `instructions.md:137,151`
enthält den nicht existierenden Pfad `/home/sbl/code-git/miniworlds`.
`DEVELOP.md:119-120` nennt PyPI-Workflows im Physik-Repo, das hier nicht
vorhanden ist. `README.md:211` nennt `ScenarioHost` „available from 4.4.0.15“,
der Changelog führt ihn aber schon unter `4.4.0.14` (`CHANGELOG.md:22`).
`README.md:13` verspricht Python 3.10+, CI testet aber nur 3.12
(`tests.yml:28,56,84,112`), Doku-CI nur 3.10 (`deploy-docs.yml:23`).
`docs/source/conf.py:286` hat den Tippfehler `napoleon_google_dochstring`;
`:33` `copyright = '5, Andreas Siebel'` wirkt verstümmelt.

**M4 — CI ist monokulturell und ungehärtet.**
`tests.yml` baut viermal dasselbe Docker-Image ohne Cache (`:19-36`, `:47-64`,
`:75-92`, `:103-120`), keine Python-Matrix, kein `pytest-cov`, kein
`concurrency`, `timeout-minutes`, `permissions`, kein Artefakt-Upload bei
Visual-Fehlern. `markdown-lint.yml:5-21` prüft nur 5 von 84 Markdown-Seiten,
`npx -y markdownlint-cli2` (`:38`) ist ungepinnt. `deploy-docs.yml:30`
(`echo >> install miniworlds`) ist ein Relikt, `:29` pinnt `apeye==1.1.0`
nur in CI, `:15` `checkout@v3`, `:73` `rsync` ohne `--delete`, kein
`environment`-Schutz. Native Performance-Gates fehlen (`tasks.py:912-931`
vergleicht nur, bricht nie ab); Pyodide-Gate ist vorhanden.

**M5 — Editor-API ohne Dokumentation und Versionsvertrag.**
`ScenarioHost` (`source/miniworlds/tools/scenario_host.py:102`), `Scenario`,
`api_index`, `code_hints`, `class_model` sind die stabilen Schnittstellen für
`miniworlds-editor` (`README.md:205-213`), kommen aber in `docs/source` nicht
vor. Es gibt zwar solide Unit-Tests (`test/unittests/worlds/test_scenario_host.py`
mit 17 Tests, `test/unittests/tools/` für die Tools), aber keinen versionierten
Kompatibilitätsvertrag bzw. goldenen Output über Release-Grenzen hinweg, und
der Editor installiert gepinnte Versionen aus PyPI. `source/miniworlds/__init__.py:60-123`
baut `__all__` außerdem mit ~60 manuellen `append`-Aufrufen. Änderungen an
`cmd_*`-Kommandos oder Katalogformaten können den Editor dadurch still brechen.

**M6 — Reproduzierbarkeit und Repo-Hygiene.**
Runtime-Deps unpinned (`pyproject.toml:16-19`, `requirements-runtime.txt:1-2`,
`pymunk` in `requirements-dev.txt:3`), Docs dagegen hart gepinnt, kein
Lockfile. `setuptools>=61` im Build-System vs. `setuptools<81` in den
Dev-Requirements. `Dockerfile:17-18` installiert mehrfach und zieht die komplette
Dev-/Docs-/Thonny-Toolchain ins Testimage, `chmod -R 777 /app` (`:36`).
`prepare.sh:1,5-7,11` ist zsh-spezifisch, wird aber als `source prepare.sh`
dokumentiert. `.gitignore` hat kein `venv/`-Muster; `example.png` (133 KB) im
Root ist eine unklare getrackte Datei. `.gitattributes:1-6` nimmt per
`export-ignore` genau die Bilder aus GitHub-Release-Zips, auf die
`README.md:285-291` verweist. `examples_checkout` (`tasks.py:1245-1248`) läuft
innerhalb von `libraries/examples` statt vom Root und scheitert bei leerem
Verzeichnis.

### 3.3 Niedrig / Beobachtungen

- `test/generated/docs_examples/`: 84 generierte Fälle, aber 179 übersprungene
  Blöcke (`skipped_manifest.json`, überwiegend „depends on external names“);
  Generator/Prüfung läuft nicht in CI (`tasks.py:1157-1166`,
  `conftest.py:68-75`).
- `test/unittests/integration/test_examples_smoke.py:18-23` prüft nur 4
  Examples-Skripte; CI initialisiert nur `physics` und `examples`, nicht die
  anderen Submodule; `invoke tests.data` wird von keinem Workflow aufgerufen.
- 20 Profil-Skripte unter `test/performance/`, Ergebnisse teils von März 2026;
  kein Gate für native Regressionen.
- Importgraph ist bewusst sauber: echte Modulzyklen werden über `TYPE_CHECKING`
  und lokale Importe vermieden (z. B. `actors/actor_appearance_facade.py:14`,
  `world.py:11-35`). Eine naive AST-Analyse, die lokale Importe mitzählt,
  meldet zwar mehrere Scheinzyklen — das ist ein Artefakt der Analyse, kein
  Befund.
- Duplizierte Validierungslogik: sechs `_ensure_*`-Helfer (`bool`, `int`,
  `real`, `position_tuple`, `rect_like`, `color_like`) existieren sowohl in
  `actors/actor.py` als auch in `worlds/world.py` (je 10 bzw. 12 Helfer).
  `Actor` nutzt bereits zehn Fassaden (`*facade.py`), die Dateigröße besteht
  also weniger aus fehlender Modularisierung als aus der breiten API plus
  Lernmodus-Prüfungen.
- `source/miniworlds/resources/` enthält 7 `.xcf` und 2 `.pptx`, die nicht in
  Wheel/SDist landen (`MANIFEST.in:1`, `pyproject.toml:37`) — für das Paket
  korrekt, aber Quelldateien bleiben nur im Repo.
- `source/build/`, `source/miniworlds.egg-info/`, `.mo`-Dateien und
  `__pycache__` sind generiert, aber **nicht** eingecheckt (positiv);
  die Egg-Info ist stale (`Version: 4.4.0.18`).

### 3.4 Engine-spezifische Befunde

**E1 — `api_index` übersieht Klassen-/Statikmethoden.** `tools/api_index.py:113`
verwendet `inspect.isfunction`, daher fehlen in Autovervollständigung und
Referenz `Actor.create_on_world` (`actors/actor.py:329`), `Actor.from_topleft`
(`:505`), `Actor.from_center` (`:525`) und `World.distance_to`
(`worlds/world.py:1166`). `_signature()` (`:43-58`) entfernt grundsätzlich den
ersten Parameter — bei statischen Methoden falsch. Dazu kollidiert `find_nearest`
mit zwei völlig verschiedenen Signaturen (`world.py:98-104` vs.
`hex_world.py:882-920`) im selben Katalog. Für IDE-Nutzung ein konkreter,
nachweislicher Fehler.

**E2 — Globale Zustände und Caches mit unklarer Lebensdauer.**
`base/app.py:46-56` hält Klassenvariablen parallel zu `base/app_state.py:13-19`
und `app_state_bridge.py:14` (manuell gespiegelte `_FIELDS`); es gibt zwei
Weltenlisten (`AppState.running_worlds` und `WorldsManager.worlds`) und zwei
App-Referenzen pro World, von denen `world_base.py:43-44,67-68` (`_app`) nie
gelesen wird. `base/runtime_host.py:3-5` nutzt ein modulglobales `_host`
ohne Lock; `API_VERSION = 1` ist ein externer Vertrag für das Thonny-Plugin.
`appearances/managers/image_manager.py:22,47-62` hält einen unbegrenzten
prozessweiten Bildcache, den `App.reset()` (`base/app.py:93-106`) nicht leert —
bei IDE-Restarts bleiben Surface-Referenzen erhalten.

**E3 — Große Kernklassen trotz Fassaden.** `Actor` = 2.327 Zeilen/194 Methoden
(davon 55 dünne Delegationen), `World` = 1.165/90 (20 Wrapper), `Appearance` =
894/106 (57 Property-Wrapper), `HexWorld` = 1.006/41. Die Fassaden sind
angelegt, aber nicht konsequent durchgezogen. Die doppelten `_ensure_*`-Ketten
delegieren zwar an `base/api_validation.py`, werden aber zweimal gepflegt.
Zusätzlich: sechs gleichlautende Maus-Forwarder in
`worlds/manager/event_handler.py:100-201,411-443` ohne weitere Aufrufer sowie
doppelte Importe in vier Dateien.

**E4 — Windows-Pfadvergleich in der IDE-Brücke.** `tools/scenario_host.py:139-147`
vergleicht Modulpfade mit `startswith(root + "/")`, während die Engine sonst
über `PlatformAdapter.relative_to_absolute_path()` normalisiert
(`base/platform.py:270-271`). Unter Windows können projektige Module unsichtbar
bleiben und `cmd_classes`/`cmd_place` scheitern.

**E5 — Performance teils opt-in, teils gemessen.** `SurfaceCache.transform()`
(`appearances/managers/surface_cache.py:26-35`) hasht bei jedem Schritt die
komplette RGBA-Surface mit SHA-256; `TransformationsManager` leert bei Dirty
sowohl Pipeline- als auch Rotations-Cache (`transformations_manager.py:74-79,
90-102,171-186`). Die historischen Ergebnisse
(`test/performance/results/index.md`) weisen Regressionen bei
„actor logic collisions“ (+37,66 ms), „actor logic filters“ (+30,79 ms) und
„camera culling“ (+7,68 ms) aus; die Nachverfolgung warnt aber selbst, dass
Wall-Time-Werte verrauscht sind (die reproduzierbare Zahl ist die
Repaint-Reduktion 384 → 158).

**E6 — Kleinere Code-Hygiene.** `transformations_manager.py:241-247`:
`@staticmethod crop_image(self, ...)` nutzt `self` und hat keinen Aufrufer;
`position_manager.py:617`: Annotation `value: [float, str]` ist ein Listenliteral
statt eines Typs (bei `py.typed` ein Fehler); `event_registry.py:44-49,113-118`
speichert Handler in `set` → undefinierte Auslieferungsreihenfolge;
`app.py:55,127-143`: `atexit`-Hook wird bei `reset()` nicht zurückgesetzt;
`class_model.py:16,78-80` kennt nur `act`/`on_*` als Hooks;
`code_hints.py:167-169` nutzt `dir(miniworlds)` statt `__all__` für Star-Imports.

## 4. Weiterentwicklungsideen (priorisiert)

### Jetzt (Tage)

1. **Checkout wiederherstellen:** `git pull --ff-only`,
   `git submodule update --init --recursive`, `venv` anlegen, `invoke env.check`.
   Ohne das sind Release-Tasks und lokale Tests nicht ausführbar.
2. **Release atomar machen:** Preflight `HEAD == origin/main`, Submodule
   geprüft, Branch vor Tag pushen, `gh` vor dem Push prüfen, Rollback für
   Commit/Tag/Push-Fehler, `deploy.push --tags` auf Release-Tags begrenzen.
3. **Version/Changelog als Single Source of Truth:** Changelog-Drift auflösen
   (`4.4.0.19` vs. `4.4.0.18`), Tag↔Version↔Changelog im Publish-Workflow
   validieren, `twine check`, Trusted Publishing/OIDC.
4. **Visuelle False-Greens schließen:** Fehlende Referenz = Fehler, keine
   Self-Comparison; `outputfiles/` aus Git entfernen und ignorieren;
   Diff-PNGs als CI-Artefakte; Baseline-Vollständigkeitscheck.
5. **Artefakte/Doku aufräumen:** `example.png` klären, `venv/` ignorieren,
   `deploy-docs.yml:30` entfernen, `instructions.md` und `DEVELOP.md` auf
   reale Pfade/Automatisierung korrigieren, `examples.checkout` vom Root
   aufrufen.

### Als Nächstes (Wochen)

6. **CI modernisieren:** Python-Matrix 3.10/3.11/3.12, `setup-python@v5/v6`,
   pip-/Docker-Layer-Cache, `concurrency`, `timeout-minutes`, least-privilege
   `permissions`, reusable Workflow statt vier identischer Jobs, Coverage
   (`pytest-cov`) mit Schwelle für Kernmodule.
7. **Doku-Qualität gates:** `docs.l10n-check` und `sphinx-build -b linkcheck`
   in CI, Katalog-Diff gegen HEAD, Priority-Liste ausweiten, verwaiste
   `.po`-Dateien entfernen, `apeye` in `requirements-docs.txt` pinnen,
   Markdown-Lint auf alle Dokuseiten.
8. **Editor-Vertrag absichern:** `ScenarioHost`/`tools`-API dokumentieren,
   Golden-Tests für `dispatch`-Kommandos und `api_index`-Ausgabe, `__all__`
   als Literal plus Test gegen die öffentliche API; `api_index` auf
   `getattr_static`/`unwrap` umstellen (vier vermisste Klassen-/Statikmethoden)
   und Windows-Pfadtest für `ScenarioHost._modules()` ergänzen; `API_VERSION`
   nur mit Changelog-Eintrag erhöhen.
9. **Lokalen Dev-Pfad vereinheitlichen:** `pytest.ini`/`conftest.py`/`conf.py`
   auf `libraries/physics/...`, `invoke tests.focused --path=…`,
   `pytest --collect-only` als CI-Smoke-Test gegen tote Pfade;
   `prepare.sh` bash-kompatibel oder Doku auf zsh präzisieren.

### Später (Architektur)

10. **Große Klassen entschlacken:** `actors/actor.py` (2.368 Zeilen),
    `worlds/world.py` (1.205), `hex_world.py` (1.078), `appearance.py` (894),
    `tiled_world.py` (787). Zuerst die sechs doppelten `_ensure_*`-Helfer in ein
    gemeinsames, getestetes Modul heben; danach mit Characterization-Tests
    schrittweise weitere Verantwortlichkeiten in Fassaden auslagern — keine
    Big-Bang-Umbauten.
11. **Reproduzierbare Builds:** Lockdatei mit Hashes, Python-/Setuptools-Pins
    überall konsistent, schlankes Testimage ohne `chmod 777`, PEP-639-Lizenz.
12. **Performance-Gates erweitern:** native Benchmarks mit normalisierten
    Schwellwerten wie im Pyodide-Gate, veraltete Baselines auffrischen;
    Doc-Beispiel-Generator um Fixtures erweitern, um die 179 übersprungenen
    Blöcke zu reduzieren.
13. **Lebensdauer globaler Zustände klären:** `AppState` zur einzigen Quelle
    machen und `App`-Klassenvariablen/`_FIELDS` daraus generieren, `_app`
    entfernen, Bildcache begrenzen und in `App.reset()`/`runtime_host.stop()`
    leeren; Test für Stop → Neustart im selben Prozess.
14. **Code-Hygiene in CI verankern:** `ruff` (in `requirements-dev.txt` schon
    vorhanden, aber nicht in CI) mit Regeln für doppelte Importe, invalide
    Annotationen (`position_manager.py:617`) und tote Funktionen
    (`transformations_manager.py:241-247`, `event_handler.py:411-443`),
    plus `git diff --check` und `pytest --collect-only` als Gate.
15. **Audit-Versionierung klären:** Entweder `audit/` aus `.gitignore`
    entfernen und diese Berichte mitversionieren oder bewusst als lokales
    Arbeitsverzeichnis halten — aktuell ist beides gemischt.

## 5. Fazit

Die Engine und ihre fachliche Absicherung sind inhaltlich in sehr gutem Zustand:
viele gezielte Regressionstests, zwei sorgfältige Changeset-Audits, aktive
Dokumentation in zwei Sprachen. Die kritischen Risiken liegen nicht im
Spielverhalten, sondern in der **Infrastruktur**: nicht initialisierte
Submodule, ein lokaler 5-Commit-Rückstand, ein nicht atomarer Release-Prozess,
stillschweigende visuelle False-Greens und eine auseinanderdriftende
Doku/CI/Version-Landschaft. Engine-seitig sind es vor allem der undokumentierte
Editor-Vertrag, ein nachweislicher Fehler im `api_index` (fehlende
Klassen-/Statikmethoden), unbegrenzte globale Caches und die Größe der
Kernklassen. Mit den Punkten 1–5 ist der größte Teil des Risikos mit
überschaubarem Aufwand beseitigt; die Punkte 6–15 sind mittelfristige
Substanzverbesserungen.

## 6. Nachtrag: umgesetzte Top-5-Fixes (30.11.2026)

Auf Wunsch wurden fünf Befunde direkt behoben (Änderungen liegen im Working
Tree, noch nicht committet; die 757 `outputfiles`-Löschungen sind bereits
gestagt, die Dateien bleiben lokal auf der Platte):

1. **Visuelle False-Greens:** `test/visualtests/screenshot_tester.py` erzeugt
   bei fehlender Referenz keinen Selbstvergleich mehr, sondern eine klare
   `FileNotFoundError`; der explizite Generate-Pfad bleibt. Neuer Test in
   `test/unittests/testing/test_screenshot_tester.py`.
2. **Artefakte:** `git rm -r --cached test/visualtests/outputfiles` (757
   PNGs, ~28 MB) und `.gitignore`-Eintrag; `venv/` wurde ebenfalls ignoriert.
3. **Doku-Drift:** `instructions.md` (PyPI-Workflow, Requirements, Pfade,
   CI-Status), `DEVELOP.md` (Publish-Workflow), `README.md` (`ScenarioHost`),
   `docs/source/conf.py` (`copyright`, `napoleon_google_docstring`),
   `.github/workflows/deploy-docs.yml` (Relikt entfernt), `apeye` in
   `requirements-docs.txt` übernommen.
4. **`api_index`:** Klassen-/Statikmethoden werden über `__func__`
   aufgelöst und Signaturen nur bei gebundenen Methoden um `self`/`cls`
   gekürzt; Regressionstest für `create_on_world`, `from_topleft`,
   `from_center` und `distance_to` ergänzt.
5. **Release-Preflight:** `tasks.py:_ensure_synced_with_remote()` prüft vor
   `deploy.release` und `deploy.push`, ob beide Repos mit ihrem Upstream
   synchron sind (Abweichung → Abbruch, kein Upstream → Übersprung); Tests
   in `test/unittests/test_invoke_deploy_tasks.py` ergänzt.

**Validierung der Änderungen:** `py_compile` und `git diff --check` sauber;
`api_index`-Logik und Screenshot-Tester wurden mit stubbaren Abhängigkeiten
manuell durchgespielt (fehlende Referenz → Fehler, Generate-Pfad → Baseline,
Klassen-/Statikmethoden → korrekte Signaturen); Preflight-Logik wurde mit
einem gemockten Invoke-Kontext geprüft. Die kanonischen Docker-Tests
(`invoke tests.*`) konnten in dieser Umgebung weiterhin nicht laufen
(kein Docker, kein `pygame`, kein `invoke`) — die Tests müssen vor dem Commit
im Docker-Lauf bestätigt werden.

**Offen aus dem Audit:** Changelog-/Versionsdrift (`4.4.0.19` vs. `4.4.0.18`),
Release-Reihenfolge Tag-vor-Branch, CI-Matrix/Coverage, l10n-Gate,
Editor-Vertragsdokumentation, Cache-Lebensdauer, große Kernklassen.

## 7. Vollständiger Testlauf (30.11.2026)

Docker-Daemon wurde gestartet und alle 6 Submodule auf die gepinnten Commits
initialisiert. Zwei Infrastrukturblocker traten auf und wurden behoben:

- `Dockerfile:24`: `COPY requirements*.txt .` funktioniert mit mehreren
  Quellen nicht → `./` (Legacy-Builder).
- `test/visualtests/screenshot_tester.py`: die neue harte Fehlermeldung legte
  17 echte fehlende Visual-Baselines offen (vorher stiller Selbstvergleich).
  Neuer Task `invoke tests.generate-baselines` (Docker,
  `MINIWORLDS_GENERATE_BASELINES=1`) hat 58 Referenz-PNGs in
  `test/visualtests/testfiles/` erzeugt; vorhandene Referenzen wurden
  unverändert verglichen. Die drei betroffenen Unit-Tests wurden so
  korrigiert, dass sie eine Referenz anlegen.

**Ergebnisse (kanonisch, Docker):**

| Lauf | Ergebnis |
| --- | --- |
| `invoke tests.run` (zweiter Lauf nach Baseline-Erzeugung) | **1.881 bestanden, 26 übersprungen, 121 Subtests bestanden, 0 fehlgeschlagen** |
| Pyodide-Browser-Suite (Teil von `tests.run`) | **29 bestanden, 0 fehlgeschlagen** |
| `invoke tests.pyodide-gate` | **10 bestanden, alle 15 Performance-Budgets gehalten** |
| `invoke tests.docs` | **84 generierte Doc-Beispiele bestanden** (179 nicht-standalone Blöcke übersprungen) |
| `invoke tests.data` | **67 bestanden** |
| `invoke build.docs && invoke docs.check && invoke docs.l10n-check` | erfolgreich; l10n-Check hat zwei veraltete `tutorial/index.po`-Kataloge aktualisiert |

Der erste `tests.run`-Lauf endete mit 20 Fehlern (17 echte fehlende Baselines,
3 Unit-Tests ohne Referenz); der zweite Lauf war vollständig grün. Die damals
noch vorhandenen Warnungen wurden anschließend bereinigt (siehe Abschnitt 8).

## 8. Warnungsbereinigung (30.11.2026)

Umgesetzt:

- `source/miniworlds/appearances/backgrounds_manager.py:8`: falscher
  `TYPE_CHECKING`-Import `miniworlds.base.world` → `miniworlds.worlds.world`
  (beseitigt 4 Sphinx-Warnungen).
- `source/miniworlds/positions/vector.py`: nicht existierendes
  `actor_mod.Actor` durch einen echten `TYPE_CHECKING`-Import von `Actor`
  ersetzt (beseitigt 3 Warnungen).
- `docs/source/index.md`: `api/experiment` in die API-Basics-Toctree
  aufgenommen (beseitigt die Toctree-Warnung).
- `pygame.image.tostring` → `tobytes` in `surface_cache.py`, zwei Unit-Tests,
  `test_performance_audit_round3.py` und `performance_suite.py`
  (beseitigt 13 DeprecationWarnings).
- `test/pyodidetests/run.py`: Wheel-Bau mit `python -m build --wheel --outdir`
  statt `setup.py bdist_wheel` (beseitigt die Setuptools-Deprecation).

**Ergebnis:** `invoke tests.run` jetzt **1.881 bestanden, 26 übersprungen,
121 Subtests, nur noch 8 Warnungen** (alle gewollte Lernmodus-Konvertierungen);
`invoke tests.pyodide-gate`: 10 bestanden, alle Budgets gehalten;
`build.docs`/`docs.check`: erfolgreich.

**Korrektur zu früheren Vermutungen:** Die 11 docutils-Meldungen
(`Unexpected indentation`, `Block quote/Definition list ends without a blank
line`) sind **keine** Docstring-Formatierungsfehler in `World`/`HexWorld`.
Ein Stacktrace über `Reporter.system_message` zeigt
`sphinx_autodoc_typehints/patches.py:106 (_patched_text_indent)` als Auslöser —
ein Artefakt der fest gepinnten Erweiterung `sphinx-autodoc-typehints==3.0.1`
in Kombination mit Sphinx 8.1.3. Die entsprechenden Docstring-Umformulierungen
wurden daher wieder zurückgenommen.

## 9. Sphinx-Upgrade (30.11.2026)

Auf Wunsch wurde das Doku-Stack angehoben und die verbleibenden Warnungen
beseitigt:

- `requirements-docs.txt`: `sphinx==9.1.1` (9.2.0 gibt es nur für Python 3.14;
  das Docker-Image nutzt 3.12), `myst_parser==5.2.0`,
  `sphinx_autodoc_typehints==3.17.7`; `autoclasstoc`, `sphinx_toolbox` und
  `apeye` entfernt.
- `docs/source/conf.py`: die ungenutzten Extensions `autoclasstoc` und
  `sphinx_toolbox.collapse` entfernt. `autoclasstoc` registrierte `autoclass`
  doppelt, `sphinx_toolbox` hielt `sphinx-autodoc-typehints` künstlich auf
  < 3.6 fest (dort kam die `RemovedInSphinx10Warning`-Serie her).
- Die neue typehints-Version erzeugt den msgid `Setter accepts`; er wurde in
  sechs deutschen Katalogen übersetzt (`Der Setter akzeptiert`).
- `docs.l10n-check` hat 54 Kataloge neu generiert; überflüssige Leerzeilen am
  Dateiende wurden normalisiert (`git diff --check` sauber).

**Ergebnis:** `sphinx-build -E -q -b gettext` läuft mit **0 Warnungen,
0 Fehlern** durch. `invoke build.docs`, `docs.check` und `docs.l10n-check` sind
grün. `invoke tests.run` nach Image-Neubau: **1.881 bestanden, 26 übersprungen,
121 Subtests, 8 Warnungen** (nur die gewollten Lernmodus-Konvertierungen);
`invoke tests.pyodide-gate`: 10 bestanden, alle Budgets gehalten.

Bewusst nicht verändert wurden die acht Lernmodus-Warnungen (sie dokumentieren
die Konvertierung von Benutzereingaben) und das Container-Rauschen
(`XDG_RUNTIME_DIR`, Shader-Cache) — ein `HOME=/tmp` für alle Docker-Tests würde
die gerade erzeugten visuellen Referenzen verändern.
