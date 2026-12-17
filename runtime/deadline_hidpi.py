"""让 Deadline 的工具栏图标按 Retina 物理像素绘制。

Qt 5.12 的 QCommonStyle 在画 CE_ToolButtonLabel 时调用 QIcon::pixmap(iconSize)，
这个重载把 devicePixelRatio 写死成 1 —— 16pt 的图标先栅格化成 16px，
再被画笔放大 2 倍，Retina 下就是满屏方块台阶。
这里改用 QIcon::paint()，它会把当前 painter 的 dpr 传下去，直接按 32px 渲染。

模块导入是零成本的（不碰 Qt）；真正的 Qt 导入只在应用起来后发生一次。
删掉 sitecustomize.py 里的 install() 调用即可完全还原。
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
    """16×16 全透明占位图标（模块级，供 QMenuPlus 补丁复用）。"""
    from PyQt5.QtCore import Qt
    from PyQt5.QtGui import QIcon, QPixmap

    if not _blank_icons:
        pm = QPixmap(16, 16)
        pm.fill(Qt.transparent)
        _blank_icons.append(QIcon(pm))
    return _blank_icons[0]


def make_style():
    """构造 HiDpiStyle 实例（用于测试或手动安装）。"""
    from PyQt5.QtCore import QRect, Qt
    from PyQt5.QtGui import QIcon
    from PyQt5.QtWidgets import (
        QApplication, QProxyStyle, QStyle, QStyleOptionMenuItem,
        QStyleOptionToolButton,
    )
    from PyQt5.QtGui import QPixmap

    _transparent = []

    def _blank_icon():
        """16×16 全透明的占位图标：只为让原样式把图标位留出来。"""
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
                    # 背景、按下态、焦点框交给原样式，icon 置空免得它按 1x 画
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
                    # 原样式的菜单布局用位图"物理尺寸"算居中，dpr=2 的图会被顶到上沿，
                    # 所以先用透明占位图让它摆好文字，再自己按逻辑尺寸画图标。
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
    """让 QPixmap(':/…svg') 拿到 2x 位图。

    Deadline 大量用 `QPixmap(资源路径)` 直接取图标（再包成 QIcon 或自己画），
    这条路拿的是"自然尺寸、dpr=1"的图：Retina 下要么按 16px 放大出现锯齿，
    要么把 24px 的图裁进 16px 的槽。这里给 QPixmap 打补丁：凡是 ':/' 开头的
    .svg，按屏幕 dpr 渲染成物理像素位图并标上 dpr，逻辑尺寸仍是 16。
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
                    w, h = self.width(), self.height()   # 自然尺寸（16，逻辑像素）
                    if w > 1 and h > 1:
                        # QIcon::pixmap 会自己乘屏幕 dpr，返回的位图已带 dpr
                        big = QIcon(path).pixmap(QSize(w, h))
                        if not big.isNull() and big.width() >= w:
                            Base.__init__(self, big)
                            if big.devicePixelRatio() < dpr:
                                self.setDevicePixelRatio(dpr)
                except Exception:
                    pass

    QtGui.QPixmap = QPixmap


def install_icon_shim():
    """`QIcon(来自 svg 资源的 QPixmap)` 改成按路径构造。

    QIcon 按位图构造时只认 `pixmap.size()`（物理像素），于是 2x 位图会让
    菜单/列表把图标列算成 32pt —— 图标被顶偏、行高也变。按路径构造的 QIcon
    是矢量的：`availableSizes()` 为空（布局按 iconSize 16 算），
    而取图时 Qt 自己乘 dpr，正好是 32 物理像素。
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
    """Deadline 启动后会自己 setStyle，把我们装的代理顶掉；这里守住这个入口。"""
    from PyQt5.QtWidgets import QApplication, QProxyStyle

    if getattr(QApplication, '_deadline_setstyle_trap', False):
        return
    orig = QApplication.setStyle
    _state['orig_set_style'] = orig

    def setStyle(*args, **kwargs):
        # QApplication.setStyle 是静态方法：实例调用时 Python 会把 self 塞进来，先剥掉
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
            _log("trap: 当前=%s 是否我们=%s" % (type(cur).__name__, getattr(cur,'_deadline_hidpi',False)))
            try:
                # 用新样式重新包一层，避免继续引用已经被替换掉的旧 base
                _state['style'] = make_style()
                orig(_state['style'])
                _state['done'] = True
                now = QApplication.style()
                _log("setStyle 被接管: 设的是 %s, 现在是 %s (同一个对象=%s)" % (
                    type(_state['style']).__name__, type(now).__name__, now is _state['style']))
            finally:
                _state['wrapping'] = False
        except Exception as e:
            _log("trap 失败: %r" % (e,))

    QApplication.setStyle = setStyle
    QApplication._deadline_setstyle_trap = True


_BROWSE_NAMES = {
    'repositoryPushButton',
    'dbClientCertBrowseButton',
    'proxySSLCertBrowseButton',
    'proxySSLCaCertBrowseButton',
}


def install_browse_button_sizes():
    """浏览按钮在 25×20 时被 macOS 原生样式画坏（显示成缺字形）；统一成固定 34×26，保证一列对齐。"""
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
    """QMenuPlus 自己画菜单项，用 pixmap.width()（物理像素）算居中。

    Retina 下 32px 的图会被当成 32pt 的方框去居中，实际只画 16 → 图标整体上移、
    左移，并被菜单左边缘裁掉。这里先让原实现用透明占位图排好版，再按逻辑尺寸
    重新画一遍清晰图标。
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
            # 不拷贝 option（QStyleSheetStyle 依赖 styleObject，拷贝会丢），
            # 只把 icon 换成 16px 透明占位，让原实现按逻辑尺寸排好版面。
            real = QIcon(option.icon)   # 必须拷贝：QStyleOption 的 icon 是写穿透的
            option.icon = blank_icon()
            orig(self, option, painter, widget)
            drew = True

            size = self.style().proxy().pixelMetric(
                QStyle.PM_SmallIconSize, option, widget) or 16
            # 与字节码一致：图标列 = QRect(rect.x()+4, rect.y(), max(maxIconWidth,20),
            # rect.height())，再经 visualRect 做 RTL 镜像；图标居中于该列。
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
                _log("菜单图标已按逻辑尺寸重绘 rect=%s target=%s col=%s" % (
                    option.rect, target, vcolumn))
        except Exception as e:
            if 'menuerr' not in _logged:
                _logged.add('menuerr')
                _log("paintAction 异常: %r" % (e,))
            try:
                if real is not None:
                    option.icon = real      # 还原真图标再兜底，免得画成占位
                    real = None
                if not drew:                # 已画过就不再重画，避免文字叠两层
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
    _log("QMenuPlus.paintAction 已接管")
    return True


