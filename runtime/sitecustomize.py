# Deadline 的 Qt 5.12 在 QStyle 里按 1x 取图标位图，图标会被放大一倍出现台阶。
# 这里打开 HiDPI 位图属性，并注入按设备像素比绘制图标的 QStyle（deadline_hidpi.py）。
# 还原方法：删掉本文件（或设 DEADLINE_NO_HIDPI_FIX=1）。
try:
    import os
    if os.environ.get("DEADLINE_NO_HIDPI_FIX") != "1":
        from PyQt5.QtCore import Qt, QCoreApplication
        QCoreApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
        import deadline_hidpi
        deadline_hidpi.install()
except Exception:
    pass
