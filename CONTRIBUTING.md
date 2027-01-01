# Help with Audio Multitool

Thank you for looking in here. This is a hobby project, made in free time and given away. Everybody may report something, suggest something or send in
a change; you don't have to be a programmer, and there are no formalities. An answer can take a while.

## Report a problem

[Open a new issue](https://github.com/drglovedemo/audio-multitool/issues/new/choose), choose **Something does not work** and fill in the form: which
version (Settings → General → Updates shows it), Windows or Mac, what you did, and what happened instead. You need a free GitHub account.

**If you add lines from the app's log, clean them first.** Everybody can read an issue, and the log holds the names of your songs and folders (often with your
own name in them, as in `C:\Users\<your name>\Music`) and the links you downloaded.

1. In the app: **Activity** (Ctrl+J, on a Mac ⌘J) → **Log** → **Copy**.
2. Paste it into Notepad or TextEdit.
3. Keep only the lines from around the time of the problem; delete the rest.
4. Replace your name everywhere (Ctrl+H in Notepad, ⌥⌘F in TextEdit) with `NAME`, and delete links and song names you don't want to show.
5. Read it once more, then paste it into the form.

The same goes for pictures of the window. **A security hole** does not belong in an issue: see [SECURITY.md](SECURITY.md).

## Suggest something

Same page, **An idea**. Say what you want to do and what is in the way; that helps more than a finished solution.

## Change something yourself

1. Run the app from its source code: [docs/from-source.md](docs/from-source.md) has every step for Windows and Mac.
2. Read the first part of [ARCHITECTURE.md](ARCHITECTURE.md). For anything bigger than a small fix, open an issue first, so that nobody works for nothing.
3. Keep to these rules. They are what people trust the app for:
   - **The user's own files are never changed**, except by the buttons that say so, and then the old version is kept.
   - **Nothing is overwritten.** Songs, pictures and reports are only written through `OutputGuard` (`core/safety.py`).
   - **No window of its own accord, no sound** from tests and scripts, and slow work never holds up the app's window.
   - **Words on the screen** are plain, and there in English and in Spanish (`texts.py` and `texts_es_mx.py`). If you don't speak Spanish, say so.
   - No new library without asking, nothing that reports home, no private data in files or commits.
4. Before you open a pull request, in the project folder (on a Mac with `.venv/bin/python`):
   ```powershell
   .\.venv\Scripts\python.exe packager\quality.py
   .\.venv\Scripts\python.exe -m pytest -q tests tools\library\tests
   ```
   The first looks for mistakes. The second runs tests: name the folders of what you changed.

No tests start by themselves on GitHub. The maintainer reads each pull request, then runs all tests on their own Windows PC and on a rented Mac. That is why it
takes a while, and why you see no green tick.

Your change is given away under the same licence as the app, [GPL-3.0 or later](LICENSE).
