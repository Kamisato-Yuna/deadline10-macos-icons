"""Draw Deadline toolbar icons at Retina's physical pixel resolution.

Qt 5.12's QCommonStyle calls QIcon::pixmap(iconSize) when drawing CE_ToolButtonLabel.
That overload hardcodes devicePixelRatio to 1: a 16 pt icon is rasterized at 16 px,
then enlarged 2x by the painter, producing jagged blocks on Retina.
Use QIcon::paint() instead; it passes the painter's dpr and renders directly at 32 px.

Importing this module does not touch Qt; Qt is imported once after the app starts.
Remove the install() call in sitecustomize.py to fully revert.
"""
import sys

_PREFIXES = ('DeadlineUI', 'ThinkboxUI', 'DeadlineMonitor',
             'DeadlineLauncher', 'DeadlineSlave')

_state = {'style': None, 'done': False, 'hook': None}
_LOG = '/tmp/deadline_hidpi.log'
_logged = set()


def _log(msg):
    try:
        import time
        with open(_LOG, 'a') as f:
            f.write("%s %s\n" % (time.strftime('%H:%M:%S'), msg))
    except Exception:
        pass


_blank_icons = []


def blank_icon():
    """16×16 fully transparent placeholder icon (module-level, reused by the QMenuPlus patch)."""
    from PyQt5.QtCore import Qt
    from PyQt5.QtGui import QIcon, QPixmap

    if not _blank_icons:
        pm = QPixmap(16, 16)
        pm.fill(Qt.transparent)
        _blank_icons.append(QIcon(pm))
    return _blank_icons[0]


def make_style():
    """Create a HiDpiStyle instance (for tests or manual installation)."""
    from PyQt5.QtCore import QRect, Qt
    from PyQt5.QtGui import QIcon
    from PyQt5.QtWidgets import (
        QApplication, QProxyStyle, QStyle, QStyleOptionMenuItem,
        QStyleOptionToolButton,
    )
    from PyQt5.QtGui import QPixmap

    _transparent = []

    def _blank_icon():
        """16×16 fully transparent placeholder icon; reserves space for the base style."""
        if not _transparent:
            pm = QPixmap(16, 16)
            pm.fill(Qt.transparent)
            _transparent.append(QIcon(pm))
        return _transparent[0]

    def _mode(opt):
        if not (opt.state & QStyle.State_Enabled):
            return QIcon.Disabled
        if opt.state & QStyle.State_MouseOver:
            return QIcon.Active
        return QIcon.Normal

    def _state_of(opt):
        return QIcon.On if (opt.state & QStyle.State_On) else QIcon.Off

    class HiDpiStyle(QProxyStyle):
        _deadline_hidpi = True

        def drawControl(self, element, opt, painter, widget=None):
            if element == QStyle.CE_ToolButtonLabel:
                tb = opt
                if (isinstance(tb, QStyleOptionToolButton)
                        and not tb.icon.isNull() and not tb.text):
                    # Let the base style draw state and focus; clear the icon to avoid 1x rendering.
                    plain = QStyleOptionToolButton(tb)
                    plain.icon = QIcon()
                    super().drawControl(element, plain, painter, widget)

                    size = tb.iconSize
                    if size.isEmpty():
                        size = QRect(0, 0, 16, 16).size()
                    target = QRect(0, 0, size.width(), size.height())
                    target.moveCenter(tb.rect.center())
                    tb.icon.paint(painter, target, Qt.AlignCenter,
                                  _mode(tb), _state_of(tb))
                    return
            if element == QStyle.CE_MenuItem:
                mi = opt
                if 'menuitem' not in _logged:
                    _logged.add('menuitem')
                    try:
                        _log("CE_MenuItem rect=%s maxIconWidth=%s iconNull=%s sizes=%s dpr=%s" % (
                            mi.rect, mi.maxIconWidth, mi.icon.isNull(),
                            mi.icon.availableSizes(), painter.device().devicePixelRatio()))
                    except Exception:
                        pass
                if (isinstance(mi, QStyleOptionMenuItem)
                        and not mi.icon.isNull()):
                    # The menu centers by bitmap "physical size", pushing dpr=2 icons to the top.
                    # Use a transparent placeholder for layout, then draw the icon at logical size.
                    placeholder = QStyleOptionMenuItem(mi)
                    placeholder.icon = _blank_icon()
                    super().drawControl(element, placeholder, painter, widget)

                    size = self.pixelMetric(QStyle.PM_SmallIconSize, mi, widget)
                    if size <= 0:
                        size = 16
                    r = mi.rect
                    checkcol = max(mi.maxIconWidth, 20)
                    target = QRect(0, 0, size, size)
                    target.moveCenter(
                        QRect(r.left() + 1, r.top(), checkcol - 2, r.height()).center())
                    mi.icon.paint(painter, target, Qt.AlignCenter,
                                  _mode(mi), _state_of(mi))
                    return
            super().drawControl(element, opt, painter, widget)

    return HiDpiStyle(QApplication.style())


