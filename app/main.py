"""Start the Audio Multitool window."""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


WARM_UP_MS = 1000               # after start-up, when the Player gets its sound engine ready (see MainWindow.warm_up)
STARTLOG_GIVE_UP_MS = 60_000    # a start with songs that has not played after this long still gets its line in the log
TRY_PROGRAMS_MS = 3000         # after start-up, when programs whose file changed are tried (MainWindow.try_programs)
SETUP_MS = 250                  # after start-up, when the setup window opens if a program is missing (V7.3)


def wake_ffmpeg():
    """Run ``ffmpeg -version`` once in the background (V6.9), started before Qt loads when the app opens songs.
    On a cold computer the first start of ffmpeg (often a ~190 MB program) waits for the disk and the virus scanner;
    this way that happens while the window is being built instead of after it, when the Player needs ffmpeg for the
    first sound. A missing ffmpeg is only skipped here: the Player says so itself."""
    import threading
    from core import proc, startlog
    try:
        ffmpeg = proc.exe('ffmpeg')
    except Exception:
        return

    def run():
        try:
            proc.run([ffmpeg, '-hide_banner', '-version'], timeout=60, check=False)
        except Exception:
            return
        startlog.note('FFmpeg ready')
    threading.Thread(target=run, name='wake-ffmpeg', daemon=True).start()


def wake_graphics():
    """Start Direct3D 9 once on a side thread while Qt loads (v.8.13.4, Windows). Qt does this itself for its first window
    (a check for OpenGL, which the app never uses, and which no setting skips), and the first time in a program it takes
    ~0.25 s here: Windows lists every mode of every screen. Afterwards Qt needs ~0.15 s for it. Never raises."""
    if os.name != 'nt':
        return
    import ctypes
    import threading

    def run():
        try:
            library = ctypes.WinDLL('d3d9.dll', winmode=0x800)       # from Windows' own folder only
            library.Direct3DCreate9.restype = ctypes.c_void_p
            made = library.Direct3DCreate9(32)                      # 32: D3D_SDK_VERSION
            if made:
                methods = ctypes.cast(ctypes.c_void_p.from_address(made).value, ctypes.POINTER(ctypes.c_void_p))
                ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(methods[2])(made)        # IUnknown::Release
        except (OSError, AttributeError):
            pass
    threading.Thread(target=run, name='wake-graphics', daemon=True).start()


def use_language(app):
    """Choose the language before any widget is built (v.8.4.0): the one the owner chose, else the computer's own (the
    setup window then asks). Qt's own words (Yes, No, Close, a text box's right-click menu) come from the translations
    that ship with PySide6; without them those stay English. Returns Qt's translator, if one was installed."""
    from PySide6.QtCore import QLibraryInfo, QLocale, QTranslator

    from core import language, settings
    language.use(language.saved(settings.current()) or language.from_system(QLocale.system().uiLanguages()))
    if language.current() == language.ENGLISH:
        return None
    translator = QTranslator(app)
    if not translator.load('qtbase_' + language.current().split('-')[0],
                           QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)):
        return None
    app.installTranslator(translator)
    return translator


def first_language(app, translator) -> bool | None:
    """The first start (v.8.42.0): ask for the language before the window is built, so nothing has to restart. True: answered; False: closed
    without an answer; None: a language was chosen before."""
    from core import language, settings
    from .setup import firstlanguage
    if language.saved(settings.current()) is not None:
        return None
    before = language.current()
    if not firstlanguage.ask(settings.current()):
        return False
    if language.saved(settings.current()) != before:
        if translator is not None:
            app.removeTranslator(translator)
        use_language(app)
    return True


def start_log():
    """Activity → Log also goes into a file from now on (core/applog.py), beginning with what is running where."""
    import platform

    import core
    from core import applog, settings

    from . import launch
    applog.start(settings.config_path().parent)
    kind = 'packaged' if launch.packaged() else 'source'
    applog.write(f'===== Audio Multitool {core.shown_version()} started ({kind}, Python {platform.python_version()}, '
                 f'{sys.platform}) =====')


