# Deadline's Qt 5.12 fetches 1x icon bitmaps in QStyle and scales them up, causing jagged edges.
# Enable HiDPI bitmaps and install a device pixel ratio-aware QStyle (deadline_hidpi.py).
# To revert, delete this file or set DEADLINE_NO_HIDPI_FIX=1.
try:
    import os
    if os.environ.get("DEADLINE_NO_HIDPI_FIX") != "1":
        from PyQt5.QtCore import Qt, QCoreApplication
        QCoreApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
        import deadline_hidpi
        deadline_hidpi.install()
except Exception:
    pass
