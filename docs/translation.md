# Translation: English and Spanish (Mexico)

Started in v.8.4.0 (11 December 2026, owner's request). Only text the owner sees in the app changes language;
everything for development stays English (code, comments, docstrings, names, settings keys, file names, debug logs and
tracebacks, tests, commit messages, CHANGELOG, ARCHITECTURE.md, README, `docs/`, and the command-line tools).

## 1. The approach

- **Plain Python, no new package or build step.** Each area keeps its owner-facing texts in a `texts.py` module as
  English constants (`WINDOW_TITLE = 'Set up programs'`), the pattern `app/setup/texts.py` and `app/update/texts.py`
  already used. English is the source and the fallback.
- **Spanish beside it:** `texts_es_mx.py` in the same folder, with the same constant names and the same `{fields}`.
- **`core/language.py`** (no Qt, cheap at start-up) switches them: every `texts.py` ends with
  `language.register(__name__)`; while Spanish is in use, `register` and `language.use` copy the Spanish constants over
  the English ones. The code keeps reading `texts.WINDOW_TITLE` and gets the language in use. The Spanish module is only
  imported when Spanish is used, so an English start loads nothing more.
- **Missing Spanish** keeps the English text and prints one line on stderr (`Language es-MX: no translation for …`),
  never an error. A table of texts (a dict such as `UNIT_NAMES`) falls back entry by entry.
- **Plurals:** `Plural('{count} file …', '{count} files …')`; `.format(count=n, …)` picks the form. English and Spanish
  both use the singular for exactly 1 and the plural for everything else (0 too).
- **Dates:** month names are texts too (`app/update/texts.py` `MONTHS`, `WHEN`); never `strftime('%B')`, which always
  gives English.
- **Qt's own words** (Yes, No, Close, Cancel on standard buttons; a text box's right-click menu) come from the
  `qtbase_es.qm` that ships with PySide6, loaded in `app/main.py` `use_language`. If a build lacks it, they stay English.
- **Why not Qt's `.ts`/`.qm` system for our texts:** it needs Qt Linguist and a compile step (`lrelease`) for every
  change, `tr()` calls in every widget, and the `.qm` files packaged; the existing `texts.py` modules would have to be
  rewritten. The plain modules need none of that, are checked by ordinary tests and stay readable in a diff.

## 2. How the language is chosen

- Setting `language` in settings.json: `'en'`, `'es-MX'`, or `null` until the owner chooses (`core.language.SETTING`).
- **Start-up** (`app/main.py` `use_language`, before any widget is built): the saved language, else the computer's own
  (`QLocale.system().uiLanguages()`; any Spanish counts as Spanish (Mexico), anything else English).
- **First start** (no saved language): the setup window opens a moment after the main window with the **language step**
  first, even when every program is found. Two choices, each written in its own language, the computer's language
  picked to begin with. Continue saves it and shows the rest of setup in that language at once.
- **Start hidden in the tray** (`--background`): never waits. It uses the computer's language; the language step opens
  once the window is first shown (`MainWindow.ask_language_when_shown`), unless a language was chosen meanwhile.
- **Settings → App → Language** (drop-down list) and **Settings → Programs → Run setup again** (language step first).
- Widgets keep the texts they were built with, so a **change needs a restart**: Settings and the setup window then say
  so and offer **Restart now** (`MainWindow.restart_app`: closes as Quit does, stops the single-copy socket, starts a
  new copy with `app/launch.py` `start_new_copy`, quits). After the setup window's language step switched the language,
  new messages already come in the new language while the older parts of the window keep theirs until that restart.

## 3. What is translated (v.8.4.0)