def leave(code: int, window) -> int:
    """The event loop ended. Wait for the jobs here too: a sign-out or Cmd+Q ends it without closing a window that is
    hidden in the tray (closing the window already waited; then this returns at once). A job that is still running after
    that hangs, and Python would wait for its worker threads for ever: end the program without them."""
    ended = window.finish_work()
    from core import applog
    applog.write('Closed.' if ended else 'Closed; a job that no longer answered was ended.')
    applog.stop()
    if not ended:
        os._exit(code)
    return code


def wait_while_moving(files, queue: bool, page: str = '') -> bool:
    """The app is just moving to its place (``app.moving``, v.8.42.0): a second start would come between the two copies. It waits for the new one and
    hands its files over. True: done, quit."""
    import time

    from . import handover
    from .update import where
    copy = where.this_copy()
    if copy is None:
        return False
    from .moving import note
    while note.under_way(copy.folder):
        time.sleep(0.2)
        if handover.send(files, queue=queue, to=page):
            return True
    return False


def main(argv=None) -> int:
    # Before numpy and scipy are loaded: each brings OpenBLAS, which would set 32 MB aside for every processor thread and never use them (1.5 GB with 24
    # threads). With one thread the app's sums take as long or a little less: several songs are worked on at once anyway.
    os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
    args = argv if argv is not None else sys.argv
    files = [a for a in args[1:] if Path(a).exists()]
    hidden = '--background' in args[1:]     # started at sign-in (app.autostart): only the tray icon, no window
    from . import handover, launch
    queue, page = handover.QUEUE in args[1:], handover.asked_page(args[1:])      # Explorer's right-click menu (app.rightclick)
    tour = next((arg[len(launch.TOUR):] for arg in args[1:] if arg.startswith(launch.TOUR)), '')     # restarted for a tour (v.8.41.0)
    # A copy started to open a song while the app runs (Explorer starts one per song) hands it over and quits before
    # Qt is loaded (V5.95). If that does not work, single.claim below tries again the Qt way and may start listening.
    if handover.send(files, queue=queue, to=page) or wait_while_moving(files, queue, page):
        return 0
    if os.name == 'nt':
        # Own taskbar icon instead of Python's.
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('AudioMultitool.App')
    from core import startlog, system
    system.add_program_dirs()
    system.set_mac_app_name('Audio Multitool')
    if files:
        startlog.begin()
        wake_ffmpeg()
    if not hidden:
        wake_graphics()
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication(args)
    startlog.note('Qt loaded')
    # One running copy (V5.1): under a lock, hand over (if a copy started listening meanwhile) or start listening.
    # Done before the window is built.
    from . import single
    handed_over, server = single.claim(files, queue=queue, to=page)
    if handed_over:
        return 0
    incoming = single.Incoming(server, held=True)    # nothing is handed on before the window exists
    try:
        return open_window(app, incoming, files, queue=queue, page=page, hidden=hidden, tour=tour)
    except Exception:           # app.startfail says so and waits; a new start must not hand its songs to this copy
        incoming.stop_listening()
        raise