def install_pixmap_shim():
    """Render QPixmap(':/…svg') as a 2x bitmap.

    Deadline often reads icons directly with `QPixmap(resourcePath)` (then wraps them in QIcon
    or draws them). This returns a "natural size, dpr=1" image: on Retina, 16 px is enlarged
    with jagged edges, or 24 px is cropped into a 16 px slot. Patch QPixmap so ':/'-prefixed
    .svg files render at screen dpr as physical pixels and carry that dpr; logical size stays 16.
    """
    from PyQt5 import QtGui
    from PyQt5.QtCore import QSize
    from PyQt5.QtGui import QIcon, QGuiApplication
    from PyQt5.QtWidgets import QApplication

    if getattr(QtGui.QPixmap, '_deadline_dpr_shim', False):
        return
    Base = QtGui.QPixmap

    class QPixmap(Base):
        _deadline_dpr_shim = True

        def __init__(self, *args, **kwargs):
            path = args[0] if args and isinstance(args[0], str) else None
            Base.__init__(self, *args, **kwargs)
            if path and path.startswith(':/') and path.lower().endswith('.svg'):
                self._dl_svg_path = path
                try:
                    app = QApplication.instance() or QGuiApplication.instance()
                    dpr = app.primaryScreen().devicePixelRatio() if app else 1
                    w, h = self.width(), self.height()   # Natural size (16 logical pixels)
                    if w > 1 and h > 1:
                        # QIcon::pixmap scales by screen dpr and returns a bitmap with dpr metadata.
                        big = QIcon(path).pixmap(QSize(w, h))
                        if not big.isNull() and big.width() >= w:
                            Base.__init__(self, big)
                            if big.devicePixelRatio() < dpr:
                                self.setDevicePixelRatio(dpr)
                except Exception:
                    pass

    QtGui.QPixmap = QPixmap


def install_icon_shim():
    """Construct QIcon from the path for a QPixmap backed by an SVG resource.

    A bitmap-based QIcon uses `pixmap.size()` (physical pixels), so a 2x image makes
    menus and lists reserve 32 pt for the icon. This shifts the icon and increases row height.
    A path-based QIcon stays vector: `availableSizes()` is empty (layout uses iconSize 16),
    and Qt multiplies by dpr when rendering, giving 32 physical pixels.
    """
    from PyQt5 import QtGui

    if getattr(QtGui.QIcon, '_deadline_icon_shim', False):
        return
    Base = QtGui.QIcon
    Pixmap = QtGui.QPixmap

    class QIcon(Base):
        _deadline_icon_shim = True

        def __init__(self, *args, **kwargs):
            src = args[0] if args else None
            if isinstance(src, Pixmap):
                path = getattr(src, '_dl_svg_path', None)
                if path:
                    Base.__init__(self, path)
                    return
            Base.__init__(self, *args, **kwargs)

    QtGui.QIcon = QIcon


