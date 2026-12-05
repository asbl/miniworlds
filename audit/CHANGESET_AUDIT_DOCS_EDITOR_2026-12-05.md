# Changeset-Audit: Doku für Schüler und Editor-Vertrag (2026-12-05)

## 1. Rahmen und Methodik

- **Gegenstand:** `fix/audit-followups` gegen `main`, fünf Commits seit dem
  letzten Audit (`6361fc2`):
  - `20b0b3f` Editor-Tutorial, deutsche Katalogtexte für den Schülerpfad,
    Gate-Erweiterung, Markdown-Lint für `docs/source/tutorial/**`
  - `2b5e540` gemeinsamer Katalog-Prüfer (`_catalog_problems`), `docs.check`
    über `DOCS_TRANSLATED_PAGES` inklusive HTML-Existenz
  - `69eba55` Submodul-Spitzen (examples/data/turtle) und Folgereparatur im
    Examples-Smoke-Test
  - `3cdddc5` Nachziehen der Stepper-Kataloge zum neuen `miniworlds_data`-Stand
  - `db3ecee` Anker-Index `api_anchors.json`, `qualname` in `api_index`,
    `:noindex:`-Entfernung auf vier API-Seiten
  - Umfang: 41 Dateien, +2284/-748 Zeilen.
- **Geprüft:** Diffs aller fünf Commits, beide Doku-Builds (DE/EN) über
  `invoke build.docs`, `invoke docs.check`, `invoke docs.l10n-check` (je einmal
  grün und einmal als Negativtest), Unit-Suite gesamt und gezielt,
  Markdown-Lint über die gelintete Dateiliste, Anker-Index gegen den Build
  validiert, Reproduzierbarkeit des Index, Workflow-YAML.
- **Umgebung:** venv mit Python 3.14/pygame-ce 2.5.8; `invoke`-Tasks lokal.
  Docker fehlt, die kanonischen Läufe (`tests.run`, `tests.visual`,
  `tests.pyodide`) sind deshalb offen. Node war nur mit
  `env -u LD_LIBRARY_PATH` benutzbar (Agenten-Runtime shadowt libstdc++).
- **Einschränkung:** Der Audit wurde vom Autor des Changesets geschrieben. Es
  gab keine unabhängige Gegenprüfung; die Bewertungen sind Selbstauskunft plus
  reproduzierbare Messungen.

## 2. Positivbefunde

- **Schülerpfad ist übersetzt und geprüft.** Alle elf Kataloge (Zeichenkurs
  01–10, Tutorial-Index, Editor-Seite) sind vollständig; `invoke
  docs.l10n-check` ist grün. Der Negativtest greift: eine geleerte Übersetzung
  in `tutorial/browser_editor.po` bricht den Task mit
  `1 untranslated message(s), e.g. 'The screen'`.
- **`docs.check` prüft jetzt auch die gebaute deutsche Seite.** Negativtest:
  eine entfernte `de/processing/05_movement.html` führt zu
  `Missing German HTML page: …` und Exit ≠ 0.
- **Der neue Doku-Abschnitt rendert in beiden Sprachen.** Stichproben im Build:
  `de/tutorial/index.html` deutsch („Kapitel in dieser Dokumentation“,
  „Kursinhalte“), `en/tutorial/index.html` englisch; Markdown-Links und
  `<kbd>`-Elemente aus übersetzten Texten bleiben intakt.
- **Anker-Index ist vollständig und konsistent.** 858 Einträge, 28 Seiten,
  0 defekte Verweise (jede Zielseite existiert, jede `id` ist enthalten),
  DE- und EN-Index sind schlüssel- und wertgleich.
- **Der Index ist reproduzierbar.** Zweiter Build derselben Quelle liefert
  byte-identisch `md5 3a90f0d1a6392721b7463d8e2181f4a6` — Review-Diffs bleiben
  also auf echte Änderungen beschränkt.
- **Golden-Snapshot ohne Kollateralverlust.** 25 Klassen und 448 Mitglieder vor
  und nach der Änderung; einziger neuer Schlüssel je Klasse ist `qualname`.
- **`:noindex:`-Entfernung ist warnungsfrei.** Voller Rebuild mit `-E` ohne
  Warnung; `Number`, `Text`, `TextBox`, `Sensor` und `CircleSensor` haben
  erstmals eigene Anker und erscheinen damit auch im Suchindex.
