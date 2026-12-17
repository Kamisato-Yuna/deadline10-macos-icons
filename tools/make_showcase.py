"""Generate the README showcase: source bitmaps vs vector replacements (offscreen, no GUI)."""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rcc import Rcc
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import Qt, QRectF, QByteArray, QPointF
from PyQt5.QtGui import (QPixmap, QImage, QPainter, QColor, QFont, QPainterPath,
                         QLinearGradient, QPen, QBrush, QFontMetrics)
from PyQt5.QtSvg import QSvgRenderer

app = QApplication(sys.argv[:1])
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ORIG = os.environ.get('ORIG_THINKBOX_PYC', '/path/to/orig-ThinkboxResources.pyc')
OUT = os.path.join(ROOT, 'docs', 'images')
os.makedirs(OUT, exist_ok=True)
MAN = json.load(open(os.path.join(ROOT, 'manifest.json')))

def svg_bytes(name):
    for it in MAN['files']['ThinkboxResources.pyc']:
        if it['to'] == name:
            return open(os.path.join(ROOT, 'assets', it['asset']), 'rb').read()
    raise KeyError(name)

PICK_SRC = ['Add', 'Archive_16', 'Balancer_16', 'Cloud_16', 'Copy_16', 'Delete_16',
            'Settings_16', 'Info_16', 'Warning_16', 'Search_16', 'Play_16', 'Stop_16']

def render_svg(data, size):
    pm = QPixmap(size, size); pm.fill(Qt.transparent)
    r = QSvgRenderer(QByteArray(data)); p = QPainter(pm)
    r.render(p, QRectF(0, 0, size, size)); p.end(); return pm

def panel_icons():
    cell, pad, gap = 96, 32, 16
    cols = 6
    rows_per_mode = 2
    header = 110
    mode_h = 26 + rows_per_mode * (cell + gap) + 30
    W = pad * 2 + cols * cell + (cols - 1) * gap
    H = header + mode_h * 2 + pad
    img = QImage(W, H, QImage.Format_ARGB32); img.fill(QColor('#1e1e21'))
    p = QPainter(img); p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
    p.setFont(QFont('Helvetica Neue', 19, QFont.DemiBold)); p.setPen(QColor('#f5f5f7'))
    p.drawText(QRectF(pad, 20, W - 2 * pad, 30), Qt.AlignLeft, 'Toolbar & menu icons · 2x Retina')
    p.setFont(QFont('Helvetica Neue', 13)); p.setPen(QColor('#9a9aa2'))
    p.drawText(QRectF(pad, 54, W - 2 * pad, 24), Qt.AlignLeft,
               'Top: stock 16 px bitmaps upscaled.  Bottom: vector assets from this pack.')
    orig = {e['name']: e['payload'] for e in Rcc(ORIG).entries}
    y = header
    for mode in ('before', 'after'):
        p.setPen(QColor('#8e8e93' if mode == 'before' else '#34c759'))
        p.setFont(QFont('Helvetica Neue', 12, QFont.Bold))
        p.drawText(QRectF(pad, y, 300, 20), Qt.AlignLeft, 'BEFORE' if mode == 'before' else 'AFTER')
        top = y + 26
        for i, n in enumerate(PICK_SRC):
            x = pad + (i % cols) * (cell + gap)
            yy = top + (i // cols) * (cell + gap)
            if mode == 'before':
                key = [k for k in orig if k.endswith('/%s.png' % n)]
                if not key: continue
                pm = QPixmap(); pm.loadFromData(orig[key[0]])
                if pm.isNull(): continue
                p.drawPixmap(QRectF(x, yy, cell, cell), pm, QRectF(pm.rect()))
            else:
                key = [k for k in MAN['files']['ThinkboxResources.pyc'] if k['from'].endswith('/%s.png' % n)]
                if not key: continue
                data = open(os.path.join(ROOT, 'assets', key[0]['asset']), 'rb').read()
                p.drawPixmap(x, yy, render_svg(data, cell))
        y += mode_h
    p.end(); img.save(os.path.join(OUT, 'icons.png'))

def panel_dock():
    W, H = 820, 268
    img = QImage(W, H, QImage.Format_ARGB32); img.fill(QColor('#f5f5f7'))
    p = QPainter(img); p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
    orig = {e['name']: e['payload'] for e in Rcc(os.environ.get('ORIG_DEADLINE_PYC', '/path/to/orig-DeadlineResources.pyc')).entries}
    key = [k for k in orig if k.endswith('Deadline_Monitor_48.ico')][0]
    pmb = QPixmap(); pmb.loadFromData(orig[key])
    icon = QPixmap(os.path.join(ROOT, 'icons', 'monitor-icon.png'))
    for i, (pm, label, col) in enumerate(((pmb, 'BEFORE · 48 px source', '#999'),
                                          (icon, 'AFTER · vector-crisp 1024 px', '#0a7d32'))):
        x = 90 + i * 400
        p.drawPixmap(QRectF(x, 40, 180, 180), pm, QRectF(pm.rect()))
        p.setPen(QColor(col)); p.setFont(QFont('Helvetica Neue', 14, QFont.Bold))
        p.drawText(QRectF(x - 40, 234, 300, 24), Qt.AlignCenter, label)
    p.end(); img.save(os.path.join(OUT, 'dock.png'))

def bar(p, rect, segs, rounded):
    p.setRenderHint(QPainter.Antialiasing, rounded)
    if rounded:
        path = QPainterPath(); path.addRoundedRect(rect, rect.height() / 2, rect.height() / 2)
        p.save(); p.setClipPath(path)
        x = rect.left()
        for color, frac in segs:
            w = rect.width() * frac
            g = QLinearGradient(0, rect.top(), 0, rect.bottom())
            c = QColor(color); g.setColorAt(0, c.lighter(112)); g.setColorAt(1, c.darker(106))
            p.fillRect(QRectF(x, rect.top(), w, rect.height()), QBrush(g)); x += w
            if x < rect.right():
                p.setPen(QPen(QColor(0, 0, 0, 40), 1)); p.drawLine(QPointF(x, rect.top()), QPointF(x, rect.bottom()))
        p.restore()
    else:
        x = rect.left()
        for color, frac in segs:
            w = rect.width() * frac
            p.fillRect(QRectF(x, rect.top(), max(w - 2, 0), rect.height()), QColor(color)); x += w

def panel_progress():
    W, H = 760, 300
    img = QImage(W, H, QImage.Format_ARGB32); img.fill(QColor('#1e1e21'))
    p = QPainter(img); p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
    segs = [('#8e8e93', .18), ('#f2c14e', .12), ('#4a90d9', .42), ('#34c759', .21), ('#ff3b30', .07)]
    p.setFont(QFont('Helvetica Neue', 13, QFont.Bold))
    for i, (label, rounded, col) in enumerate((('BEFORE · hard edges, 2 px gaps', False, '#9a9aa2'),
                                               ('AFTER · rounded, 1 px separators, vertical gradient', True, '#34c759'))):
        y = 60 + i * 120
        p.setPen(QColor(col)); p.drawText(QRectF(60, y - 34, 640, 22), Qt.AlignLeft, label)
        rect = QRectF(60, y, 640, 26)
        bg = QRectF(rect); bg.adjust(0, 0, 0, 0)
        p.setPen(Qt.NoPen); p.setBrush(QColor('#3a3a3f')); p.drawRoundedRect(bg, 13, 13) if rounded else p.drawRect(bg)
        bar(p, rect, segs, rounded)
    p.end(); img.save(os.path.join(OUT, 'progress.png'))

panel_icons(); panel_dock(); panel_progress()
print('saved to', OUT)