def install_setstyle_trap():
    """Deadline calls setStyle at startup and can replace our proxy; guard that entry point."""
    from PyQt5.QtWidgets import QApplication, QProxyStyle

    if getattr(QApplication, '_deadline_setstyle_trap', False):
        return
    orig = QApplication.setStyle
    _state['orig_set_style'] = orig

    def setStyle(*args, **kwargs):
        # QApplication.setStyle is static; instance calls pass self, so strip it first.
        if args and isinstance(args[0], QApplication):
            args = args[1:]
        orig(*args, **kwargs)
        if _state.get('wrapping'):
            return
        try:
            cur = QApplication.style()
            if getattr(cur, '_deadline_hidpi', False):
                return
            _state['wrapping'] = True
            _log("style=%s ours=%s" % (type(cur).__name__, getattr(cur,'_deadline_hidpi',False)))
            try:
                # Wrap a new style to avoid referencing the replaced base style.
                _state['style'] = make_style()
                orig(_state['style'])
                _state['done'] = True
                now = QApplication.style()
                _log("setStyle intercepted: set=%s current=%s same_object=%s" % (
                    type(_state['style']).__name__, type(now).__name__, now is _state['style']))
            finally:
                _state['wrapping'] = False
        except Exception as e:
            _log("trap failed: %r" % (e,))

    QApplication.setStyle = setStyle
    QApplication._deadline_setstyle_trap = True


_BROWSE_NAMES = {
    'repositoryPushButton',
    'dbClientCertBrowseButton',
    'proxySSLCertBrowseButton',
    'proxySSLCaCertBrowseButton',
}


def install_browse_button_sizes():
    """macOS renders 25×20 browse buttons as missing glyphs; set them to 34×26 for alignment."""
    from PyQt5.QtCore import QObject, QEvent, QTimer
    from PyQt5.QtWidgets import QApplication, QPushButton

    app = QApplication.instance()
    if app is None or getattr(app, '_deadline_browse_filter', False):
        return

    class _SizeFilter(QObject):
        def eventFilter(self, obj, ev):
            try:
                if (ev.type() in (QEvent.Show, QEvent.Polish)
                        and isinstance(obj, QPushButton)
                        and obj.objectName() in _BROWSE_NAMES
                        and not obj.property('_dl_browse_fixed')):
                    obj.setProperty('_dl_browse_fixed', True)
                    QTimer.singleShot(0, lambda w=obj: _fix(w))
            except Exception:
                pass
            return False

    def _fix(w):
        try:
            if w.minimumWidth() != 34 or w.minimumHeight() != 26 \
                    or w.maximumWidth() != 34 or w.maximumHeight() != 26:
                w.setFixedSize(34, 26)
        except Exception:
            pass

    f = _SizeFilter(app)
    app.installEventFilter(f)
    app._deadline_browse_filter = f


_qmp_state = {'tries': 0}


def patch_qmenuplus():
    """QMenuPlus draws menu items and centers them using pixmap.width() (physical pixels).

    On Retina, a 32 px icon is centered as a 32 pt square but drawn at 16 px.
    This shifts it up and left and clips it at the menu edge. Use a transparent
    placeholder for layout, then redraw the clear icon at logical size.
    """
    from PyQt5.QtCore import QRect, Qt
    from PyQt5.QtGui import QIcon
    from PyQt5.QtWidgets import QStyle, QStyleOptionMenuItem

    mod = sys.modules.get('ThinkboxUI.Commands.QMenuPlusFiles')
    cls = getattr(mod, 'QMenuPlus', None) if mod else None
    if cls is None or not hasattr(cls, 'paintAction'):
        return False
    if getattr(cls, 'paintAction', None) is not None and getattr(
            cls.paintAction, '_deadline_hidpi_patched', False):
        return True

    orig = cls.paintAction

    def paintAction(self, option, painter, widget=None):
        real = None
        drew = False
        try:
            if option is None or option.icon.isNull():
                return orig(self, option, painter, widget)
            # Do not copy option; QStyleSheetStyle needs styleObject, which a copy would lose.
            # Replace only its icon with a 16 px transparent placeholder for logical-size layout.
            real = QIcon(option.icon)   # Required: QStyleOption.icon is a write-through property.
            option.icon = blank_icon()
            orig(self, option, painter, widget)
            drew = True

            size = self.style().proxy().pixelMetric(
                QStyle.PM_SmallIconSize, option, widget) or 16
            # Match the bytecode: icon column = QRect(rect.x()+4, rect.y(), max(maxIconWidth,20),
            # rect.height()), then mirror with visualRect for RTL; center the icon in that column.
            checkcol = max(option.maxIconWidth, 20)
            column = QRect(int(option.rect.x() + 4), int(option.rect.y()),
                           int(checkcol), int(option.rect.height()))
            vcolumn = self.style().visualRect(
                option.direction, option.rect, column)
            target = QRect(0, 0, size, size)
            target.moveCenter(vcolumn.center())
            if not (option.state & QStyle.State_Enabled):
                mode = QIcon.Disabled
            elif option.state & QStyle.State_Selected:
                mode = QIcon.Active
            else:
                mode = QIcon.Normal
            state = QIcon.On if option.checked else QIcon.Off
            real.paint(painter, target, Qt.AlignCenter, mode, state)
            if 'menudraw' not in _logged:
                _logged.add('menudraw')
                _log("Menu icon redrawn at logical size rect=%s target=%s col=%s" % (
                    option.rect, target, vcolumn))
        except Exception as e:
            if 'menuerr' not in _logged:
                _logged.add('menuerr')
                _log("paintAction error: %r" % (e,))
            try:
                if real is not None:
                    option.icon = real      # Restore the real icon to avoid drawing a placeholder.
                    real = None
                if not drew:                # Skip redraw if already drawn to avoid duplicate text.
                    orig(self, option, painter, widget)
            except Exception:
                pass
        finally:
            if real is not None:
                try:
                    option.icon = real
                except Exception:
                    pass

    paintAction._deadline_hidpi_patched = True
    cls.paintAction = paintAction
    _log("QMenuPlus.paintAction patched")
    return True