_cgb_state = {'tries': 0}


def patch_collapsible_groupbox():
    """CollapsibleGroupBox 的标题被裁掉最后一个字形。

    它的 paintEvent 用 `style().proxy().subControlRect(SC_GroupBoxLabel)` 拿标题
    矩形，QCommonStyle 按它自己的字体量宽（比控件字体窄），而 drawItemText 用的是
    控件字体 —— 差的几个像素就把尾字切了。这里照原逻辑重画，只把标题矩形放宽到
    真实文本宽度。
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
            # 标题按控件字体放宽，避免尾字被 style 的窄矩形裁掉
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
    _log("CollapsibleGroupBox.paintEvent 已接管")
    return True


_pb_state = {'tries': 0}


def patch_progress_bars():
    """把关注度最高的两处进度条改平滑：圆角 + 抗锯齿 + 段间细缝。

    原实现用 drawRect/drawLine 硬边填色，Retina 下边缘发毛、段间 2px 空隙很生硬。
    这里保持同样的入参和状态配色，只换绘制方式。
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
                        # 1px 半透明分隔线，代替整块间隙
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
        _log("进度条绘制已接管")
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
    """QMenuPlusFiles 导入后再补丁；用定时器重试几次。"""
    from PyQt5.QtCore import QTimer

    def attempt():
        if patch_qmenuplus():
            return
        _qmp_state['tries'] += 1
        if _qmp_state['tries'] < 50:
            QTimer.singleShot(200, attempt)

    QTimer.singleShot(0, attempt)


def rebase_stylesheet(app):
    """应用级样式表会让 Qt 用 QStyleSheetStyle 顶掉 app style。

    它在创建时把"当时的 app style"当作 base，所以只要在设置样式表之前先装好
    我们的代理，QStyleSheetStyle 就会把 CE_MenuItem 之类委派给我们。
    这里重放一次样式表，把 QSS 层重建在我们代理之上。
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
        _log("样式表已重建在代理之上: 现在的 app.style=%s" % type(app.style()).__name__)
        return True
    except Exception as e:
        _log("rebase 失败: %r" % (e,))
        return False


def install_if_ready(*_args):
    """QApplication 已就绪就把样式换掉，只换一次。"""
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
            _log("install 时刻已导入 UI 模块 %d 个: %s" % (
                len(early), sorted(early)[:6]))
        except Exception:
            pass
        try:
            _log("app.styleSheet 完整=%r" % (app.styleSheet(),))
            _log("style 生效: 现在是 %s, base=%s" % (
                type(app.style()).__name__,
                type(_state['style'].baseStyle()).__name__ if hasattr(_state['style'], 'baseStyle') else '?'))
        except Exception:
            pass
        return True
    except Exception:
        return False


class _Hook:
    """Deadline 的 UI 模块被导入时顺手检查一次，装上后就不再管。"""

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
    # 必须在任何 Deadline UI 模块导入之前替换 QPixmap / QIcon：
    # 这些模块 import 时就把类绑进自己的全局，之后再换对它无效。
    try:
        install_pixmap_shim()
        install_icon_shim()
    except Exception:
        pass
    install_if_ready()