| Area | Texts module |
|---|---|
| Setup window (language step, programs, installer messages and log lines) | `app/setup/texts.py` |
| Settings page (every group, row, note, button, tooltip, screen-reader name; Run tests and its messages, `app/selftest.py`) | `app/texts.py` |
| Updates (Settings → Updates, restart question, bottom-bar note, every reason, log lines) | `app/update/texts.py` |
| Sidebar page names (and each page's heading), the title bar's window buttons, Restart now | `app/texts.py` |
| Download tool (page, Download as album and SoundCloud artwork windows, row statuses, summary line, yt-dlp problem explanations, sidebar tooltip) | `tools/downloader/texts.py` |
| Library & Tags (page, columns, statuses, editor, cover box, Save, Export for Apple Music / Spotify window and preview, messages `logic.py` raises, sidebar tooltip) | `tools/library/texts.py` |
| File problems (`core/errors.py`), "program not found / cannot start / failed" (`core/proc.py`), the shared widgets' few words (`core/widgets.py`: fold-out states, "Shortcut:", the file-not-found message), the Details window (`core/details.py`), the cover picker (`core/album_form.py`), "Reset columns" (`core/columns.py`), the notes after files are added or refused (`core/bus.py` `busy_note`, `intake_note`) | `core/texts.py` |

| Convert (`tools/converter/texts.py`), BPM & Key (`tools/analyzer/texts.py`), Player (`tools/player/texts.py`, `mini_texts.py`) | each tool's own `texts.py` |
| Media and encode messages (`core/media.py`, `core/encode.py`), job states and the Play / Add to queue note (`core/bus.py`) | `core/texts.py` |
| Activity (job list, log tab), the bottom bar and pop-up message, the window's own messages, the close question, the tray menu | `app/texts.py` |

OutputGuard's messages that a person can meet (`core/safety.py`), also about the output folder, are in `core/texts.py` since v.8.10.0.

**Still English on purpose:** the lines written to the log, the Library export report file, and the sound engine's log lines.

**Shown as it comes (never translated):** output of external programs (ffmpeg, yt-dlp, pytest's summary line), and
system error texts inside a message (`{reason}`, `{error}`).

## 4. Translating one more tool (how-to)

1. Make `tools/<tool>/texts.py`: a docstring like `app/setup/texts.py`'s, `from core import language`, then every
   owner-facing text of the tool's `ui.py`, `*_ui.py` and the `MultitoolError`/`FileProblem` messages its `logic.py`
   raises, as UPPERCASE constants (English, unchanged wording). Words that change go in `{fields}`; counts use
   `Plural`. End with `language.register(__name__)`.
2. Replace each text in the code with `texts.NAME` or `texts.NAME.format(...)`. Read the constant **when the text is
   used** (in a method), never into another module-level constant, a default argument or `from .texts import NAME`:
   those would keep English.
3. `cli.py` and `--help` stay English: they never call `language.use`, so the same constants give English there.
4. Make `tools/<tool>/texts_es_mx.py` with the same names (glossary in section 5, informal "tú").
5. Add `'tools.<tool>.texts'` to `TEXT_MODULES` in `tests/test_language.py` (same names and fields, nothing empty,
   nothing left in English unless it is a name in `SAME_IN_SPANISH`). The 960×600 tests in `tests/test_layout.py`
   already run every page in both languages; the tool's own `tests/test_page_layout.py` may need the same
   `in_language` parameter.
6. Tests that compare a text compare with `texts.NAME` (English in tests: `conftest.py` chooses English).
7. Start the app in Spanish (Settings → App → Language → Español (México) → Restart now), look at every state of the
   page at 960×600 for cut-off text, then switch back.
8. CHANGELOG line; ARCHITECTURE.md section 3 lists the new files.

## 5. Glossary (Mexican Spanish, informal "tú", short plain words)

**Never translated:** Audio Multitool, ffmpeg, ffprobe, yt-dlp, deno, Homebrew, Apple Music, Spotify, YouTube,
SoundCloud, GitHub, Camelot, BPM, file extensions (.mp3, .flac…), key names (Ctrl, ⌘, Shift, F11).

| English | Spanish (Mexico) |
|---|---|
| computer | computadora (never ordenador) |
| file / folder / output folder | archivo / carpeta / carpeta de salida |
| download (verb / noun) | descargar / descarga |
| song / album / artist / cover | canción / álbum / artista / portada |
| song (a row in a list) / file (written or removed on the disk) / track (only the track number) | canción / archivo / pista |
| unsaved edits, unsaved changes | cambios sin guardar (not "ediciones") |
| tags / tag (verb) | etiquetas / etiquetar |
| Settings | Configuración |
| Player / mini player | Reproductor / minirreproductor |
| equalizer / preset / band / limiter | ecualizador / preajuste / banda / limitador |
| key (music) | tonalidad |
| Download · Library & Tags · Convert · BPM & Key · Player | Descargar · Biblioteca y etiquetas · Convertir · BPM y tonalidad · Reproductor |
| Files · Programs · Downloads · App · Advanced (Settings groups) | Archivos · Programas · Descargas · Aplicación · Avanzado |
| Activity / Log | Actividad / Registro |
| job | trabajo |
| tray / Quit (tray menu) | bandeja / Salir |
| status bar | barra de estado |
| install / update / restart | instalar / actualizar, actualización / reiniciar |
| Restart now | Reiniciar ahora |
| Continue / Cancel / Try again / Later | Continuar / Cancelar / Reintentar / Más tarde |
| Open / Choose… / Browse… / Remove / Refresh | Abrir / Elegir… / Buscar… / Quitar / Recargar |
| check (look at) / checking… | revisar / revisando… |
| found / not found | encontrado / no encontrado |
| checksum | suma de verificación |
| sign-in (browser) | sesión (iniciar sesión) |
| link / video | enlace / video |
| queue | cola |
| Send to / Play / Pause / Shuffle / Repeat / Volume | Enviar a / Reproducir / Pausa / Aleatorio / Repetir / Volumen |
| Open with (Windows, Mac menus) | Abrir con; Windows: Elegir otra aplicación, Siempre; Mac: Cambiar todo… |
| Explorer / Finder | el Explorador de archivos / Finder |

Style: button and menu names in the sentence exactly as they appear ("Presiona Instalar"); curly quotes “ ” around file
names; … for "more follows"; Settings paths with → ("Configuración → Programas").

## 6. Remaining sessions (one tool each)

**Release hold (owner's decision, 11 December 2026):** v.8.4.0 is not released until every session below is done.
Each session adds its lines to the v.8.4.0 CHANGELOG entry, keeps the version at 8.4.0, and does **not** release or offer "Release now". The last session (Activity, messages and tray) ends by
offering the release.

**One branch, no GitHub run until the end (owner, 12 December 2026):** sessions 3 to 6 all go on `codex/translation`,
each pushed with `[skip ci]`; the local full test run is the check. Nothing merges into `main` until all four are done;
then one normal push runs GitHub's Windows and macOS tests once, and the merge waits for them.

Handoff prompt for each session (change the tool, its files and the number):

```
HANDOFF: do this task yourself; do not hand it off again.

Effort: high · Model: Sonnet. Project: Audio Multitool (this folder). Read ARCHITECTURE.md first, then
docs/translation.md (approach, how-to in section 4, glossary in section 5, release hold in section 6).

Task (session N of 6): translate <TOOL> (<FILES>) to Spanish (Mexico), following docs/translation.md section 4.
- tools/<tool>/texts.py (English constants moved from the files above, the MultitoolError/FileProblem messages its
  logic.py raises, and its sidebar tooltip description), ending with language.register(__name__); texts_es_mx.py
  beside it with the same names and {fields}; Plural for counts. cli.py and --help stay English; comments, names and
  debug logs stay English.
- Add 'tools.<tool>.texts' to TEXT_MODULES in tests/test_language.py; make the tool's tests/test_page_layout.py run
  in both languages (the in_language fixture from tests/test_layout.py).
- Follow the button rule in ARCHITECTURE.md section 11 for anything you touch.
- Run the full suite; start the app in Spanish and check every state of the page at 960×600 by eye for cut-off text.
Done = tests pass locally; commit on `codex/translation` with `[skip ci]` (no merge until all sessions are done). Version stays 8.4.0: add lines to
the v.8.4.0 CHANGELOG entry. Do NOT release and do not offer "Release now" (release hold) unless this is the last
session. Mark the tool done in docs/translation.md section 6; ARCHITECTURE.md lists the new files.
```


1. **Download** (`tools/downloader`: ui.py, album_ui.py, artwork_ui.py, logic.py messages, tool description): **done**
   (v.8.4.0). Notes for the next tools: the row statuses are texts the code compares (every variant starts with one
   word, e.g. `STATUS_DONE`, so `startswith` works in both languages); `Item.status` defaults come from a
   `default_factory`; a table the code looked up by English text (yt-dlp problems) is keyed instead (`logic.ERRORS` →
   `texts.ERRORS[key]`); `in_language` is now a fixture in the root `conftest.py`.
2. **Library & Tags** (`tools/library`: ui.py, export_ui.py, logic.py; the shared Details window `core/details.py` and
   album form `core/album_form.py`): **done** (v.8.4.0). Notes for the next tools: a table the code looks up by shown
   text gets keys (`FIELD_LABELS` / `COLUMN_EXTRA` by column key; the Explicit combo box keeps each item's tag value as
   item data, only the shown words change); `Columns(..., keys=[...])` remembers hidden columns by a language-free key
   (the English names, so old settings keep working), so a page whose column names are texts passes `keys`;
   `core/bus.py` `busy_note` / `intake_note` now come from `core/texts.py` (pass the tool's name in the language in use,
   e.g. `texts.TOOL_NAME`; `what='song'` picks "canción"); `core/texts.py` has the Details and cover-picker words
   already. Not translated on purpose: the lines of the export report file and the notes in it (a document, like the
   logs), genre names (tag values), `core/tags.py` check messages, and `play_note` (session 6). The CLI shows the
   English texts because it never calls `language.use`. A caption that can be long (the cover caption) wraps, so
   Spanish does not widen the page past 960 px; Spanish labels were shortened where English fit and Spanish did not
   (see `FIELD_LABELS`, `CLEAR_META`, `REVERT`). Found, not fixed (session 1's shell): in Spanish the sidebar entry
   "Biblioteca y etiquetas" is cut off at the sidebar's width.
3. **Convert** (`tools/converter`; `core/encode.py` messages shown on the page): **done** (v.8.4.0). Notes for the next
   tools: a choice that is saved or compared by its English name (preset "Advanced", rate control, "Preserve") keeps
   that name as combo-box item data and only the shown words are texts (`PRESET_NAMES`, `MODE_NAMES`, `PRESERVE`);
   `Columns(..., keys=COLUMN_KEYS)` as in Library; the messages of `core/encode.py` and `core/media.py` are
   `ENCODE_*` / `MEDIA_*` in `core/texts.py` (so BPM & Key and the Player get them in Spanish too). A Spanish label
   was shortened ("Muestreo (Hz)") so the format strip stays on one line at 1100 px; the page was checked by eye at
   960×600 with files loaded, MP3 and Advanced.
4. **BPM & Key** (`tools/analyzer`): **done** (v.8.4.0). Notes for the next tools: the BPM range combo box keeps the saved
   name as item data (`RANGE_NAMES` only changes the shown words); a key stays "A minor" in `Result.key` and
   `logic.shown_key` / `texts.KEY_MODES` translate it where it is shown, copied or saved; Copy and the CSV file follow
   the language (`CSV_HEADER`), unlike Library's export report.
5. **Player** (`tools/player`: ui.py, eq_ui.py, nowplaying.py, compact.py, dock.py, mini.py and `mini_texts.py`, logic
   messages): **done** (v.8.4.0). `texts.py` holds everything but the mini player's words and the few the page shares
   with it (`mini_texts.py`, now a registered texts module with `mini_texts_es_mx.py`). Equalizer presets keep their
   English name as combo-box item data (`PRESET_NAMES` only changes what is shown), the repeat modes are keyed by
   `logic.REPEAT_*`, a song's own error still starts with “name” in both languages (the page tells it from the sound
   output's by that), and `ui.py`'s two class attributes the window reads (`sidebar_menu_label`, `mini_player_text`)
   are properties so they follow the language. The sound engine's log lines stay English. Checked by eye at 960×600
   with the equalizer open and in the big view. Not translated: `core/bus.py` `play_note` (session 6).
6. **Activity, messages and tray** (`app/activity.py`, the bottom bar and pop-up messages, `app/window.py`'s remaining
   messages and close question, `app/tray.py`, `core/jobs.py` states, `core/safety.py` messages only with the owner's OK
   since it is OutputGuard): **done** (v.8.4.0; `core/safety.py`'s messages for people followed in v.8.10.0, in `core/texts.py`). A job's state stays English in the code (`core.jobs.DONE`…; `core.texts.JOB_STATES` gives the
   shown words, used by Activity and the Details window), and the tool a job belongs to is translated for its
   tooltip (`app.texts.JOB_TOOLS`). Play / Add to queue notes (`core.bus.play_note`) are Spanish for every tool.