_cgb_state = {'tries': 0}


def patch_collapsible_groupbox():
    """The CollapsibleGroupBox title is clipped at the last glyph.

    Its paintEvent gets the title rectangle from
    `style().proxy().subControlRect(SC_GroupBoxLabel)`. QCommonStyle measures it
    with its narrower font, while drawItemText uses the widget font. The few
    pixels of difference clip the final character. Keep the original logic and
    widen only the title rectangle to the actual text width.
    """
    from PyQt5.QtCore import QRect, Qt
    from PyQt5.QtGui import QFontMetrics, QPainter, QPalette, QPen
    from PyQt5.QtWidgets import (
        QStyle, QStyleOptionFrame, QStyleOptionGroupBox, QStylePainter,
    )

    mod = sys.modules.get('ThinkboxUI.Controls.CollapsibleGroupBox')
    cls = getattr(mod, 'CollapsibleGroupBox', None) if mod else None
    if cls is None or not hasattr(cls, 'paintEvent'):
        return False
    if getattr(cls.paintEvent, '_deadline_hidpi_patched', False):
        return True

    def paintEvent(self, event):
        painter = QStylePainter(self)
        option = QStyleOptionGroupBox()
        self.initStyleOption(option)
        proxy = self.style().proxy()
        textRect = proxy.subControlRect(
            QStyle.CC_GroupBox, option, QStyle.SC_GroupBoxLabel, self)
        checkBoxRect = proxy.subControlRect(
            QStyle.CC_GroupBox, option, QStyle.SC_GroupBoxCheckBox, self)
        if self.isChecked():
            frame = QStyleOptionFrame()
            frame.features = option.features
            frame.lineWidth = option.lineWidth
            frame.midLineWidth = option.midLineWidth
            frame.state = option.state
            frame.direction = option.direction
            frame.rect = proxy.subControlRect(
                QStyle.CC_GroupBox, option, QStyle.SC_GroupBoxFrame, self)
            proxy.drawPrimitive(QStyle.PE_FrameGroupBox, frame, painter, self)
        if len(option.text) > 0:
            # Widen with the widget font to avoid clipping by the narrower style rectangle.
            need = QFontMetrics(self.font()).width(option.text) + 2
            need = min(need, max(textRect.width(), self.width() - textRect.left()))
            if need > textRect.width():
                textRect.setWidth(need)
            painter.setPen(QPen(option.palette.windowText(), 1))
            alignment = int(option.textAlignment)
            if not proxy.styleHint(QStyle.SH_UnderlineShortcut, option, self):
                alignment |= Qt.TextHideMnemonic
            proxy.drawItemText(
                painter, textRect,
                Qt.TextShowMnemonic | Qt.AlignLeft | alignment,
                option.palette,
                bool(option.state & QStyle.State_Enabled),
                option.text, QPalette.NoRole)
        pixmap = self.minusPixmap if self.isChecked() else self.plusPixmap
        proxy.drawItemPixmap(painter, checkBoxRect, Qt.AlignLeft, pixmap)

    paintEvent._deadline_hidpi_patched = True
    cls.paintEvent = paintEvent
    _log("CollapsibleGroupBox.paintEvent patched")
    return True


