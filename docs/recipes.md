# Recipes (how to add a tool, text, setting...)

Moved out of ARCHITECTURE.md section 14 on 12 December 2026 to keep that file short.

- **Add a tool:** `tools/<name>/` with `__init__.py`, `tool.py` (`TOOL = ToolSpec(id=, title=, order=, widget=
  'tools.<name>.ui:<Class>', description=)`), `logic.py` (no Qt), `ui.py` (a `QWidget` taking `ctx`; call
  `widgets.page(self)`), optional `cli.py` + `__main__.py`, `tests/`. Add a sidebar glyph in `theme.ICONS` and a drawing
  in `core/icons.py`; write only through `ctx.guard()`; slow work with `ctx.jobs.submit`; add the tests folder to
  `selftest.SUITES`; give it a step in the tour (`tour.py`, `ToolSpec.tour`); update this file, README, `docs/guide.md` and CHANGELOG.
- **Add or translate user-facing text:** a constant in the area's `texts.py` and its Spanish in `texts_es_mx.py`
  (same name and `{fields}`); never a bare string in the code. Translating a whole tool: `docs/translation.md`.
- **Add a step to a guided tour:** in the tool's `tour.py` (`core/tour.py` says what a step is), words as `TOUR_*` in its texts, both languages; then
  the number of steps in `tests/test_tour.py`, `tools/analyzer/tests/test_tour.py` (the tour of DJ sets) and `design/scenes_tour.py`, and a look at the picture.
- **Add a setting:** global → `settings.DEFAULTS` + a control in `SettingsPage`; tool-only → the tool's `DEFAULTS` +
  `settings.current().section/update_section('<tool>')`.
- **Keep something in a small file of the app's own** (beside settings.json): `core/smallfile.py` (`write`, `to_json`; a list: `ListFile`), never a bare
  `write_text`. Songs, pictures and reports go through `OutputGuard` instead.
- **Start another program:** through `core.proc`. A `subprocess` call of one's own needs `creationflags` with `CREATE_NO_WINDOW`, also in a test
  (`tests/test_windowless.py` looks).
- **Before a merge:** `python packager/quality.py`, and the tests of what was touched.
- **Add a tag field:** `tags.FIELDS` + the per-format key maps + read/apply functions + library `COLUMNS`/`FIELD_ORDER`
  and a cell in `LibraryTab.editor_cells` +
  tests in `tests/test_tags.py`. A tag that is only carried along when converting: one line in `core/tagcopy.py` `MORE`.
- **Change the colours:** of Hi-fi silver: `LIGHT` and `DARK` in `core/theme.py`; of another skin: its file in `core/skins` (`docs/look-and-feel.md`).
  Then measure the contrast: `tests/test_access.py`, `tests/test_controls.py`, `tests/test_skins.py`.
- **Measure speed:** `perf/bench.py` (work code, hidden window), `perf/open_timing/` (a song opened, step by step) and, on
  Windows with the real drawing on an invisible desktop (`perf/hidden_desktop.py`), `perf/cold_start.py` (a start with a
  song; give it two folders or programs to compare them in turns) and `perf/in_use.py` (skins, pages, lists). Compare old
  and new only in turns: the same start can take twice as long on a busy PC.

**Changing how songs are analyzed, stretched or mixed** (`dsp`, `form`, `voice`, `stretch`, `plan`, `chain`, `mixer`): run `python perf/accuracy.py` before and after. It measures tempo, key, beats,
voices, stretching and mixing on made-up music and says what got better or worse. `--save` keeps the new numbers, only for a change that is meant. Then try real songs: made-up ones are easier.