def open_window(app, incoming, files: list[str], *, queue: bool, hidden: bool, page: str = '', tour: str = '') -> int:
    """Build and show the window and run it until the app closes."""
    from . import single
    from core import startlog, tidying
    start_log()
    tidying.start(app)                          # before the first thread of the app's own begins
    single.watch_file_open(app, incoming)       # the Mac's "open these files" events (Finder, Open with)
    translator = use_language(app)

    from PySide6.QtCore import QTimer

    from core import fonts
    from core.style import AppStyle
    from core import settings, theme
    from .rightclick import keep_up_in_background
    from .window import MainWindow, install_excepthook
    startlog.note('window code loaded')

    app.setApplicationName('Audio Multitool')
    fonts.load()                     # the app's own fonts (core/fonts.py), before the style sheet names them
    app.setStyle(AppStyle())         # Fusion with painted check boxes and rounded drop-down lists (core/style.py)
    # the skin (v.8.9.0), in light, dark or the computer's own (v.8.6.0); also sets the app's icon
    theme.apply(settings.current().get('appearance') or 'system', skin=settings.current().get('skin') or '')
    theme.follow_system(lambda: settings.current().get('appearance') or 'system')
    startlog.note('style set')
    from core import media, playlist
    songs = not page and any(Path(f).suffix.lower() in media.AUDIO_EXTENSIONS | playlist.SUFFIXES for f in files)
    check = os.environ.get('AUDIO_MULTITOOL_CHECK')     # packager/check.py only (app/startcheck.py); never set otherwise
    asked = None if hidden or check else first_language(app, translator)
    # Only the page shown first is built before the window appears (v.8.6.2): the Player when songs were opened
    window = MainWindow(lazy=True, first=page if page and page != 'play' and files else 'player' if songs or files and (queue or page) else None)
    window.listener = incoming                  # Restart now stops it listening first (v.8.4.0)
    startlog.note('window built')
    install_excepthook(window)
    # The Player's sound engine gets ready in the background (V6.05): at once when songs were opened with the app (it
    # then gets ready while the window appears), when the first song arrives (a Mac's Finder sends them as events), or a
    # moment after the window appears, so it never slows that down. Only the first of these does anything.
    if files:
        window.warm_up()
    QTimer.singleShot(WARM_UP_MS, window.warm_up)
    shown = not (hidden and window.start_hidden())     # no tray on this desktop: show the window after all
    if shown:
        window.show()
    else:
        window.ask_language_when_shown()        # no language chosen yet: asked once the window is first shown
    QTimer.singleShot(0, lambda: startlog.note('window shown'))
    # the other pages, one per turn of the event loop; after the first sound when songs were opened (v.8.6.2)
    QTimer.singleShot(0, lambda: window.build_rest(after_sound=songs))
    QTimer.singleShot(STARTLOG_GIVE_UP_MS, lambda: startlog.finish('no sound yet'))
    incoming.ready.connect(lambda paths, more: window.warm_up())     # before open_paths: connected first, runs first
    incoming.ready.connect(window.open_paths)
    incoming.queued.connect(window.queue_paths)
    incoming.sent.connect(window.send_paths)
    incoming.wake.connect(window.bring_forward)
    incoming.add(files, queue=queue, to=page)                         # audio files go to the Player, anything else to Library & Tags
    incoming.release()
    if check:
        from . import startcheck
        QTimer.singleShot(0, lambda: startcheck.finish(window, check))
    else:
        if asked:                               # the first start: setup goes on with the skin, in the language just chosen
            QTimer.singleShot(SETUP_MS, lambda: window.settings_page.open_setup(look_step=True))
        elif shown and asked is None:           # (asked, but closed without an answer: nothing more until the next start)
            # No language chosen yet (v.8.4.0) or a needed program is missing (one was removed): the
            # setup window opens once the window is up, so start-up stays fast. Not for a start hidden in the tray:
            # Settings → Advanced offers the same, and the language is asked once the window is first shown.
            QTimer.singleShot(SETUP_MS, (lambda: window.start_with_tour(tour)) if tour else window.offer_setup_when_checked)
        QTimer.singleShot(TRY_PROGRAMS_MS, window.try_programs)
        QTimer.singleShot(TRY_PROGRAMS_MS, keep_up_in_background)      # the right-click menu follows a new language
        # Self-update (V7.45): confirm a just-finished update, then a quiet check at most once a day, a few seconds
        # later, in the background (packaged app only; never in the start-up check or the tests, which skip main()).
        QTimer.singleShot(0, window.start_updates)
    return leave(app.exec(), window)


if __name__ == '__main__':
    from app import startfail
    sys.exit(startfail.run(main))