_pb_state = {'tries': 0}


def patch_progress_bars():
    """Smooth the main progress bars with rounded corners, antialiasing, and thin separators.

    The original uses drawRect/drawLine with hard edges; on Retina, edges look rough
    and the 2 px gaps between segments are harsh. Keep the same inputs and status
    colors; change only the drawing method.
    """
    from PyQt5.QtCore import QRectF, Qt
    from PyQt5.QtGui import (
        QBrush, QColor, QLinearGradient, QPainter, QPainterPath,
    )

    def _rounded(rect, radius_cap=4.0):
        radius = min(rect.height() / 2.0, radius_cap)
        path = QPainterPath()
        path.addRoundedRect(rect, radius, radius)
        return path

    jpb = sys.modules.get('DeadlineMonitor.Controls.JobProgressBar')
    cls = getattr(jpb, 'JobProgressBar', None) if jpb else None
    if cls is not None and not getattr(cls.paintProgressBar, '_dl_pb', False):
        get_widths = getattr(cls, '_JobProgressBar__getSectionWidths')

        def paintProgressBar(painter, drawingRectangle, statusCounts):
            try:
                pad = 2
                left = drawingRectangle.left() + pad
                top = drawingRectangle.top() + pad
                right = drawingRectangle.right() - pad
                bottom = drawingRectangle.bottom() - pad
                width = right - left + 1
                height = bottom - top + 1
                if width < 4 or height < 3:
                    return
                widths = get_widths(statusCounts, width)
                keys = [k for k in cls.preferredOrder if k in widths]
                if not keys:
                    return
                painter.save()
                painter.setRenderHint(QPainter.Antialiasing, True)
                painter.setPen(Qt.NoPen)
                painter.setClipPath(_rounded(QRectF(left, top, width, height)))
                cur_x = left
                last = len(keys) - 1
                for i, key in enumerate(keys):
                    seg = widths[key]
                    if seg <= 0:
                        continue
                    color = cls.brushes[key].color()
                    grad = QLinearGradient(0, top, 0, top + height)
                    grad.setColorAt(0.0, color.lighter(112))
                    grad.setColorAt(1.0, color.darker(106))
                    painter.fillRect(QRectF(cur_x, top, seg, height),
                                     QBrush(grad))
                    if i != last:
                        # 1 px translucent separator instead of a full gap.
                        painter.fillRect(
                            QRectF(cur_x + seg - 1, top, 1, height),
                            QColor(0, 0, 0, 40))
                    cur_x += seg
                painter.restore()
            except Exception:
                pass

        paintProgressBar._dl_pb = True
        cls.paintProgressBar = staticmethod(paintProgressBar)

    tpb = sys.modules.get('DeadlineMonitor.Controls.TaskProgressBar')
    tcls = getattr(tpb, 'TaskProgressBar', None) if tpb else None
    if tcls is not None and not getattr(tcls.paintProgressBar, '_dl_pb', False):
        def paintTaskProgressBar(painter, drawingRectangle, progress,
                                 progressColor, backgroundColor,
                                 paddingSize=2):
            try:
                left = drawingRectangle.left() + paddingSize
                top = drawingRectangle.top() + paddingSize
                right = drawingRectangle.right() - paddingSize
                bottom = drawingRectangle.bottom() - paddingSize
                width = right - left + 1
                height = bottom - top + 1
                if width < 4 or height < 3:
                    return
                painter.save()
                painter.setRenderHint(QPainter.Antialiasing, True)
                painter.setPen(Qt.NoPen)
                track = QRectF(left, top, width, height)
                painter.setClipPath(_rounded(track))
                painter.fillRect(track, backgroundColor)
                try:
                    pct = max(0.0, min(100.0, float(progress)))
                except Exception:
                    pct = 0.0
                pw = int(round(width * pct / 100.0))
                if pw > 0:
                    painter.fillRect(QRectF(left, top, pw, height), progressColor)
                painter.restore()
            except Exception:
                pass

        paintTaskProgressBar._dl_pb = True
        tcls.paintProgressBar = staticmethod(paintTaskProgressBar)

    if (cls is not None or tcls is not None) and 'pb' not in _logged:
        _logged.add('pb')
        _log("Progress bar drawing patched")
    return cls is not None or tcls is not None


