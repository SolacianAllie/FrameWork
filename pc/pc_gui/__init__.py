"""The PC app's parts. framework_gui.py is the entry point; Window is assembled there from the
mixins here. The Frame's shared modules (pc/app-files.txt) sit beside framework_gui.py when
installed and in ../framework in the source tree (hostos.use_shared_modules)."""
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent.parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))
import hostos  # noqa: E402
hostos.use_shared_modules(_HERE)