- **Markdown-Lint deckt die neuen Seiten ab und ist sauber.** Workflow lintet
  `tutorial/index.md`, `tutorial/hex_world.md`, `tutorial/browser_editor.md`
  und triggert auf `docs/source/tutorial/**`; lokaler Lauf: 8 Dateien,
  0 Befunde (inklusive der breiten Tabelle in `docs/source/index.md`).
- **Unit-Suite ohne Bezug zum Changeset rot.** Gesamt 1770 passed, 26 skipped,
  4 failed, 39 errors; die vier Fehler sind der lokale Examples-Pfad
  (`ROOT/examples`, in Docker als `/app/examples` gemountet, `tasks.py:182`),
  die Fehler sind fehlendes `libtk8.6` für die Thonny-Plugin-View-Tests.

## 3. Befunde

### 3.1 Blocker

Keine. Der Changeset ist nach den lokalen Messungen freigabefähig, sobald die
Docker-Läufe grün sind (M4) — der Vertragsteil ist allerdings noch ohne
Abnehmer (M1).

### 3.2 Mittel

**M1 — Der Anker-Index hat keinen Verbraucher und keine Wächter.**
`api_anchors.json` wird gebaut und mit `docs/build/html` veröffentlicht
(`deploy-docs.yml:71`, rsync des ganzen Verzeichnisses), aber weder der Editor
noch ein Test liest die Datei. `docs.check` prüft sie nicht: fällt der
`build-finished`-Hook aus oder liefert er einen leeren Index, bleibt jede CI
grün. Der Vertrag ist damit einseitig; Referenzpanel und Fehlerkarte im
Editor-Repo stehen noch aus.
*Vorschlag:* in `docs.check` aufnehmen — Datei existiert, ist JSON, hat > 500
Einträge und jeder Wert zeigt auf eine vorhandene Seite; dazu ein Eintrag in
`DEVELOP.md`, dass die Datei mit dem Deploy mitgeht.

**M2 — Der CI-Doku-Build initialisiert nur das physics-Submodul.**
`deploy-docs.yml:18` holt ausschließlich `libraries/physics`. Die Seiten unter
`docs/source/libraries/{data,robot,turtle}` dokumentieren Pakete, deren Quellen
dann fehlen. Lokal ist das nicht reproduzierbar (Submodule liegen vor), der
Build ist dort warnungsfrei. Folge für den neuen Vertrag: die veröffentlichte
Anker-Map enthält keine Anker der Sub-Bibliotheken — konsistent mit N1, aber
nicht als Absicht dokumentiert.
*Vorschlag:* entweder die drei Submodule im Workflow mitziehen oder die
Bibliotheksseiten aus dem Deploy nehmen; in beiden Fällen den Ist-Zustand in
`DEVELOP.md` festhalten.

**M3 — Deutsche Unterseite der Daten-Bibliothek zeigt Englisch.**
`3cdddc5` zieht nur die `msgid`s nach; die neuen Meldungen in
`docs/source/locales/de/LC_MESSAGES/libraries/data/stepper.po` haben leere
`msgstr`. Belegt im Build: `de/libraries/data/stepper.html` enthält
„Returns the applied step“ und „the algorithm“. Das Gate kann das nicht fangen,
weil `DOCS_TRANSLATED_PAGES` nur API- und Schülerpfad-Seiten enthält.
*Vorschlag:* entweder `libraries/**` ins Gate aufnehmen — dann sind 875 der
877 Meldungen in 21 Katalogen zu übersetzen, gemessen am aktuellen Stand — oder
die Bibliotheksseiten ausdrücklich als englischsprachig kennzeichnen, damit die
Erwartung stimmt. Angesichts des Aufwands ist die Kennzeichnung der ehrlichere
Schritt; der jetzige Zustand ist der schlechteste, weil geprüft wird, ohne dass
die Lücke sichtbar ist.

**M4 — Kanonische Docker-Läufe fehlen.**
`invoke tests.run`, `tests.visual` und `tests.pyodide` sind in dieser Umgebung
nicht ausführbar. Die lokal erhobenen Zahlen (1770 passed) ersetzen sie nicht;
insbesondere die visuellen Tests und die Pyodide-Suite sind ungeprüft.