def schedule_cgb_patch():
    from PyQt5.QtCore import QTimer

    def attempt():
        if patch_collapsible_groupbox():
            return
        _cgb_state['tries'] += 1
        if _cgb_state['tries'] < 50:
            QTimer.singleShot(200, attempt)

    QTimer.singleShot(0, attempt)


def schedule_pb_patch():
    from PyQt5.QtCore import QTimer

    def attempt():
        if patch_progress_bars():
            return
        _pb_state['tries'] += 1
        if _pb_state['tries'] < 50:
            QTimer.singleShot(200, attempt)

    QTimer.singleShot(0, attempt)


def schedule_qmenuplus_patch():
    """Patch after QMenuPlusFiles is imported; retry a few times with a timer."""
    from PyQt5.QtCore import QTimer

    def attempt():
        if patch_qmenuplus():
            return
        _qmp_state['tries'] += 1
        if _qmp_state['tries'] < 50:
            QTimer.singleShot(200, attempt)

    QTimer.singleShot(0, attempt)


def rebase_stylesheet(app):
    """An application stylesheet makes Qt replace the app style with QStyleSheetStyle.

    It uses the current app style as its base when created. Install our proxy
    before setting the stylesheet so QStyleSheetStyle delegates CE_MenuItem and
    related calls to it. Reapply the stylesheet to rebuild the QSS layer on our proxy.
    """
    try:
        ss = app.styleSheet()
        if not ss:
            return False
        from PyQt5.QtWidgets import QApplication
        orig_set = _state.get('orig_set_style') or QApplication.setStyle
        app.setStyleSheet('')
        orig_set(_state['style'])
        app.setStyleSheet(ss)
        _log("Stylesheet rebuilt on proxy: current app.style=%s" % type(app.style()).__name__)
        return True
    except Exception as e:
        _log("rebase failed: %r" % (e,))
        return False


def install_if_ready(*_args):
    """Replace the style once QApplication is ready."""
    if _state['done']:
        return True
    try:
        from PyQt5.QtWidgets import QApplication
    except Exception:
        return False
    app = QApplication.instance()
    if app is None:
        return False
    try:
        install_pixmap_shim()
        install_icon_shim()
        install_setstyle_trap()
        install_browse_button_sizes()
        if _state['style'] is None:
            _state['style'] = make_style()
        app.setStyle(_state['style'])
        _state['done'] = True
        schedule_qmenuplus_patch()
        schedule_cgb_patch()
        schedule_pb_patch()
        try:
            early = [m for m in sys.modules if m.startswith(
                ('ThinkboxUI', 'DeadlineUI', 'DeadlineMonitor',
                 'DeadlineLauncher', 'DeadlineSlave'))]
            _log("UI modules imported at install: %d; sample=%s" % (
                len(early), sorted(early)[:6]))
        except Exception:
            pass
        try:
            _log("app.styleSheet full=%r" % (app.styleSheet(),))
            _log("style active: current=%s, base=%s" % (
                type(app.style()).__name__,
                type(_state['style'].baseStyle()).__name__ if hasattr(_state['style'], 'baseStyle') else '?'))
        except Exception:
            pass
        return True
    except Exception:
        return False


class _Hook:
    """Check when a Deadline UI module is imported; stop after installation."""

    def find_spec(self, fullname, path=None, target=None):
        if not _state['done'] and fullname.startswith(_PREFIXES):
            install_if_ready()
        if fullname in ('DeadlineMonitor.Controls.JobProgressBar',
                        'DeadlineMonitor.Controls.TaskProgressBar'):
            from PyQt5.QtCore import QTimer
            QTimer.singleShot(0, patch_progress_bars)
        return None


def install():
    if _state['hook'] is None:
        _state['hook'] = _Hook()
        sys.meta_path.insert(0, _state['hook'])
    # Replace QPixmap / QIcon before importing any Deadline UI modules:
    # They bind the classes at import time, so replacing them later has no effect.
    try:
        install_pixmap_shim()
        install_icon_shim()
    except Exception:
        pass
    install_if_ready()
