"""Double-click (or use the Audio Multitool shortcut) to start the app without a console window."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.main import main  # noqa: E402

sys.exit(main())