### 3.3 Niedrig

**N1 — Die Anker-Map ist bewusst engine-only, aber nirgends gesagt.**
Das Muster `id="(miniworlds\.[\w.]*)"` schließt `miniworlds_data`,
`miniworlds_physics`, `miniworlds_robot` und `miniworlds_turtle` aus, obwohl
deren Seiten autodoc-IDs tragen (Beispiel `miniworlds_data.stepper.Stepper`).
Sinnvoll, solange `api_index` nur `Actor`/`World`-Klassen aus `miniworlds`
führt; sobald sich das ändert, verschwindet die Linkbarkeit still.
*Vorschlag:* ein Satz im Modul-Docstring und in `DEVELOP.md`.

**N2 — Die Map hängt am Builder.** Der Wächter prüft
`app.builder.format != "html"`; `dirhtml` hat ebenfalls `format == "html"`,
schreibt aber `api/actor/index.html`. Ein solcher Build erzeugt einen Index mit
falschen Pfaden, ohne zu warnen. Aktuell baut nur der `html`-Builder — der
Kommentar sollte die Einschränkung nennen.

**N3 — Veraltete Einträge bei inkrementellen Builds.** `collect()` liest alle
vorhandenen HTML-Dateien; Sphinx löscht Ausgaben entfernter Seiten nicht. Nach
einem `git rm` einer Seite kann der Index auf eine tote Seite zeigen.
`build.docs` räumt vorher auf (`tasks.py`), der Deploy-Pfad ist sauber, ein
lokaler Build ist es nicht.

**N4 — `api/experiment.md` ist deutsch in der Quelle.** Genau der Fehler, den
der Branch für `tutorial/index.md` behoben hat: die englische Fassung des
Kapitels zeigt Deutsch. Kein Bestandteil des Changesets, aber ein Verstoß gegen
die dort formulierte Regel „Englisch ist die Quellsprache“.

**N5 — Schrittname in `deploy-docs.yml` veraltet.** Der Schritt heißt weiter
„Check priority API translations“, prüft seit `2b5e540` aber alle
`DOCS_TRANSLATED_PAGES` plus HTML-Existenz.

**N6 — `invoke docs` ist nicht der Doku-Build.** Die Collection `docs` hat
`docs_generate_example_tests` als Default; der Build heißt `build.docs`
(`tasks.py:1394`), der Default der `docs`-Collection ist der
Beispieltest-Generator (`tasks.py:1410`). Der Autor ist bei der Verifikation
selbst darüber gestolpert und hat zunächst nur Beispieltests erzeugt.
Vorbestehend, aber eine Falle für jeden Review.

**N7 — Video-Fallback bleibt englisch.** `de/processing/06_ifelse.html` und
`08_functions.html` zeigen „Your browser does not support the video tag.“
(sphinxcontrib.video, nicht über gettext übersetzbar). Kosmetisch,
vorbestehend.

**N8 — `docs.check` prüft den Build-Ordner, nicht die Quelle.** Ohne frischen
`invoke build.docs` bewertet der Task veraltete Artefakte. In der CI ist die
Reihenfolge korrekt; lokal ist das Ergebnis irreführend.

**N9 — Übersetzungsqualität ist nur stichprobenartig belegt.** 354 Meldungen
wurden neu geschrieben; geprüft sind Vollständigkeit (Gate), Rendering und
Linkziele. Eine sprachliche Gegenlesung durch eine Lehrkraft steht aus.

## 4. Verifikation

| Prüfung | Ergebnis |
| --- | --- |
| `invoke build.docs` (gettext, intl, HTML DE+EN) | Exit 0, keine Warnung |
| `de/api_anchors.json`, `en/api_anchors.json` | 858 Einträge, 114 056 B, de == en |
| Anker-Validierung gegen den Build | 0 defekte Verweise, 28 Seiten |
| Zweiter Build, gleicher Index | byte-identisch (md5 3a90f0d1…) |
| `invoke docs.check` | grün; Negativtest (fehlende HTML-Seite) bricht ab |
| `invoke docs.l10n-check` | grün; Negativtest (geleerte Übersetzung) bricht ab |
| `pytest test/unittests/tools test/unittests/docs` | 81 passed |
| `pytest test/unittests` (ohne Thonny) | 1674 passed, 4 failed (Examples-Pfad, lokal erwartbar) |
| Markdown-Lint über die Workflow-Dateiliste | 8 Dateien, 0 Befunde |
| Golden-Snapshot | 25 Klassen, 448 Mitglieder unverändert, nur `qualname` neu |

## 5. Empfehlungen

1. **M1 vor dem Editor-PR:** `docs.check` um eine Validierung von
   `api_anchors.json` erweitern, damit der Vertrag nicht still kaputtgeht.
2. **M3 entscheiden:** 875 offene Meldungen in `libraries/**` sind kein
   Nebenprodukt. Empfehlung: Bibliotheksseiten als englischsprachig
   kennzeichnen und den Gate-Umfang in `DEVELOP.md` benennen, statt das Gate
   auf 877 weitere Meldungen auszudehnen.
3. **M2 im Workflow klären** (Submodule ziehen oder Seiten ausschließen) — es
   betrifft direkt, welche Anker im Deployment existieren.
4. **N4 nachziehen**, solange die Regel frisch ist: `api/experiment.md` auf
   Englisch als Quelle umstellen.
5. **M4 nachholen:** `invoke tests.run` und `invoke tests.pyodide` vor dem
   Merge; die visuellen Tests sind vom Changeset nicht berührt, aber Teil der
   Freigabe.
6. **Kleinigkeiten:** Schrittname in `deploy-docs.yml` (N5), Builder-Hinweis
   (N2) und Engine-only-Hinweis (N1) sind je ein Satz.

## 6. Nach dem Audit umgesetzt (2026-12-05)

- **M1 behoben.** `docs/source/_ext/api_anchors.py` hat jetzt `problems()`; es
  vergleicht die Datei mit einem frischen Scan derselben Seiten, prüft die
  Pflichtanker für `Actor` und `World` und meldet fehlende, unlesbare, veraltete
  oder falsch verweisende Indizes. `invoke docs.check` ruft es für DE und EN auf
  (`tasks.py`), der Docs-Workflow benennt den Schritt passend (N5).
- **Verifikation:** `invoke docs.check` grün; vier Negativtests greifen —
  Datei gelöscht (`Missing anchor index`), Eintrag verbogen (`points to another
  page for 1 entry`), leere Map (`out of date (858 missing …)` plus fehlende
  Pflichtanker), EN-Datei gelöscht. Sieben neue Tests in
  `test/unittests/docs/test_api_anchors.py`, gesamt 88 passed in `docs` und
  `tools`; Markdown-Lint über die gelinteten Dateien 0 Befunde.
- **Weiter offen:** M2 (CI zieht nur das physics-Submodul), M3 (875 offene
  Meldungen in `libraries/**`; Empfehlung: als englischsprachig kennzeichnen),
  M4 (Docker-Läufe), N1–N4 und N6–N9.

## 7. Nachprüfung der Freigabe

- Der Doku-Workflow holt alle vier dokumentierten Bibliotheken. Auf den
  deutschen Bibliotheksseiten steht jetzt ein Sprachhinweis. 28 Kataloge zu
  entfernten Tutorial-Seiten wurden aus beiden Sprachverzeichnissen entfernt.
- Nur der Sphinx-Builder `html` erzeugt die Editor-Indizes. Ein inkrementeller
  Build nimmt nur Seiten auf, für die Sphinx noch Quelldokumente kennt.
  `invoke docs.check` verlangt dieselben Indizes für Deutsch und Englisch.
- Die Seite zu Fehlermeldungen verwendet ein reproduziertes Beispiel für
  fehlendes `self`. Zwei Videos im Zeichenkurs haben übersetzte Downloadlinks.
- Der Editor verlinkt auch den Hinweis auf fehlende Bilder bei `pygame.error`.
  Der Share-Test wartet vor der ersten Eingabe auf einen gerenderten Frame.
- Lokale Nachprüfung: je Sprache 858 API-Anker und 16 Fehlerthemen mit
  vorhandenem Ziel, byte-identische Kopien im Editor, 100 Python-Tests
  für Doku und Werkzeuge sowie 838 Editor-Unit-Tests bestanden. Der lokale
  Docker-Dienst war aus. Die Docker-Läufe erfolgen über GitHub Actions.
- Eine pädagogische Gegenlesung durch eine Lehrkraft steht aus.
