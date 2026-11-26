import os
import sys
import json
import math
import time
import hmac
import asyncio
import ctypes
import hashlib
import secrets
import re
import queue
import shutil
import subprocess
import webbrowser
import platform
import traceback
from pathlib import Path
from datetime import datetime, timezone

import psutil
from PySide6.QtCore import (
    Qt, QObject, QThread, Signal, QTimer, QTime, QDate, QLocale, QRectF, QPointF, QPoint, QFileInfo,
    QPropertyAnimation, QEasingCurve, Property, QProcess,
)
from PySide6.QtGui import (
    QPainter, QColor, QPen, QPixmap, QPainterPath, QFont, QFontDatabase, QFontMetrics, QAction,
)
from PySide6.QtWidgets import (
    QApplication, QWidget, QLabel, QHBoxLayout, QVBoxLayout, QGridLayout, QMenu, QSizePolicy, QFrame,
    QGraphicsOpacityEffect, QLineEdit, QPushButton, QCheckBox, QPlainTextEdit, QStackedWidget, QFileDialog,
    QScrollArea, QColorDialog, QFileIconProvider,
)

APP_DIR = Path.home() / "Library" / "Application Support" / "ElgrandeTopBar"
PROFILE_FILE = APP_DIR / "profile.json"
AVATAR_FILE = APP_DIR / "avatar.png"
NOTES_FILE = APP_DIR / "notes.txt"
SETTINGS_FILE = APP_DIR / "settings.json"

BAR_W, BAR_H = 650, 62
EXP_W, EXP_H = 680, 384
RADIUS = 16
ANIM_MS = 220
DIM_ALPHA = 145
BG, BORDER, FG, MUTED, SURFACE = "#0f0f0f", "#262626", "#f5f5f5", "#8a8a8a", "#1c1c1c"
TILE = "#181818"
ACCENT, ON_ACCENT = "#f5f5f5", "#0a0a0a"
HOVER, BORDER_HI = "#202020", "#3a3a3a"
BG_SOLID = "#0f0f0f"
ERROR = "#ff6b6b"
GLYPH_CLOSE = "close"
GLYPH_POWER = "power"
GLYPH_TRASH = "trash"
GLYPH_TASKMGR = "activity"
GLYPH_SPEAKERS = "speakers"
GLYPH_BOLT = "bolt"
GLYPH_PROFILE = "profile"
GLYPH_LOCK = "lock"
GLYPH_RESET = "reset"
GLYPH_CAMERA = "camera"
GLYPH_FOLDER = "folder"
GLYPH_SETTINGS = "settings"
GLYPH_WIFI = "wifi"
GLYPH_MONITOR = "monitor"
GLYPH_APP = "app"
GLYPH_GLOBE = "globe"
GLYPH_ADD = "add"
GLYPH_MUTE = "mute"
GLYPH_VOL = ["vol0", "vol1", "vol2", "vol3"]
GLYPH_MUSIC = "music"
GLYPH_PREV = "prev"
GLYPH_NEXT = "next"
GLYPH_PLAY = "play"
GLYPH_PAUSE = "pause"


def make_font(families, px, weight=QFont.Weight.Normal):
    f = QFont()
    f.setFamilies(families)
    f.setPixelSize(px)
    f.setWeight(weight)
    f.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
    return f


def icon_family():
    available = set(QFontDatabase.families())
    for fam in ("Segoe Fluent Icons", "Segoe MDL2 Assets"):
        if fam in available:
            return fam
    return "Segoe UI Symbol"


def to_seconds(value):
    if value is None:
        return 0.0
    if hasattr(value, "total_seconds"):
        return value.total_seconds()
    if hasattr(value, "duration"):
        return value.duration / 1e7
    return float(value) / 1e7


def fmt_uptime(seconds):
    minutes = int(seconds // 60)
    days, minutes = divmod(minutes, 1440)
    hours, minutes = divmod(minutes, 60)
    return f"{days}d {hours}h {minutes}m" if days else f"{hours}h {minutes}m"


def osa(script):
    try:
        subprocess.Popen(["osascript", "-e", script], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        traceback.print_exc()


def osa_result(script, timeout=4):
    try:
        r = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=timeout)
    except Exception:
        return None
    return r.stdout.strip() if r.returncode == 0 else None


def open_target(target, *args):
    cmd = ["open", target]
    if args:
        cmd = ["open", "-a", target, "--args", *args]
    subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def open_app_named(*names):
    for name in names:
        if subprocess.run(["open", "-a", name], capture_output=True).returncode == 0:
            return True
    return False


def mac_window_setup(widget, level=None):
    try:
        import objc

        view = objc.objc_object(c_void_p=int(widget.winId()))
        win = view.window()
        if win is None:
            return
        win.setHidesOnDeactivate_(False)
        win.setCollectionBehavior_((1 << 0) | (1 << 4) | (1 << 8))
        if level is not None:
            win.setLevel_(level)
        win.orderFrontRegardless()
    except Exception:
        widget.raise_()


def set_topmost(widget, level=25):
    mac_window_setup(widget, level)


def empty_recycle_bin():
    r = subprocess.run(
        ["osascript", "-e", 'tell application "Finder" to empty trash'],
        capture_output=True, text=True, timeout=30,
    )
    return 0 if r.returncode == 0 else 1


def open_audio_output_picker():
    for target in (
        "x-apple.systempreferences:com.apple.Sound-Settings.extension",
        "/System/Library/PreferencePanes/Sound.prefPane",
    ):
        if subprocess.run(["open", target], capture_output=True).returncode == 0:
            return


def _pt(r, x, y):
    return QPointF(r.x() + x * r.width(), r.y() + y * r.height())


def _rc(r, x, y, w, h):
    return QRectF(r.x() + x * r.width(), r.y() + y * r.height(), w * r.width(), h * r.height())


def _poly(p, r, pts, fill=True):
    path = QPainterPath()
    path.moveTo(_pt(r, *pts[0]))
    for pt in pts[1:]:
        path.lineTo(_pt(r, *pt))
    path.closeSubpath()
    if fill:
        p.fillPath(path, p.pen().color())
    else:
        p.drawPath(path)


def _line(p, r, *pts):
    for a, b in zip(pts, pts[1:]):
        p.drawLine(_pt(r, *a), _pt(r, *b))


def _arc(p, r, cx, cy, rad, start, span):
    p.drawArc(_rc(r, cx - rad, cy - rad, 2 * rad, 2 * rad), int(start * 16), int(span * 16))


def _dot(p, r, cx, cy, rad):
    p.save()
    p.setBrush(p.pen().color())
    p.setPen(Qt.PenStyle.NoPen)
    p.drawEllipse(_pt(r, cx, cy), rad * r.width(), rad * r.height())
    p.restore()


def _speaker(p, r):
    _poly(p, r, [(0.08, 0.38), (0.26, 0.38), (0.48, 0.18), (0.48, 0.82), (0.26, 0.62), (0.08, 0.62)])


def _icon_volume(level):
    def draw(p, r):
        _speaker(p, r)
        for i in range(level):
            _arc(p, r, 0.48, 0.5, 0.16 + i * 0.13, -45, 90)
    return draw


def _icon_mute(p, r):
    _speaker(p, r)
    _line(p, r, (0.64, 0.38), (0.88, 0.62))
    _line(p, r, (0.88, 0.38), (0.64, 0.62))


def _icon_gear(p, r):
    _arc(p, r, 0.5, 0.5, 0.13, 0, 360)
    _arc(p, r, 0.5, 0.5, 0.29, 0, 360)
    for i in range(8):
        a = math.radians(i * 45)
        _line(p, r, (0.5 + 0.29 * math.cos(a), 0.5 + 0.29 * math.sin(a)),
              (0.5 + 0.41 * math.cos(a), 0.5 + 0.41 * math.sin(a)))


ICONS = {
    "play": lambda p, r: _poly(p, r, [(0.3, 0.18), (0.82, 0.5), (0.3, 0.82)]),
    "pause": lambda p, r: (p.fillRect(_rc(r, 0.24, 0.18, 0.17, 0.64), p.pen().color()),
                           p.fillRect(_rc(r, 0.59, 0.18, 0.17, 0.64), p.pen().color())),
    "prev": lambda p, r: (_line(p, r, (0.2, 0.2), (0.2, 0.8)), _poly(p, r, [(0.82, 0.2), (0.3, 0.5), (0.82, 0.8)])),
    "next": lambda p, r: (_line(p, r, (0.8, 0.2), (0.8, 0.8)), _poly(p, r, [(0.18, 0.2), (0.7, 0.5), (0.18, 0.8)])),
    "vol0": _icon_volume(0),
    "vol1": _icon_volume(1),
    "vol2": _icon_volume(2),
    "vol3": _icon_volume(3),
    "mute": _icon_mute,
    "music": lambda p, r: (_line(p, r, (0.62, 0.72), (0.62, 0.16), (0.86, 0.26)), _dot(p, r, 0.48, 0.74, 0.15)),
    "close": lambda p, r: (_line(p, r, (0.24, 0.24), (0.76, 0.76)), _line(p, r, (0.76, 0.24), (0.24, 0.76))),
    "power": lambda p, r: (_arc(p, r, 0.5, 0.55, 0.32, 125, 290), _line(p, r, (0.5, 0.12), (0.5, 0.48))),
    "trash": lambda p, r: (_line(p, r, (0.16, 0.26), (0.84, 0.26)),
                           _line(p, r, (0.4, 0.26), (0.4, 0.14), (0.6, 0.14), (0.6, 0.26)),
                           _poly(p, r, [(0.26, 0.26), (0.32, 0.86), (0.68, 0.86), (0.74, 0.26)], fill=False)),
    "activity": lambda p, r: _line(p, r, (0.08, 0.55), (0.3, 0.55), (0.4, 0.25), (0.56, 0.78), (0.66, 0.48), (0.92, 0.48)),
    "speakers": lambda p, r: (p.drawRoundedRect(_rc(r, 0.24, 0.1, 0.52, 0.8), 0.08 * r.width(), 0.08 * r.width()),
                              _arc(p, r, 0.5, 0.62, 0.14, 0, 360), _dot(p, r, 0.5, 0.28, 0.05)),
    "bolt": lambda p, r: _poly(p, r, [(0.6, 0.06), (0.22, 0.56), (0.48, 0.56), (0.38, 0.94), (0.78, 0.42), (0.52, 0.42)]),
    "profile": lambda p, r: (_arc(p, r, 0.5, 0.34, 0.17, 0, 360), p.drawArc(_rc(r, 0.18, 0.6, 0.64, 0.56), 0, 180 * 16)),
    "lock": lambda p, r: (p.drawRoundedRect(_rc(r, 0.2, 0.44, 0.6, 0.44), 0.06 * r.width(), 0.06 * r.width()),
                          p.drawArc(_rc(r, 0.32, 0.14, 0.36, 0.5), 0, 180 * 16),
                          _line(p, r, (0.32, 0.39), (0.32, 0.44)), _line(p, r, (0.68, 0.39), (0.68, 0.44))),
    "reset": lambda p, r: (_arc(p, r, 0.5, 0.52, 0.32, 70, 290),
                           _line(p, r, (0.42, 0.08), (0.6, 0.2), (0.44, 0.32))),
    "camera": lambda p, r: (p.drawRoundedRect(_rc(r, 0.08, 0.3, 0.84, 0.56), 0.08 * r.width(), 0.08 * r.width()),
                            _line(p, r, (0.34, 0.3), (0.4, 0.18), (0.6, 0.18), (0.66, 0.3)),
                            _arc(p, r, 0.5, 0.58, 0.16, 0, 360)),
    "folder": lambda p, r: _poly(p, r, [(0.08, 0.22), (0.4, 0.22), (0.48, 0.32), (0.92, 0.32), (0.92, 0.82), (0.08, 0.82)], fill=False),
    "settings": _icon_gear,
    "wifi": lambda p, r: (_arc(p, r, 0.5, 0.8, 0.2, 45, 90), _arc(p, r, 0.5, 0.8, 0.4, 45, 90),
                          _arc(p, r, 0.5, 0.8, 0.6, 45, 90), _dot(p, r, 0.5, 0.8, 0.06)),
    "monitor": lambda p, r: (p.drawRoundedRect(_rc(r, 0.08, 0.16, 0.84, 0.54), 0.06 * r.width(), 0.06 * r.width()),
                             _line(p, r, (0.5, 0.7), (0.5, 0.84)), _line(p, r, (0.32, 0.86), (0.68, 0.86))),
    "app": lambda p, r: (p.drawRoundedRect(_rc(r, 0.16, 0.16, 0.68, 0.68), 0.16 * r.width(), 0.16 * r.width()),
                         _dot(p, r, 0.5, 0.5, 0.1)),
    "globe": lambda p, r: (_arc(p, r, 0.5, 0.5, 0.4, 0, 360), p.drawEllipse(_rc(r, 0.33, 0.1, 0.34, 0.8)),
                           _line(p, r, (0.1, 0.5), (0.9, 0.5))),
    "add": lambda p, r: (_line(p, r, (0.5, 0.18), (0.5, 0.82)), _line(p, r, (0.18, 0.5), (0.82, 0.5))),
}


def paint_glyph(p, rect, glyph, size=None):
    rect = QRectF(rect)
    fn = ICONS.get(glyph)
    if fn is None:
        p.drawText(rect, Qt.AlignmentFlag.AlignCenter, glyph)
        return
    px = p.font().pixelSize()
    s = float(size or (px if px > 0 else 14)) * 1.1
    s = min(s, rect.width(), rect.height())
    r = QRectF(rect.center().x() - s / 2, rect.center().y() - s / 2, s, s)
    color = p.pen().color()
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(color, max(1.3, s / 11))
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)
    fn(p, r)
    p.restore()


def fmt_time(seconds):
    s = max(0, int(seconds))
    h, rem = divmod(s, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


class SystemVolume(QObject):
    updated = Signal(int, bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.last = 50
        self._muted = False
        self._proc = None
        self.available = True

    def refresh(self, max_age=0):
        pass

    def poll(self):
        if self._proc is not None and self._proc.state() != QProcess.ProcessState.NotRunning:
            return
        self._proc = QProcess(self)
        self._proc.finished.connect(self._done)
        self._proc.start("osascript", ["-e", "get volume settings"])

    def _done(self):
        if self._proc is None:
            return
        out = bytes(self._proc.readAllStandardOutput()).decode("utf-8", "ignore")
        vol = re.search(r"output volume:(\d+)", out)
        muted = re.search(r"output muted:(true|false)", out)
        self.available = vol is not None
        if vol:
            self.last = int(vol.group(1))
        if muted:
            self._muted = muted.group(1) == "true"
        self.updated.emit(self.last, self._muted)

    def get(self):
        return self.last

    def muted(self):
        return self._muted

    def set(self, value):
        self.last = max(0, min(100, int(value)))
        osa(f"set volume output volume {self.last}")

    def set_muted(self, muted):
        self._muted = bool(muted)
        osa(f"set volume {'with' if muted else 'without'} output muted")


SPOTIFY_QUERY = """tell application "Spotify"
if player state is stopped then return "stopped"
set t to current track
return (name of t) & linefeed & (artist of t) & linefeed & ((duration of t) / 1000) & linefeed & (player position) & linefeed & (player state as string) & linefeed & (artwork url of t)
end tell"""

MUSIC_QUERY = """tell application "Music"
if player state is stopped then return "stopped"
set t to current track
return (name of t) & linefeed & (artist of t) & linefeed & (duration of t) & linefeed & (player position) & linefeed & (player state as string) & linefeed & ""
end tell"""

PLAYERS = (("Spotify", SPOTIFY_QUERY), ("Music", MUSIC_QUERY))


def _num(text):
    try:
        return float(text.strip().replace(",", "."))
    except ValueError:
        return 0.0


class MediaWorker(QThread):
    track = Signal(str, str, object)
    timeline = Signal(float, float, bool)

    def __init__(self, interval=1.0):
        super().__init__()
        self.interval = interval
        self._running = True
        self._commands = queue.Queue()
        self.player = None
        self.last_track = None
        self.last_timeline = None

    def _emit_track(self, title, artist, thumb):
        self.last_track = (title, artist, thumb)
        self.track.emit(title, artist, thumb)

    def _emit_timeline(self, position, duration, playing):
        self.last_timeline = (position, duration, playing, time.monotonic())
        self.timeline.emit(position, duration, playing)

    def stop(self):
        self._running = False
        self._commands.put(None)

    def command(self, name, arg=None):
        self._commands.put((name, arg))

    def _running_players(self):
        names = set()
        for proc in psutil.process_iter(["name"]):
            try:
                names.add(proc.info["name"])
            except Exception:
                pass
        return [(app, script) for app, script in PLAYERS if app in names]

    def _query(self):
        results = []
        for app, script in self._running_players():
            out = osa_result(script)
            if not out or out == "stopped":
                continue
            parts = out.split("\n")
            if len(parts) < 6:
                continue
            title, artist, duration, position, state, art = parts[:6]
            results.append((app, title, artist, _num(duration), _num(position), state.strip() == "playing", art.strip()))
        if not results:
            return None
        results.sort(key=lambda r: (not r[5], r[0] != self.player))
        return results[0]

    def _artwork(self, app, hint):
        try:
            if app == "Spotify" and hint.startswith("http"):
                import urllib.request

                with urllib.request.urlopen(hint, timeout=4) as resp:
                    return resp.read()
            if app == "Music":
                out = osa_result('tell application "Music" to get data of artwork 1 of current track', timeout=6)
                m = re.search(r"«data \w{4}([0-9A-Fa-f]+)»", out or "")
                if m:
                    return bytes.fromhex(m.group(1))
        except Exception:
            pass
        return b""

    def _run_command(self, name, arg):
        app = self.player
        if not app:
            return
        if name == "seek":
            action = f"set player position to {float(arg):.2f}"
        else:
            action = {"toggle": "playpause", "next": "next track", "prev": "previous track"}.get(name)
        if action:
            osa_result(f'tell application "{app}" to {action}')

    def run(self):
        last_key, last_thumb = None, b""
        while self._running:
            try:
                state = self._query()
                if state is None:
                    self.player = None
                    if last_key is not None:
                        last_key, last_thumb = None, b""
                        self._emit_track("", "", b"")
                        self._emit_timeline(0.0, 0.0, False)
                else:
                    app, title, artist, duration, position, playing, art = state
                    self.player = app
                    key = (app, title, artist)
                    if key != last_key or (not last_thumb and art):
                        thumb = self._artwork(app, art)
                        if key != last_key or thumb != last_thumb:
                            last_key, last_thumb = key, thumb
                            self._emit_track(title, artist, thumb)
                    self._emit_timeline(min(position, duration) if duration else position, duration, playing)
            except Exception:
                traceback.print_exc()
            try:
                cmd = self._commands.get(timeout=self.interval)
            except queue.Empty:
                continue
            if cmd is None:
                break
            self._run_command(*cmd)
            time.sleep(0.15)


class ElideLabel(QLabel):
    def __init__(self, text=""):
        super().__init__()
        self._full = text
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.setMinimumWidth(1)
        self._elide()

    def setFullText(self, text):
        self._full = text
        self.setToolTip(text)
        self._elide()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._elide()

    def _elide(self):
        self.setText(self.fontMetrics().elidedText(self._full, Qt.TextElideMode.ElideRight, max(1, self.width())))


class CoverLabel(QLabel):
    SIZE, CORNER = 32, 7

    def __init__(self, icon_font):
        super().__init__()
        self.icon_font = icon_font
        self.setFixedSize(self.SIZE, self.SIZE)
        self.set_cover(b"")

    def set_cover(self, data):
        dpr = self.devicePixelRatioF() or 1.0
        px = int(self.SIZE * dpr)
        canvas = QPixmap(px, px)
        canvas.setDevicePixelRatio(dpr)
        canvas.fill(Qt.GlobalColor.transparent)

        p = QPainter(canvas)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        path = QPainterPath()
        path.addRoundedRect(QRectF(0, 0, self.SIZE, self.SIZE), self.CORNER, self.CORNER)
        p.setClipPath(path)

        src = QPixmap()
        if data and src.loadFromData(data):
            scaled = src.scaled(px, px, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation)
            x, y = (scaled.width() - px) // 2, (scaled.height() - px) // 2
            scaled = scaled.copy(x, y, px, px)
            scaled.setDevicePixelRatio(dpr)
            p.drawPixmap(0, 0, scaled)
        else:
            p.fillRect(QRectF(0, 0, self.SIZE, self.SIZE), QColor(SURFACE))
            p.setPen(QColor(MUTED))
            p.setFont(self.icon_font)
            paint_glyph(p, QRectF(0, 0, self.SIZE, self.SIZE), GLYPH_MUSIC)
        p.end()
        self.setPixmap(canvas)


class VolumeSlider(QWidget):
    valueChanged = Signal(int)
    PAD = 7

    def __init__(self):
        super().__init__()
        self._value = 0
        self._dragging = False
        self._hover = False
        self._muted = False
        self.setFixedSize(96, 22)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMouseTracking(True)

    def value(self):
        return self._value

    def isDragging(self):
        return self._dragging

    def setMuted(self, muted):
        if muted != self._muted:
            self._muted = muted
            self.update()

    def setValue(self, value, emit=False):
        value = max(0, min(100, int(value)))
        if value == self._value:
            return
        self._value = value
        self.update()
        if emit:
            self.valueChanged.emit(value)

    def _value_at(self, x):
        span = self.width() - 2 * self.PAD
        return round(max(0.0, min(1.0, (x - self.PAD) / span)) * 100)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = True
            self.setValue(self._value_at(event.position().x()), emit=True)
            self.update()

    def mouseMoveEvent(self, event):
        if self._dragging:
            self.setValue(self._value_at(event.position().x()), emit=True)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self._dragging:
            self._dragging = False
            self.setValue(self._value_at(event.position().x()), emit=True)
            self.update()

    def wheelEvent(self, event):
        steps = event.angleDelta().y() / 120
        self.setValue(self._value + round(steps * 2), emit=True)

    def enterEvent(self, event):
        self._hover = True
        self.update()

    def leaveEvent(self, event):
        self._hover = False
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        cy = self.height() / 2
        span = self.width() - 2 * self.PAD
        x = self.PAD + span * self._value / 100
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(BORDER))
        p.drawRoundedRect(QRectF(self.PAD, cy - 2, span, 4), 2, 2)
        p.setBrush(QColor(MUTED if self._muted else ACCENT))
        p.drawRoundedRect(QRectF(self.PAD, cy - 2, x - self.PAD, 4), 2, 2)
        r = 7 if (self._hover or self._dragging) else 6
        p.setBrush(QColor(ACCENT))
        p.drawEllipse(QPointF(x, cy), r, r)


class SeekBar(QWidget):
    seekRequested = Signal(float)
    PAD = 5

    def __init__(self):
        super().__init__()
        self._ratio = 0.0
        self._drag_ratio = 0.0
        self._dragging = False
        self._hover = False
        self.setFixedHeight(12)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMouseTracking(True)

    def isDragging(self):
        return self._dragging

    def displayRatio(self):
        return self._drag_ratio if self._dragging else self._ratio

    def setRatio(self, ratio):
        ratio = max(0.0, min(1.0, ratio))
        if abs(ratio - self._ratio) > 0.0005:
            self._ratio = ratio
            if not self._dragging:
                self.update()

    def _ratio_at(self, x):
        span = self.width() - 2 * self.PAD
        return max(0.0, min(1.0, (x - self.PAD) / span))

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = True
            self._drag_ratio = self._ratio_at(event.position().x())
            self.update()

    def mouseMoveEvent(self, event):
        if self._dragging:
            self._drag_ratio = self._ratio_at(event.position().x())
            self.update()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self._dragging:
            self._dragging = False
            self._ratio = self._ratio_at(event.position().x())
            self.seekRequested.emit(self._ratio)
            self.update()

    def enterEvent(self, event):
        self._hover = True
        self.update()

    def leaveEvent(self, event):
        self._hover = False
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        active = self._hover or self._dragging
        cy = self.height() / 2
        span = self.width() - 2 * self.PAD
        h = 4 if active else 3
        x = self.PAD + span * self.displayRatio()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(BORDER))
        p.drawRoundedRect(QRectF(self.PAD, cy - h / 2, span, h), h / 2, h / 2)
        p.setBrush(QColor(ACCENT))
        p.drawRoundedRect(QRectF(self.PAD, cy - h / 2, x - self.PAD, h), h / 2, h / 2)
        if active:
            p.setBrush(QColor(ACCENT))
            p.drawEllipse(QPointF(x, cy), 5, 5)


class IconButton(QWidget):
    clicked = Signal()

    def __init__(self, glyph, font, size=22, color=FG, hover=FG):
        super().__init__()
        self._glyph = glyph
        self._font = font
        self._color, self._hover_color = color, hover
        self._hover = False
        self.setFixedSize(size, size)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def text(self):
        return self._glyph

    def setText(self, glyph):
        self._glyph = glyph
        self.update()

    def setColors(self, color, hover):
        self._color, self._hover_color = color, hover
        self.update()

    def enterEvent(self, event):
        self._hover = True
        self.update()

    def leaveEvent(self, event):
        self._hover = False
        self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setFont(self._font)
        p.setPen(QColor(self._hover_color if self._hover else self._color))
        paint_glyph(p, QRectF(self.rect()), self._glyph)


class PlayButton(QWidget):
    clicked = Signal()

    def __init__(self, font):
        super().__init__()
        self._font = font
        self._playing = False
        self._hover = False
        self.setFixedSize(26, 26)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def setPlaying(self, playing):
        if playing != self._playing:
            self._playing = playing
            self.update()

    def enterEvent(self, event):
        self._hover = True
        self.update()

    def leaveEvent(self, event):
        self._hover = False
        self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1) if self._hover else QRectF(self.rect()).adjusted(2, 2, -2, -2)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(ACCENT))
        p.drawEllipse(r)
        p.setPen(QColor(ON_ACCENT))
        p.setFont(self._font)
        paint_glyph(p, QRectF(self.rect()), GLYPH_PAUSE if self._playing else GLYPH_PLAY)


class HoverWidget(QWidget):
    clicked = Signal()

    def __init__(self):
        super().__init__()
        self._hover = False
        self._pressed = False
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def enterEvent(self, event):
        self._hover = True
        self.update()

    def leaveEvent(self, event):
        self._hover = False
        self._pressed = False
        self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._pressed = True
            self.update()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self._pressed:
            self._pressed = False
            self.update()
            if self.rect().contains(event.position().toPoint()):
                self.clicked.emit()


class GridButton(HoverWidget):
    def __init__(self):
        super().__init__()
        self._active = False
        self.setFixedSize(28, 28)
        self.setToolTip("Dashboard")

    def setActive(self, active):
        if active != self._active:
            self._active = active
            self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        if self._active or self._hover:
            p.setBrush(QColor(BORDER if self._active else SURFACE))
            p.drawRoundedRect(QRectF(self.rect()), 8, 8)
        p.setBrush(QColor(FG if (self._active or self._hover) else MUTED))
        s, gap = 5.0, 3.0
        ox = (self.width() - (2 * s + gap)) / 2
        oy = (self.height() - (2 * s + gap)) / 2
        for i in range(2):
            for j in range(2):
                p.drawRoundedRect(QRectF(ox + i * (s + gap), oy + j * (s + gap), s, s), 1.5, 1.5)


class SquareButton(HoverWidget):
    def __init__(self, glyph, font, tooltip):
        super().__init__()
        self._glyph, self._font = glyph, font
        self.setFixedSize(30, 30)
        self.setToolTip(tooltip)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        bg = BORDER if self._pressed else (HOVER if self._hover else TILE)
        p.setPen(QPen(QColor(BORDER_HI if self._hover else BORDER), 1))
        p.setBrush(QColor(bg))
        p.drawRoundedRect(r, 8, 8)
        p.setPen(QColor(FG if self._hover else MUTED))
        p.setFont(self._font)
        paint_glyph(p, QRectF(self.rect()), self._glyph)


class ActionButton(HoverWidget):
    def __init__(self, glyph, text, icon_font, text_font, height=40):
        super().__init__()
        self._glyph, self._text = glyph, text
        self._icon_font, self._text_font = icon_font, text_font
        self._accent = False
        self.setFixedHeight(height)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def setText(self, text, accent=False, glyph=None):
        self._text, self._accent = text, accent
        if glyph is not None:
            self._glyph = glyph
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        bg = BORDER if self._pressed else (HOVER if self._hover else TILE)
        border = ACCENT if self._accent else (BORDER_HI if self._hover else BORDER)
        p.setPen(QPen(QColor(border), 1))
        p.setBrush(QColor(bg))
        p.drawRoundedRect(r, 10, 10)
        p.setPen(QColor(FG if (self._hover or self._accent) else MUTED))
        p.setFont(self._icon_font)
        paint_glyph(p, QRectF(12, 0, 20, self.height()), self._glyph)
        p.setPen(QColor(FG))
        p.setFont(self._text_font)
        text_rect = QRectF(38, 0, self.width() - 46, self.height())
        text = p.fontMetrics().elidedText(self._text, Qt.TextElideMode.ElideRight, int(text_rect.width()))
        p.drawText(text_rect, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, text)


class Avatar(HoverWidget):
    def __init__(self, size=42, clickable=False):
        super().__init__()
        self._pixmap = None
        self._clickable = clickable
        self.setFixedSize(size, size)
        if not clickable:
            self.setCursor(Qt.CursorShape.ArrowCursor)

    def setPixmap(self, pixmap):
        self._pixmap = pixmap if pixmap is not None and not pixmap.isNull() else None
        self.update()

    def mouseReleaseEvent(self, event):
        if self._clickable:
            super().mouseReleaseEvent(event)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        clip = QPainterPath()
        clip.addEllipse(r)
        p.save()
        p.setClipPath(clip)
        if self._pixmap:
            pw, ph = self._pixmap.width(), self._pixmap.height()
            side = min(pw, ph)
            p.drawPixmap(r, self._pixmap, QRectF((pw - side) / 2, (ph - side) / 2, side, side))
        else:
            p.fillRect(r, QColor(BORDER))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#d9d9d9"))
            cx, cy, s = r.center().x(), r.center().y(), r.width()
            p.drawEllipse(QPointF(cx, cy - s * 0.12), s * 0.17, s * 0.17)
            p.drawEllipse(QRectF(cx - s * 0.32, cy + s * 0.14, s * 0.64, s * 0.56))
        p.restore()
        p.setPen(QPen(QColor(FG if (self._clickable and self._hover) else BORDER_HI), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(r)


class MiniBar(QWidget):
    def __init__(self, color=FG, height=4):
        super().__init__()
        self._ratio = 0.0
        self._color = color
        self.setFixedHeight(height)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def setRatio(self, ratio):
        ratio = max(0.0, min(1.0, ratio))
        if abs(ratio - self._ratio) > 0.001:
            self._ratio = ratio
            self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        h = self.height()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(BORDER))
        p.drawRoundedRect(QRectF(0, 0, self.width(), h), h / 2, h / 2)
        if self._ratio > 0:
            p.setBrush(QColor(self._color))
            p.drawRoundedRect(QRectF(0, 0, max(h, self.width() * self._ratio), h), h / 2, h / 2)


class Tile(QFrame):
    def __init__(self, title, title_font, value_font, sub_font, second_bar=False):
        super().__init__()
        self.setObjectName("tile")
        self.setStyleSheet(f"#tile{{background:{TILE};border:1px solid {BORDER};border-radius:12px;}}")
        self.title = QLabel(title)
        self.title.setFont(title_font)
        self.title.setStyleSheet(f"color:{MUTED};")
        self.value = QLabel("–")
        self.value.setFont(value_font)
        self.value.setStyleSheet(f"color:{FG};")
        self.sub = QLabel("")
        self.sub.setFont(sub_font)
        self.sub.setStyleSheet(f"color:{MUTED};")
        self.bar = MiniBar(ACCENT)
        self.bar2 = MiniBar(MUTED, 3) if second_bar else None

        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 10, 12, 12)
        lay.setSpacing(3)
        lay.addWidget(self.title)
        lay.addWidget(self.value)
        lay.addWidget(self.sub)
        lay.addSpacing(4)
        lay.addWidget(self.bar)
        if self.bar2:
            lay.addWidget(self.bar2)


class TopProcessWorker(QThread):
    result = Signal(str)

    def run(self):
        procs = []
        for proc in psutil.process_iter(["name"]):
            try:
                proc.cpu_percent(None)
                procs.append(proc)
            except Exception:
                pass
        time.sleep(0.6)
        cores = psutil.cpu_count() or 1
        best_cpu, best_ram = (0.0, "–"), (0, "–")
        for proc in procs:
            try:
                name = proc.info.get("name") or "?"
                if name.lower() in ("system idle process", "idle"):
                    continue
                cpu = proc.cpu_percent(None) / cores
                rss = proc.memory_info().rss
            except Exception:
                continue
            if cpu > best_cpu[0]:
                best_cpu = (cpu, name)
            if rss > best_ram[0]:
                best_ram = (rss, name)
        self.result.emit(
            f"CPU: {best_cpu[1]} {best_cpu[0]:.0f}%   ·   RAM: {best_ram[1]} {best_ram[0] / 1024 ** 3:.2f} GB"
        )


class Backdrop(QWidget):
    clicked = Signal()

    def __init__(self):
        super().__init__()
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.NoDropShadowWindowHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow)
        self._alpha = 0
        self.anim = QPropertyAnimation(self, b"alpha", self)
        self.anim.setDuration(ANIM_MS)
        self.anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.anim.finished.connect(self._finished)

    def _get_alpha(self):
        return self._alpha

    def _set_alpha(self, value):
        self._alpha = int(value)
        self.update()

    alpha = Property(int, _get_alpha, _set_alpha)

    def fade_in(self, geometry):
        self.setGeometry(geometry)
        self.show()
        self._animate(DIM_ALPHA)

    def fade_out(self):
        self._animate(0)

    def _animate(self, target):
        self.anim.stop()
        self.anim.setStartValue(self._alpha)
        self.anim.setEndValue(target)
        self.anim.start()

    def _finished(self):
        if self._alpha == 0:
            self.hide()

    def paintEvent(self, event):
        QPainter(self).fillRect(self.rect(), QColor(0, 0, 0, self._alpha))

    def mousePressEvent(self, event):
        self.clicked.emit()


def fmt_clock(seconds):
    m, s = divmod(int(math.ceil(max(0.0, seconds))), 60)
    return f"{m:02d}:{s:02d}"


def crop_square(pixmap, size=256):
    side = min(pixmap.width(), pixmap.height())
    x, y = (pixmap.width() - side) // 2, (pixmap.height() - side) // 2
    return pixmap.copy(x, y, side, side).scaled(
        size, size, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation
    )


def app_stylesheet():
    return f"""
    QLineEdit {{ background:{TILE}; border:1px solid {BORDER}; border-radius:10px; padding:0 12px; color:{FG}; selection-background-color:{BORDER_HI}; }}
    QLineEdit:focus {{ border:1px solid {MUTED}; }}
    QPlainTextEdit {{ background:{TILE}; border:1px solid {BORDER}; border-radius:12px; padding:8px 10px; color:{FG}; selection-background-color:{BORDER_HI}; }}
    QPlainTextEdit:focus {{ border:1px solid {BORDER_HI}; }}
    QPushButton#primary {{ background:{ACCENT}; color:{ON_ACCENT}; border:none; border-radius:10px; }}
    QPushButton#primary:hover {{ background:{ACCENT}; }}
    QPushButton#primary:pressed {{ background:{MUTED}; }}
    QPushButton#primary:disabled {{ background:{BORDER_HI}; color:{MUTED}; }}
    QPushButton#secondary {{ background:{TILE}; color:{FG}; border:1px solid {BORDER}; border-radius:10px; padding:0 14px; }}
    QPushButton#secondary:hover {{ background:{HOVER}; border:1px solid {BORDER_HI}; }}
    QCheckBox {{ color:{MUTED}; spacing:8px; }}
    QCheckBox::indicator {{ width:16px; height:16px; border:1px solid {BORDER_HI}; border-radius:5px; background:{TILE}; }}
    QCheckBox::indicator:checked {{ background:{ACCENT}; border:1px solid {ACCENT}; }}
    QToolTip {{ background:{SURFACE}; color:{FG}; border:1px solid {BORDER}; padding:4px 8px; }}
    QScrollBar:vertical {{ background:transparent; width:8px; margin:4px 2px; }}
    QScrollBar::handle:vertical {{ background:{BORDER_HI}; border-radius:3px; min-height:24px; }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height:0; }}
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background:transparent; }}
    """


def card_fonts():
    icon = icon_family()
    sans = ["Rajdhani", "SF Pro Display", "Helvetica Neue"]
    mono = ["Share Tech Mono", "SF Mono", "Menlo"]
    label = make_font(sans, 11, QFont.Weight.DemiBold)
    label.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 1.2)
    return {
        "title": make_font(sans, 26, QFont.Weight.Bold),
        "heading": make_font(sans, 20, QFont.Weight.Bold),
        "sub": make_font(sans, 14),
        "label": label,
        "input": make_font(sans, 15, QFont.Weight.Medium),
        "button": make_font(sans, 15, QFont.Weight.DemiBold),
        "icon": make_font([icon], 11),
        "icon_big": make_font([icon], 14),
        "small": make_font(mono, 11),
        "row": make_font(sans, 15, QFont.Weight.DemiBold),
        "hint": make_font(sans, 12),
        "tab": make_font(sans, 13, QFont.Weight.DemiBold),
        "chip": make_font(sans, 13, QFont.Weight.DemiBold),
    }


def line_edit(font, placeholder="", password=False):
    edit = QLineEdit()
    edit.setFont(font)
    edit.setPlaceholderText(placeholder)
    edit.setFixedHeight(40)
    if password:
        edit.setEchoMode(QLineEdit.EchoMode.Password)
    return edit


def field(label, widget, font):
    box = QVBoxLayout()
    box.setContentsMargins(0, 0, 0, 0)
    box.setSpacing(6)
    lbl = QLabel(label.upper())
    lbl.setFont(font)
    lbl.setStyleSheet(f"color:{MUTED};")
    box.addWidget(lbl)
    box.addWidget(widget)
    return box


def push_button(text, font, primary=True, height=42):
    btn = QPushButton(text)
    btn.setObjectName("primary" if primary else "secondary")
    btn.setFont(font)
    btn.setFixedHeight(height)
    btn.setCursor(Qt.CursorShape.PointingHandCursor)
    return btn


class ProfileStore(QObject):
    changed = Signal()
    ITERATIONS = 200_000

    def __init__(self):
        super().__init__()
        try:
            self.data = json.loads(PROFILE_FILE.read_text("utf-8"))
        except Exception:
            self.data = {}

    def exists(self):
        return bool(self.data.get("hash") and self.data.get("salt"))

    @property
    def username(self):
        return self.data.get("username", "")

    @property
    def display_name(self):
        return self.data.get("display_name") or self.username or "User"

    @property
    def remember(self):
        return bool(self.data.get("remember"))

    def _hash(self, password, salt):
        return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt), self.ITERATIONS).hex()

    def save(self):
        APP_DIR.mkdir(parents=True, exist_ok=True)
        tmp = PROFILE_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.data, indent=2, ensure_ascii=False), "utf-8")
        tmp.replace(PROFILE_FILE)

    def create(self, username, display_name, password, remember=False):
        salt = secrets.token_hex(16)
        self.data = {
            "username": username,
            "display_name": display_name,
            "salt": salt,
            "hash": self._hash(password, salt),
            "remember": remember,
            "created": datetime.now().isoformat(timespec="seconds"),
        }
        self.save()
        self.changed.emit()

    def check_password(self, password):
        if not self.exists():
            return False
        return hmac.compare_digest(self._hash(password, self.data["salt"]), self.data["hash"])

    def verify(self, username, password):
        return username.strip().lower() == self.username.lower() and self.check_password(password)

    def set_password(self, password):
        salt = secrets.token_hex(16)
        self.data["salt"] = salt
        self.data["hash"] = self._hash(password, salt)
        self.save()

    def update(self, **values):
        self.data.update(values)
        self.save()
        self.changed.emit()

    def avatar(self):
        if AVATAR_FILE.exists():
            pix = QPixmap(str(AVATAR_FILE))
            return None if pix.isNull() else pix
        return None

    def set_avatar(self, pixmap):
        APP_DIR.mkdir(parents=True, exist_ok=True)
        if pixmap is None:
            AVATAR_FILE.unlink(missing_ok=True)
        else:
            crop_square(pixmap).save(str(AVATAR_FILE), "PNG")
        self.changed.emit()


class CardWindow(QWidget):
    def __init__(self, width, on_top=True):
        super().__init__()
        flags = Qt.WindowType.FramelessWindowHint | Qt.WindowType.Window
        if on_top:
            flags |= Qt.WindowType.WindowStaysOnTopHint
        self.setWindowFlags(flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedWidth(width)
        self._drag = None
        self._shake_anim = None
        self._shake_origin = None
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(26, 20, 26, 24)
        self.body.setSpacing(12)

    def center_on_screen(self):
        self.adjustSize()
        geo = (self.screen() or QApplication.primaryScreen()).availableGeometry()
        self.move(geo.x() + (geo.width() - self.width()) // 2, geo.y() + (geo.height() - self.height()) // 2)

    def shake(self):
        if self._shake_anim and self._shake_anim.state() == QPropertyAnimation.State.Running:
            self._shake_anim.stop()
            self.move(self._shake_origin)
        self._shake_origin = self.pos()
        self._shake_anim = QPropertyAnimation(self, b"pos", self)
        self._shake_anim.setDuration(360)
        offsets = [0, -10, 10, -8, 8, -4, 4, 0]
        for i, dx in enumerate(offsets):
            self._shake_anim.setKeyValueAt(i / (len(offsets) - 1), self._shake_origin + QPoint(dx, 0))
        self._shake_anim.start()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(QColor(BORDER), 1))
        p.setBrush(QColor(BG_SOLID))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 20, 20)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag = event.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, event):
        if self._drag is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag)

    def mouseReleaseEvent(self, event):
        self._drag = None


class AuthWindow(CardWindow):
    authenticated = Signal()

    def __init__(self, store, fonts):
        super().__init__(390)
        self.store = store
        self.register = not store.exists()
        self._fails = 0
        self._lock_left = 0
        self.setWindowTitle("Anmelden")

        top = QHBoxLayout()
        top.addStretch()
        quit_btn = SquareButton(GLYPH_CLOSE, fonts["icon"], "Beenden")
        quit_btn.clicked.connect(QApplication.quit)
        top.addWidget(quit_btn)
        self.body.addLayout(top)

        avatar = Avatar(78)
        avatar.setPixmap(store.avatar())
        self.body.addWidget(avatar, 0, Qt.AlignmentFlag.AlignHCenter)

        title = QLabel("Konto erstellen" if self.register else "Willkommen zurück")
        title.setFont(fonts["title"])
        title.setStyleSheet(f"color:{FG};")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sub = QLabel(
            "Lege ein lokales Konto für deine Top-Bar an." if self.register
            else f"Melde dich an, {store.display_name}."
        )
        sub.setFont(fonts["sub"])
        sub.setStyleSheet(f"color:{MUTED};")
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sub.setWordWrap(True)
        head = QVBoxLayout()
        head.setSpacing(2)
        head.addWidget(title)
        head.addWidget(sub)
        self.body.addLayout(head)
        self.body.addSpacing(6)

        self.user = line_edit(fonts["input"], "z. B. max" if self.register else "Benutzername")
        self.pw = line_edit(fonts["input"], "Passwort", password=True)
        self.edits = [self.user]
        self.body.addLayout(field("Benutzername", self.user, fonts["label"]))
        if self.register:
            self.display = line_edit(fonts["input"], "Wie sollen wir dich nennen?")
            self.pw2 = line_edit(fonts["input"], "Passwort wiederholen", password=True)
            self.body.addLayout(field("Anzeigename", self.display, fonts["label"]))
            self.body.addLayout(field("Passwort", self.pw, fonts["label"]))
            self.body.addWidget(self.pw2)
            self.edits += [self.display, self.pw, self.pw2]
        else:
            self.user.setText(store.username)
            self.body.addLayout(field("Passwort", self.pw, fonts["label"]))
            self.edits.append(self.pw)

        self.remember = QCheckBox("Angemeldet bleiben")
        self.remember.setFont(fonts["sub"])
        self.remember.setCursor(Qt.CursorShape.PointingHandCursor)
        self.body.addWidget(self.remember)

        self.error = QLabel("")
        self.error.setFont(fonts["small"])
        self.error.setStyleSheet(f"color:{ERROR};")
        self.error.setWordWrap(True)
        self.error.setMinimumHeight(16)
        self.body.addWidget(self.error)

        self.submit_text = "Konto erstellen" if self.register else "Anmelden"
        self.submit = push_button(self.submit_text, fonts["button"])
        self.submit.clicked.connect(self._submit)
        self.body.addWidget(self.submit)

        for edit in self.edits:
            edit.returnPressed.connect(self._submit)
            edit.textEdited.connect(lambda _: self.error.setText(""))

        self.lock_timer = QTimer(self)
        self.lock_timer.setInterval(1000)
        self.lock_timer.timeout.connect(self._lock_tick)

        self._fade = QPropertyAnimation(self, b"windowOpacity", self)
        self._fade.setDuration(160)
        self._fade.setStartValue(1.0)
        self._fade.setEndValue(0.0)
        self._fade.finished.connect(self._done)

        QTimer.singleShot(0, (self.pw if (not self.register and store.username) else self.user).setFocus)

    def _fail(self, message):
        self.error.setText(message)
        self.shake()

    def _submit(self):
        if not self.submit.isEnabled():
            return
        username = self.user.text().strip()
        if self.register:
            display = self.display.text().strip() or username
            if len(username) < 3:
                return self._fail("Benutzername braucht mindestens 3 Zeichen.")
            if len(self.pw.text()) < 4:
                return self._fail("Passwort braucht mindestens 4 Zeichen.")
            if self.pw.text() != self.pw2.text():
                return self._fail("Die Passwörter stimmen nicht überein.")
            self.store.create(username, display, self.pw.text(), self.remember.isChecked())
            self._success()
            return
        if self.store.verify(username, self.pw.text()):
            self.store.update(remember=self.remember.isChecked())
            self._success()
            return
        self._fails += 1
        self.pw.clear()
        self._fail("Benutzername oder Passwort falsch.")
        if self._fails >= 3:
            self._lock_left = 10 * (self._fails - 2)
            self.submit.setEnabled(False)
            self._lock_tick()
            self.lock_timer.start()

    def _lock_tick(self):
        if self._lock_left <= 0:
            self.lock_timer.stop()
            self.submit.setEnabled(True)
            self.submit.setText(self.submit_text)
            return
        self.submit.setText(f"Gesperrt ({self._lock_left} s)")
        self._lock_left -= 1

    def _success(self):
        self.submit.setEnabled(False)
        self._fade.start()

    def _done(self):
        self.hide()
        self.authenticated.emit()


class ProfileWindow(CardWindow):
    def __init__(self, store, fonts):
        super().__init__(430)
        self.store = store
        self._pending_avatar = store.avatar()
        self._avatar_changed = False
        self.setWindowTitle("Profil")

        top = QHBoxLayout()
        title = QLabel("Profil bearbeiten")
        title.setFont(fonts["heading"])
        title.setStyleSheet(f"color:{FG};")
        close_btn = SquareButton(GLYPH_CLOSE, fonts["icon"], "Schliessen")
        close_btn.clicked.connect(self.close)
        top.addWidget(title)
        top.addStretch()
        top.addWidget(close_btn)
        self.body.addLayout(top)

        self.avatar = Avatar(72, clickable=True)
        self.avatar.setToolTip("Profilbild wählen")
        self.avatar.setPixmap(self._pending_avatar)
        self.avatar.clicked.connect(self._choose_avatar)
        pick = push_button("Bild wählen", fonts["button"], primary=False, height=34)
        remove = push_button("Entfernen", fonts["button"], primary=False, height=34)
        pick.clicked.connect(self._choose_avatar)
        remove.clicked.connect(self._remove_avatar)
        av_buttons = QHBoxLayout()
        av_buttons.setSpacing(8)
        av_buttons.addWidget(pick)
        av_buttons.addWidget(remove)
        av_buttons.addStretch()
        av_row = QHBoxLayout()
        av_row.setSpacing(16)
        av_row.addWidget(self.avatar)
        av_row.addLayout(av_buttons, 1)
        self.body.addLayout(av_row)

        self.display = line_edit(fonts["input"], "Anzeigename")
        self.display.setText(store.display_name)
        self.user = line_edit(fonts["input"], "Benutzername")
        self.user.setText(store.username)
        names = QHBoxLayout()
        names.setSpacing(10)
        names.addLayout(field("Anzeigename", self.display, fonts["label"]))
        names.addLayout(field("Benutzername", self.user, fonts["label"]))
        self.body.addLayout(names)

        self.remember = QCheckBox("Angemeldet bleiben (keine Anmeldung beim Start)")
        self.remember.setFont(fonts["sub"])
        self.remember.setChecked(store.remember)
        self.remember.setCursor(Qt.CursorShape.PointingHandCursor)
        self.body.addWidget(self.remember)

        line = QFrame()
        line.setFixedHeight(1)
        line.setStyleSheet(f"background:{BORDER};")
        self.body.addWidget(line)

        self.cur_pw = line_edit(fonts["input"], "Aktuelles Passwort", password=True)
        self.new_pw = line_edit(fonts["input"], "Neues Passwort", password=True)
        self.new_pw2 = line_edit(fonts["input"], "Wiederholen", password=True)
        self.body.addLayout(field("Passwort ändern (optional)", self.cur_pw, fonts["label"]))
        pw_row = QHBoxLayout()
        pw_row.setSpacing(10)
        pw_row.addWidget(self.new_pw)
        pw_row.addWidget(self.new_pw2)
        self.body.addLayout(pw_row)

        self.msg = QLabel("")
        self.msg.setFont(fonts["small"])
        self.msg.setWordWrap(True)
        self.msg.setMinimumHeight(16)
        self.body.addWidget(self.msg)

        cancel = push_button("Abbrechen", fonts["button"], primary=False)
        save = push_button("Speichern", fonts["button"])
        cancel.clicked.connect(self.close)
        save.clicked.connect(self._save)
        buttons = QHBoxLayout()
        buttons.setSpacing(10)
        buttons.addWidget(cancel, 1)
        buttons.addWidget(save, 2)
        self.body.addLayout(buttons)

        for edit in (self.display, self.user, self.cur_pw, self.new_pw, self.new_pw2):
            edit.returnPressed.connect(self._save)

    def _message(self, text, error=True):
        self.msg.setStyleSheet(f"color:{ERROR if error else FG};")
        self.msg.setText(text)
        if error:
            self.shake()

    def _choose_avatar(self):
        start = Path.home() / "Pictures"
        path, _ = QFileDialog.getOpenFileName(
            self, "Profilbild wählen", str(start if start.exists() else Path.home()),
            "Bilder (*.png *.jpg *.jpeg *.bmp *.webp *.gif)",
        )
        if not path:
            return
        pix = QPixmap(path)
        if pix.isNull():
            self._message("Das Bild konnte nicht geladen werden.")
            return
        self._pending_avatar = crop_square(pix)
        self._avatar_changed = True
        self.avatar.setPixmap(self._pending_avatar)

    def _remove_avatar(self):
        self._pending_avatar = None
        self._avatar_changed = True
        self.avatar.setPixmap(None)

    def _save(self):
        username = self.user.text().strip()
        display = self.display.text().strip() or username
        if len(username) < 3:
            return self._message("Benutzername braucht mindestens 3 Zeichen.")
        change_pw = any(e.text() for e in (self.cur_pw, self.new_pw, self.new_pw2))
        if change_pw:
            if not self.store.check_password(self.cur_pw.text()):
                return self._message("Aktuelles Passwort ist falsch.")
            if len(self.new_pw.text()) < 4:
                return self._message("Neues Passwort braucht mindestens 4 Zeichen.")
            if self.new_pw.text() != self.new_pw2.text():
                return self._message("Die neuen Passwörter stimmen nicht überein.")
            self.store.set_password(self.new_pw.text())
        self.store.update(username=username, display_name=display, remember=self.remember.isChecked())
        if self._avatar_changed:
            self.store.set_avatar(self._pending_avatar)
            self._avatar_changed = False
        for e in (self.cur_pw, self.new_pw, self.new_pw2):
            e.clear()
        self._message("Gespeichert.", error=False)
        QTimer.singleShot(700, self.close)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.close()
        else:
            super().keyPressEvent(event)


class Segmented(QWidget):
    changed = Signal(int)

    def __init__(self, items, font):
        super().__init__()
        self._items = items
        self._font = font
        self._index = 0
        self._hover = -1
        fm = QFontMetrics(font)
        self._seg = max(fm.horizontalAdvance(t) for t in items) + 30
        self.setFixedSize(self._seg * len(items) + 6, 32)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def index(self):
        return self._index

    def setIndex(self, index, emit=False):
        index = max(0, min(len(self._items) - 1, index))
        if index != self._index:
            self._index = index
            self.update()
            if emit:
                self.changed.emit(index)

    def _at(self, x):
        return max(0, min(len(self._items) - 1, int((x - 3) // self._seg)))

    def mouseMoveEvent(self, event):
        i = self._at(event.position().x())
        if i != self._hover:
            self._hover = i
            self.update()

    def leaveEvent(self, event):
        self._hover = -1
        self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            i = self._at(event.position().x())
            if i != self._index:
                self._index = i
                self.update()
                self.changed.emit(i)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(QColor(BORDER), 1))
        p.setBrush(QColor(TILE))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 10, 10)
        p.setFont(self._font)
        for i, text in enumerate(self._items):
            r = QRectF(3 + i * self._seg, 3, self._seg, self.height() - 6)
            if i == self._index:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(ACCENT))
                p.drawRoundedRect(r, 7, 7)
                p.setPen(QColor(ON_ACCENT))
            else:
                p.setPen(QColor(FG if i == self._hover else MUTED))
            p.drawText(r, Qt.AlignmentFlag.AlignCenter, text)


class Chip(HoverWidget):
    def __init__(self, text, font, width=46):
        super().__init__()
        self._text, self._font = text, font
        self._checked = False
        self.setFixedSize(width, 26)

    def setChecked(self, checked):
        if checked != self._checked:
            self._checked = checked
            self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        if self._checked:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(ACCENT))
        else:
            p.setPen(QPen(QColor(BORDER_HI if self._hover else BORDER), 1))
            p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(r, 13, 13)
        p.setPen(QColor(ON_ACCENT if self._checked else (FG if self._hover else MUTED)))
        p.setFont(self._font)
        p.drawText(r, Qt.AlignmentFlag.AlignCenter, self._text)


class FocusTimer(QObject):
    changed = Signal()
    finished = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.duration = 25 * 60
        self.remaining = float(self.duration)
        self.running = False
        self._end = 0.0
        self._timer = QTimer(self)
        self._timer.setInterval(500)
        self._timer.timeout.connect(self._tick)

    @property
    def paused(self):
        return not self.running and 0 < self.remaining < self.duration

    @property
    def active(self):
        return self.running or self.paused

    def set_minutes(self, minutes):
        if self.running:
            return
        self.duration = minutes * 60
        self.remaining = float(self.duration)
        self.changed.emit()

    def toggle(self):
        if self.running:
            self.remaining = max(0.0, self._end - time.monotonic())
            self.running = False
            self._timer.stop()
        else:
            if self.remaining <= 0:
                self.remaining = float(self.duration)
            self._end = time.monotonic() + self.remaining
            self.running = True
            self._timer.start()
        self.changed.emit()

    def reset(self):
        self.running = False
        self._timer.stop()
        self.remaining = float(self.duration)
        self.changed.emit()

    def _tick(self):
        self.remaining = max(0.0, self._end - time.monotonic())
        if self.remaining <= 0:
            self.running = False
            self._timer.stop()
            self.remaining = float(self.duration)
            self.changed.emit()
            self.finished.emit()
            return
        self.changed.emit()


class PingWorker(QThread):
    result = Signal(str)

    def run(self):
        import socket

        times = []
        for _ in range(4):
            start = time.perf_counter()
            try:
                with socket.create_connection(("1.1.1.1", 443), timeout=2):
                    times.append((time.perf_counter() - start) * 1000)
            except OSError:
                pass
        if times:
            self.result.emit(f"Ping 1.1.1.1: {min(times):.0f} ms  (Ø {sum(times) / len(times):.0f} ms)")
        else:
            self.result.emit("Keine Internetverbindung.")


class Dashboard(QWidget):
    closeRequested = Signal()
    quitRequested = Signal()
    profileRequested = Signal()
    logoutRequested = Signal()
    settingsRequested = Signal(int)

    def __init__(self, parent, store, settings, focus, icon_fam, mono_fams, sans_fams):
        super().__init__(parent)
        self.store, self.settings, self.focus = store, settings, focus
        self.icon_fam = icon_fam
        self.setFixedSize(EXP_W, EXP_H - BAR_H)

        self.icon_font = make_font([icon_fam], 13)
        icon_small = make_font([icon_fam], 12)
        self.tile_title = make_font(sans_fams, 11, QFont.Weight.DemiBold)
        self.tile_title.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 1.2)
        self.tile_value = make_font(mono_fams, 16)
        self.tile_sub = make_font(mono_fams, 10)
        self.action_font = make_font(sans_fams, 13, QFont.Weight.DemiBold)
        self.mono_fams, self.sans_fams = mono_fams, sans_fams

        self.avatar = Avatar(42, clickable=True)
        self.avatar.setToolTip("Profil bearbeiten")
        self.avatar.clicked.connect(self.profileRequested)
        self.name = QLabel()
        self.name.setFont(make_font(sans_fams, 17, QFont.Weight.Bold))
        self.name.setStyleSheet(f"color:{FG};")
        self.host = QLabel(platform.node())
        self.host.setFont(make_font(mono_fams, 10))
        self.host.setStyleSheet(f"color:{MUTED};")

        name_col = QVBoxLayout()
        name_col.setContentsMargins(0, 0, 0, 0)
        name_col.setSpacing(0)
        name_col.addStretch()
        name_col.addWidget(self.name)
        name_col.addWidget(self.host)
        name_col.addStretch()

        self.btn_profile = SquareButton(GLYPH_PROFILE, icon_small, "Profil bearbeiten")
        self.btn_logout = SquareButton(GLYPH_LOCK, icon_small, "Abmelden")
        self.btn_close = SquareButton(GLYPH_CLOSE, make_font([icon_fam], 11), "Schliessen")
        self.btn_quit = SquareButton(GLYPH_POWER, icon_small, "App beenden")
        self.btn_settings = SquareButton(GLYPH_SETTINGS, icon_small, "Einstellungen")
        self.btn_settings.clicked.connect(lambda: self.settingsRequested.emit(0))
        self.btn_profile.clicked.connect(self.profileRequested)
        self.btn_logout.clicked.connect(self.logoutRequested)
        self.btn_close.clicked.connect(self.closeRequested)
        self.btn_quit.clicked.connect(self.quitRequested)

        profile = QHBoxLayout()
        profile.setContentsMargins(0, 0, 0, 0)
        profile.setSpacing(12)
        profile.addWidget(self.avatar)
        profile.addLayout(name_col, 1)
        buttons = QHBoxLayout()
        buttons.setSpacing(6)
        for btn in (self.btn_settings, self.btn_profile, self.btn_logout, self.btn_close, self.btn_quit):
            buttons.addWidget(btn)
        profile.addLayout(buttons)

        self.tabs = Segmented(["Übersicht", "Apps", "Tools", "Notizen"], make_font(sans_fams, 13, QFont.Weight.DemiBold))
        self.stack = QStackedWidget()
        self.stack.addWidget(self._build_overview())
        self.stack.addWidget(self._build_apps())
        self.stack.addWidget(self._build_tools())
        self.stack.addWidget(self._build_notes())
        self.tabs.changed.connect(self._on_tab)

        self.status = QLabel("")
        self.status.setFont(make_font(mono_fams, 10))
        self.status.setStyleSheet(f"color:{MUTED};")
        self.status.setFixedHeight(14)

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 12)
        root.setSpacing(12)
        root.addLayout(profile)
        root.addWidget(self.tabs, 0, Qt.AlignmentFlag.AlignLeft)
        root.addWidget(self.stack, 1)
        root.addWidget(self.status)

        self.timer = QTimer(self)
        self.timer.setInterval(1500)
        self.timer.timeout.connect(self.refresh)

        self.status_timer = QTimer(self)
        self.status_timer.setSingleShot(True)
        self.status_timer.timeout.connect(lambda: self.status.setText(""))

        self.bin_timer = QTimer(self)
        self.bin_timer.setSingleShot(True)
        self.bin_timer.timeout.connect(self._reset_bin)
        self._bin_armed = False

        self.notes_timer = QTimer(self)
        self.notes_timer.setSingleShot(True)
        self.notes_timer.setInterval(600)
        self.notes_timer.timeout.connect(self._save_notes)

        self._net_last = None
        self._net_peak = 1.0
        self._workers = []
        self._disk_root = "/"

        store.changed.connect(self.update_profile)
        self.update_profile()
        focus.changed.connect(self._update_focus_ui)
        focus.finished.connect(self._on_focus_finished)
        self._update_focus_ui()

    def _build_overview(self):
        page = QWidget()
        self.cpu = Tile("CPU", self.tile_title, self.tile_value, self.tile_sub)
        self.ram = Tile("RAM", self.tile_title, self.tile_value, self.tile_sub)
        self.disk = Tile("SPEICHER", self.tile_title, self.tile_value, self.tile_sub)
        self.net = Tile("NETZWERK", self.tile_title, self.tile_value, self.tile_sub, second_bar=True)
        tiles = QHBoxLayout()
        tiles.setContentsMargins(0, 0, 0, 0)
        tiles.setSpacing(10)
        for tile in (self.cpu, self.ram, self.disk, self.net):
            tiles.addWidget(tile, 1)

        self.act_bin = ActionButton(GLYPH_TRASH, "Papierkorb", self.icon_font, self.action_font)
        act_task = ActionButton(GLYPH_TASKMGR, "Aktivität", self.icon_font, self.action_font)
        act_audio = ActionButton(GLYPH_SPEAKERS, "Audio-Ausgang", self.icon_font, self.action_font)
        act_top = ActionButton(GLYPH_BOLT, "Top-Prozess", self.icon_font, self.action_font)
        self.act_bin.clicked.connect(self._on_bin)
        act_task.clicked.connect(lambda: self._open_app("Activity Monitor", "Aktivitätsanzeige"))
        act_audio.clicked.connect(self._on_audio)
        act_top.clicked.connect(lambda: self._start_worker(TopProcessWorker(), "Suche Top-Prozess …"))
        actions = QHBoxLayout()
        actions.setContentsMargins(0, 0, 0, 0)
        actions.setSpacing(10)
        for btn in (self.act_bin, act_task, act_audio, act_top):
            actions.addWidget(btn, 1)

        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)
        lay.addLayout(tiles)
        lay.addLayout(actions)
        lay.addStretch()
        return page

    def _build_apps(self):
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setFrameShape(QFrame.Shape.NoFrame)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        area.setStyleSheet("QScrollArea{background:transparent;border:none;}")
        area.viewport().setAutoFillBackground(False)
        inner = QWidget()
        inner.setStyleSheet("background:transparent;")
        self.apps_grid = QGridLayout(inner)
        self.apps_grid.setContentsMargins(0, 0, 4, 0)
        self.apps_grid.setHorizontalSpacing(8)
        self.apps_grid.setVerticalSpacing(8)
        area.setWidget(inner)
        self.refresh_apps()
        return area

    def refresh_apps(self):
        while self.apps_grid.count():
            item = self.apps_grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        glyph_font = make_font([self.icon_fam], 14)
        cols = 4
        apps = list(self.settings.apps)
        for i, app in enumerate(apps):
            tile = AppTile(app, self.action_font, glyph_font)
            tile.clicked.connect(lambda a=app: self._launch_app(a))
            tile.pinToggled.connect(self.settings.toggle_pin)
            self.apps_grid.addWidget(tile, i // cols, i % cols)
        manage = ActionButton(GLYPH_ADD, "Verwalten", self.icon_font, self.action_font, height=44)
        manage.clicked.connect(lambda: self.settingsRequested.emit(2))
        n = len(apps)
        self.apps_grid.addWidget(manage, n // cols, n % cols)
        for c in range(cols):
            self.apps_grid.setColumnStretch(c, 1)
        self.apps_grid.setRowStretch(n // cols + 1, 1)

    def _launch_app(self, app):
        try:
            launch_app(app)
            self.closeRequested.emit()
        except Exception as exc:
            self.show_status(f"Konnte {app.get('name')} nicht starten: {exc}")

    def _on_focus_finished(self):
        self.show_status("Fokus-Session beendet. Zeit für eine Pause.", 10000)

    def _build_tools(self):
        page = QWidget()
        card = QFrame()
        card.setObjectName("tile")
        card.setStyleSheet(f"#tile{{background:{TILE};border:1px solid {BORDER};border-radius:12px;}}")
        card.setFixedWidth(250)
        title = QLabel("FOKUS-TIMER")
        title.setFont(self.tile_title)
        title.setStyleSheet(f"color:{MUTED};")
        self.focus_time = QLabel("25:00")
        self.focus_time.setFont(make_font(self.mono_fams, 30))
        self.focus_time.setStyleSheet(f"color:{FG};")

        chip_font = make_font(self.mono_fams, 11)
        self.chips = {}
        chips = QHBoxLayout()
        chips.setSpacing(6)
        for minutes in (15, 25, 50):
            chip = Chip(f"{minutes}m", chip_font)
            chip.clicked.connect(lambda m=minutes: self.focus.set_minutes(m))
            self.chips[minutes] = chip
            chips.addWidget(chip)
        chips.addStretch()

        self.focus_btn = ActionButton(GLYPH_PLAY, "Start", self.icon_font, self.action_font, height=36)
        self.focus_btn.clicked.connect(self.focus.toggle)
        reset = SquareButton(GLYPH_RESET, make_font([self.icon_font.families()[0]], 12), "Zurücksetzen")
        reset.setFixedSize(36, 36)
        reset.clicked.connect(self.focus.reset)
        controls = QHBoxLayout()
        controls.setSpacing(8)
        controls.addWidget(self.focus_btn, 1)
        controls.addWidget(reset)

        cl = QVBoxLayout(card)
        cl.setContentsMargins(14, 12, 14, 12)
        cl.setSpacing(6)
        cl.addWidget(title)
        cl.addWidget(self.focus_time)
        cl.addLayout(chips)
        cl.addSpacing(2)
        cl.addLayout(controls)

        tools = [
            (GLYPH_MONITOR, "Sperren", self._lock_screen),
            (GLYPH_CAMERA, "Screenshot", self._screenshot),
            (GLYPH_FOLDER, "Finder", lambda: self._launch(str(Path.home()))),
            (GLYPH_SETTINGS, "Einstellungen", lambda: self._open_app("System Settings", "System Preferences", "Systemeinstellungen")),
            (GLYPH_WIFI, "Ping-Test", lambda: self._start_worker(PingWorker(), "Messe Ping …")),
            (GLYPH_POWER, "Monitor aus", self._monitor_off),
        ]
        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(8)
        for i, (glyph, text, fn) in enumerate(tools):
            btn = ActionButton(glyph, text, self.icon_font, self.action_font, height=38)
            btn.clicked.connect(fn)
            grid.addWidget(btn, i // 2, i % 2)
        right = QVBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        right.addLayout(grid)
        right.addStretch()

        lay = QHBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(12)
        lay.addWidget(card, 0, Qt.AlignmentFlag.AlignTop)
        lay.addLayout(right, 1)
        return page

    def _build_notes(self):
        page = QWidget()
        self.notes = QPlainTextEdit()
        self.notes.setFont(make_font(self.sans_fams, 14, QFont.Weight.Medium))
        self.notes.setPlaceholderText("Schnelle Notizen … wird automatisch gespeichert.")
        try:
            self.notes.setPlainText(NOTES_FILE.read_text("utf-8"))
        except Exception:
            pass
        self.notes.textChanged.connect(lambda: self.notes_timer.start())
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.notes)
        return page

    def update_profile(self):
        self.name.setText(self.store.display_name)
        self.avatar.setPixmap(self.store.avatar())

    def start(self):
        psutil.cpu_percent(None)
        self._net_last = (time.monotonic(), psutil.net_io_counters())
        self._update_host()
        QTimer.singleShot(300, self.refresh)
        self.timer.start()

    def stop(self):
        self.timer.stop()
        self._reset_bin()
        if self.notes_timer.isActive():
            self.notes_timer.stop()
            self._save_notes()

    def shutdown(self):
        self.stop()
        for signal, slot in (
            (self.store.changed, self.update_profile),
            (self.focus.changed, self._update_focus_ui),
            (self.focus.finished, self._on_focus_finished),
        ):
            try:
                signal.disconnect(slot)
            except (RuntimeError, TypeError):
                pass
        for worker in self._workers:
            worker.wait(3000)

    def _on_tab(self, index):
        self.stack.setCurrentIndex(index)
        if index == 0:
            psutil.cpu_percent(None)
            self._net_last = (time.monotonic(), psutil.net_io_counters())
            QTimer.singleShot(300, self.refresh)
        elif index == 3:
            self.window().activateWindow()
            self.notes.setFocus()

    def _update_host(self):
        parts = [platform.node(), f"Uptime {fmt_uptime(time.time() - psutil.boot_time())}"]
        try:
            battery = psutil.sensors_battery()
        except Exception:
            battery = None
        if battery is not None:
            parts.append(f"Akku {battery.percent:.0f}%{' ⚡' if battery.power_plugged else ''}")
        self.host.setText("   ·   ".join(parts))

    def refresh(self):
        if not self.timer.isActive():
            return
        self._update_host()
        if self.stack.currentIndex() != 0:
            return

        cpu = psutil.cpu_percent(None)
        self.cpu.value.setText(f"{cpu:.0f}%")
        self.cpu.sub.setText(f"{psutil.cpu_count()} Threads")
        self.cpu.bar.setRatio(cpu / 100)

        vm = psutil.virtual_memory()
        used = (vm.total - vm.available) / 1024 ** 3
        total = vm.total / 1024 ** 3
        self.ram.value.setText(f"{vm.percent:.0f}%")
        self.ram.sub.setText(f"{used:.1f} / {total:.1f} GB")
        self.ram.bar.setRatio(vm.percent / 100)

        try:
            du = psutil.disk_usage(self._disk_root)
            self.disk.value.setText(f"{du.percent:.0f}%")
            self.disk.sub.setText(f"{du.free / 1024 ** 3:.0f} GB frei")
            self.disk.bar.setRatio(du.percent / 100)
        except Exception:
            self.disk.value.setText("–")

        now, counters = time.monotonic(), psutil.net_io_counters()
        if self._net_last:
            t0, c0 = self._net_last
            dt = max(0.001, now - t0)
            down = (counters.bytes_recv - c0.bytes_recv) / dt / 1e6
            up = (counters.bytes_sent - c0.bytes_sent) / dt / 1e6
            self._net_peak = max(1.0, self._net_peak * 0.97, down, up)
            self.net.value.setText(f"↓ {down:.2f} MB/s")
            self.net.sub.setText(f"↑ {up:.2f} MB/s")
            self.net.bar.setRatio(down / self._net_peak)
            self.net.bar2.setRatio(up / self._net_peak)
        self._net_last = (now, counters)

    def _update_focus_ui(self):
        f = self.focus
        self.focus_time.setText(fmt_clock(f.remaining))
        if f.running:
            self.focus_btn.setText("Pause", glyph=GLYPH_PAUSE)
        else:
            self.focus_btn.setText("Weiter" if f.paused else "Start", glyph=GLYPH_PLAY)
        for minutes, chip in self.chips.items():
            chip.setChecked(f.duration == minutes * 60)

    def show_status(self, text, ms=6000):
        self.status.setText(text)
        self.status_timer.start(ms)

    def _start_worker(self, worker, pending_text):
        self._workers = [w for w in self._workers if w.isRunning()]
        if any(type(w) is type(worker) for w in self._workers):
            return
        self.show_status(pending_text, 10000)
        worker.result.connect(lambda text: self.show_status(text, 10000))
        self._workers.append(worker)
        worker.start()

    def _launch(self, target):
        try:
            open_target(target)
            self.closeRequested.emit()
        except Exception as exc:
            self.show_status(f"Fehler: {exc}")

    def _open_app(self, *names):
        if open_app_named(*names):
            self.closeRequested.emit()
        else:
            self.show_status(f"{names[0]} konnte nicht geöffnet werden.")

    def _lock_screen(self):
        self.closeRequested.emit()
        QTimer.singleShot(ANIM_MS + 200, lambda: self._safe(lambda: osa(
            'tell application "System Events" to keystroke "q" using {control down, command down}'
        )))

    def _screenshot(self):
        self.closeRequested.emit()
        QTimer.singleShot(ANIM_MS + 200, lambda: self._safe(lambda: open_app_named("Screenshot", "Bildschirmfoto")))

    def _monitor_off(self):
        self.closeRequested.emit()
        QTimer.singleShot(
            ANIM_MS + 300,
            lambda: self._safe(lambda: subprocess.Popen(["pmset", "displaysleepnow"])),
        )

    def _safe(self, fn):
        try:
            fn()
        except Exception:
            traceback.print_exc()

    def _save_notes(self):
        try:
            APP_DIR.mkdir(parents=True, exist_ok=True)
            NOTES_FILE.write_text(self.notes.toPlainText(), "utf-8")
        except Exception as exc:
            self.show_status(f"Notizen nicht gespeichert: {exc}")

    def _reset_bin(self):
        self._bin_armed = False
        self.bin_timer.stop()
        self.act_bin.setText("Papierkorb")

    def _on_bin(self):
        if not self._bin_armed:
            self._bin_armed = True
            self.act_bin.setText("Nochmal klicken", accent=True)
            self.bin_timer.start(3000)
            return
        self._reset_bin()
        try:
            code = empty_recycle_bin()
        except Exception as exc:
            self.show_status(f"Fehler: {exc}")
            return
        if code == 0:
            self.show_status("Papierkorb geleert.")
        elif code == 0x8000FFFF:
            self.show_status("Papierkorb ist schon leer.")
        else:
            self.show_status(f"Papierkorb konnte nicht geleert werden (0x{code:08X}).")

    def _on_audio(self):
        self.closeRequested.emit()
        QTimer.singleShot(ANIM_MS + 60, open_audio_output_picker)


THEME_PRESETS = {
    "Elgrande": dict(bg="#0f0f0f", tile="#181818", border="#262626", text="#f5f5f5", muted="#8a8a8a", accent="#f5f5f5", bg_opacity=100, tile_opacity=100, blur=False),
    "Graphite": dict(bg="#1c1c1f", tile="#26262a", border="#36363c", text="#f2f2f5", muted="#9a9aa3", accent="#ffffff", bg_opacity=100, tile_opacity=100, blur=False),
    "Midnight": dict(bg="#0b1020", tile="#131a2e", border="#232c48", text="#eef1ff", muted="#8b93b5", accent="#7aa2ff", bg_opacity=100, tile_opacity=100, blur=False),
    "Emerald": dict(bg="#0b1210", tile="#131d19", border="#22322b", text="#eafff6", muted="#86a69a", accent="#3ddc97", bg_opacity=100, tile_opacity=100, blur=False),
    "Sunset": dict(bg="#140d10", tile="#1f1418", border="#35232b", text="#fff1f3", muted="#b08a95", accent="#ff7a59", bg_opacity=100, tile_opacity=100, blur=False),
    "Light": dict(bg="#f4f4f5", tile="#ffffff", border="#e2e2e6", text="#111113", muted="#6b6b73", accent="#111113", bg_opacity=100, tile_opacity=100, blur=False),
    "Glas": dict(bg="#0a0a0a", tile="#1a1a1a", border="#3a3a3a", text="#ffffff", muted="#b5b5b5", accent="#ffffff", bg_opacity=35, tile_opacity=55, blur=True),
    "Unsichtbar": dict(bg="#000000", tile="#111111", border="#3a3a3a", text="#ffffff", muted="#c2c2c2", accent="#ffffff", bg_opacity=0, tile_opacity=70, blur=False),
}
DEFAULT_THEME = dict(THEME_PRESETS["Elgrande"], preset="Elgrande", radius=16)
THEME_COLORS = [
    ("bg", "Hintergrund"), ("tile", "Kacheln"), ("border", "Rand"),
    ("text", "Text"), ("muted", "Text gedämpft"), ("accent", "Akzent"),
]

DEFAULT_MODULES = {
    "clock": True, "seconds": True, "date": False, "media": True, "media_controls": True, "progress": True,
    "volume": True, "apps": True, "cpu": False, "ram": False, "net": False, "battery": False, "focus": True,
}
MODULE_INFO = [
    ("clock", "Uhrzeit", "Digitale Uhr links in der Leiste"),
    ("seconds", "Sekunden", "Uhrzeit mit Sekunden anzeigen"),
    ("date", "Datum", "Wochentag und Datum unter der Uhr"),
    ("media", "Musik", "Cover, Titel und Artist des laufenden Songs"),
    ("media_controls", "Musik-Steuerung", "Zurück, Play/Pause und Weiter"),
    ("progress", "Song-Fortschritt", "Zeitleiste zum Spulen"),
    ("volume", "Lautstärke", "Regler mit Prozentanzeige"),
    ("apps", "Angepinnte Apps", "Schnellstart-Icons direkt in der Leiste"),
    ("cpu", "CPU", "Live-Auslastung in der Leiste"),
    ("ram", "RAM", "Arbeitsspeicher in der Leiste"),
    ("net", "Netzwerk", "Download / Upload in MB/s"),
    ("battery", "Akku", "Nur bei Laptops sichtbar"),
    ("focus", "Fokus-Timer", "Restzeit unter der Uhr anzeigen"),
]
DEFAULT_GENERAL = {"position": "center", "width": 650, "top_margin": 0, "dim": 145, "anim_ms": 220, "autostart": False}

APP_CATALOG = [
    ("finder", "Finder", "/System/Library/CoreServices/Finder.app", [], True),
    ("spotify", "Spotify", "/Applications/Spotify.app", [], True),
    ("discord", "Discord", "/Applications/Discord.app", [], True),
    ("vscode", "VS Code", "/Applications/Visual Studio Code.app", [], True),
    ("safari", "Safari", "/Applications/Safari.app", [], False),
    ("chrome", "Chrome", "/Applications/Google Chrome.app", [], False),
    ("music", "Musik", "/System/Applications/Music.app", [], False),
    ("steam", "Steam", "/Applications/Steam.app", [], False),
    ("obs", "OBS Studio", "/Applications/OBS.app", [], False),
    ("terminal", "Terminal", "/System/Applications/Utilities/Terminal.app", [], False),
    ("calc", "Rechner", "/System/Applications/Calculator.app", [], False),
    ("notes", "Notizen", "/System/Applications/Notes.app", [], False),
    ("activity", "Aktivitätsanzeige", "/System/Applications/Utilities/Activity Monitor.app", [], False),
    ("settings", "Systemeinstellungen", "/System/Applications/System Settings.app", [], False),
]


class ThemeBus(QObject):
    changed = Signal()


THEME_BUS = ThemeBus()


def _hex_alpha(color, opacity, min_alpha=0):
    c = QColor(color)
    a = max(min_alpha, min(255, round(255 * opacity / 100)))
    return c.name() if a >= 255 else f"#{a:02x}{c.red():02x}{c.green():02x}{c.blue():02x}"


def _mix(a, b, t):
    ca, cb = QColor(a), QColor(b)
    return QColor(
        round(ca.red() + (cb.red() - ca.red()) * t),
        round(ca.green() + (cb.green() - ca.green()) * t),
        round(ca.blue() + (cb.blue() - ca.blue()) * t),
    ).name()


def apply_theme(settings):
    global BG, BG_SOLID, TILE, BORDER, FG, MUTED, SURFACE, ACCENT, ON_ACCENT, HOVER, BORDER_HI
    global RADIUS, ANIM_MS, DIM_ALPHA
    t, g = settings.theme, settings.general
    tile_op = int(t.get("tile_opacity", 100))
    BG = _hex_alpha(t["bg"], int(t.get("bg_opacity", 100)), 2)
    BG_SOLID = QColor(t["bg"]).name()
    TILE = _hex_alpha(t["tile"], tile_op)
    BORDER = t["border"]
    FG = t["text"]
    MUTED = t["muted"]
    ACCENT = t["accent"]
    ON_ACCENT = "#0a0a0a" if QColor(ACCENT).lightnessF() > 0.55 else "#ffffff"
    HOVER = _hex_alpha(_mix(t["tile"], t["text"], 0.07), max(tile_op, 40))
    SURFACE = _hex_alpha(_mix(t["bg"], t["text"], 0.08), max(tile_op, 45))
    BORDER_HI = _mix(t["border"], t["text"], 0.18)
    RADIUS = int(t.get("radius", 16))
    ANIM_MS = int(g.get("anim_ms", 220))
    DIM_ALPHA = int(g.get("dim", 145))
    app = QApplication.instance()
    if app:
        app.setStyleSheet(app_stylesheet())
    THEME_BUS.changed.emit()


def set_blur(widget, enabled):
    return


LAUNCH_AGENT = Path.home() / "Library" / "LaunchAgents" / "ch.elgrande.topbar.plist"


def set_autostart(enabled):
    import plistlib

    if not enabled:
        LAUNCH_AGENT.unlink(missing_ok=True)
        return
    if getattr(sys, "frozen", False):
        args = [sys.executable]
    else:
        args = [sys.executable, str(Path(__file__).resolve())]
    LAUNCH_AGENT.parent.mkdir(parents=True, exist_ok=True)
    with open(LAUNCH_AGENT, "wb") as fh:
        plistlib.dump({"Label": "ch.elgrande.topbar", "ProgramArguments": args, "RunAtLoad": True}, fh)


def default_apps():
    apps = []
    for app_id, name, path, args, pinned in APP_CATALOG:
        candidates = [path, str(Path.home() / path.lstrip("/"))] if path.startswith("/Applications") else [path]
        found = next((c for c in candidates if os.path.exists(c)), None)
        if not found:
            continue
        apps.append({"id": app_id, "name": name, "path": found, "args": list(args), "kind": "file", "pinned": pinned})
    return apps


def launch_app(app):
    path, args = app.get("path", ""), app.get("args") or []
    if app.get("kind") == "url":
        open_target(path)
    elif path.endswith(".app") and args:
        open_target(path, *args)
    else:
        open_target(path)


_ICON_CACHE = {}


def app_pixmap(app, size=20):
    key = (app.get("path"), size)
    if key in _ICON_CACHE:
        return _ICON_CACHE[key]
    pix = None
    if app.get("kind") != "url":
        path = app.get("path", "")
        resolved = path if os.path.exists(path) else (shutil.which(path) or "")
        if resolved:
            icon = QFileIconProvider().icon(QFileInfo(resolved))
            if not icon.isNull():
                pix = icon.pixmap(size * 2, size * 2)
                if pix.isNull():
                    pix = None
    _ICON_CACHE[key] = pix
    return pix


class SettingsStore(QObject):
    changed = Signal(str)

    def __init__(self):
        super().__init__()
        try:
            data = json.loads(SETTINGS_FILE.read_text("utf-8"))
        except Exception:
            data = {}
        apps = data.get("apps")
        self.data = {
            "theme": {**DEFAULT_THEME, **data.get("theme", {})},
            "modules": {**DEFAULT_MODULES, **data.get("modules", {})},
            "general": {**DEFAULT_GENERAL, **data.get("general", {})},
            "apps": apps if isinstance(apps, list) else default_apps(),
        }

    @property
    def theme(self):
        return self.data["theme"]

    @property
    def modules(self):
        return self.data["modules"]

    @property
    def general(self):
        return self.data["general"]

    @property
    def apps(self):
        return self.data["apps"]

    def save(self):
        APP_DIR.mkdir(parents=True, exist_ok=True)
        tmp = SETTINGS_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.data, indent=2, ensure_ascii=False), "utf-8")
        tmp.replace(SETTINGS_FILE)

    def update(self, section, emit=True, **values):
        self.data[section].update(values)
        self.save()
        if emit:
            self.changed.emit(section)

    def set_apps(self, apps):
        self.data["apps"] = apps
        self.save()
        self.changed.emit("apps")

    def toggle_pin(self, app_id):
        for app in self.apps:
            if app.get("id") == app_id:
                app["pinned"] = not app.get("pinned")
        self.set_apps(self.apps)

    def remove_app(self, app_id):
        self.set_apps([a for a in self.apps if a.get("id") != app_id])

    def add_app(self, app):
        self.set_apps(self.apps + [app])

    def restore_default_apps(self):
        known = {a.get("id") for a in self.apps}
        self.set_apps(self.apps + [a for a in default_apps() if a["id"] not in known])

    def reset(self, section):
        if section == "theme":
            self.data["theme"] = dict(DEFAULT_THEME)
        elif section == "modules":
            self.data["modules"] = dict(DEFAULT_MODULES)
        elif section == "general":
            self.data["general"] = {**DEFAULT_GENERAL, "autostart": self.general.get("autostart", False)}
        self.save()
        self.changed.emit(section)


def menu_qss():
    return (
        f"QMenu{{background:{BG_SOLID};color:{FG};border:1px solid {BORDER};padding:4px;}}"
        f"QMenu::item{{padding:6px 18px;border-radius:4px;}}"
        f"QMenu::item:selected{{background:{SURFACE};}}"
    )


class ThemedLabel(QLabel):
    def __init__(self, text="", role="fg", font=None):
        super().__init__(text)
        self._role = role
        if font is not None:
            self.setFont(font)
        self._restyle()
        THEME_BUS.changed.connect(self._restyle)

    def _restyle(self):
        color = {"fg": FG, "muted": MUTED, "error": ERROR, "accent": ACCENT}.get(self._role, FG)
        self.setStyleSheet(f"color:{color};background:transparent;")


class Panel(QWidget):
    def __init__(self, radius=12):
        super().__init__()
        self._radius = radius
        THEME_BUS.changed.connect(self.update)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(QColor(BORDER), 1))
        p.setBrush(QColor(TILE))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), self._radius, self._radius)


class Switch(HoverWidget):
    toggled = Signal(bool)

    def __init__(self, checked=False):
        super().__init__()
        self._checked = bool(checked)
        self.setFixedSize(40, 22)
        self.clicked.connect(self._flip)

    def isChecked(self):
        return self._checked

    def setChecked(self, checked):
        self._checked = bool(checked)
        self.update()

    def _flip(self):
        self._checked = not self._checked
        self.update()
        self.toggled.emit(self._checked)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(ACCENT if self._checked else BORDER_HI))
        p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        d = r.height() - 6
        x = r.right() - 3 - d if self._checked else r.left() + 3
        p.setBrush(QColor(ON_ACCENT if self._checked else FG))
        p.drawEllipse(QRectF(x, r.top() + 3, d, d))


class ValueSlider(QWidget):
    valueChanged = Signal(int)
    committed = Signal(int)
    PAD = 8

    def __init__(self, minimum, maximum, value, width=180):
        super().__init__()
        self._min, self._max = minimum, maximum
        self._value = max(minimum, min(maximum, int(value)))
        self._dragging = False
        self._hover = False
        self.setFixedSize(width, 24)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMouseTracking(True)

    def value(self):
        return self._value

    def setValue(self, value, emit=False):
        value = max(self._min, min(self._max, int(round(value))))
        if value != self._value:
            self._value = value
            self.update()
            if emit:
                self.valueChanged.emit(value)

    def _value_at(self, x):
        span = self.width() - 2 * self.PAD
        ratio = max(0.0, min(1.0, (x - self.PAD) / span))
        return self._min + ratio * (self._max - self._min)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = True
            self.setValue(self._value_at(event.position().x()), emit=True)
            self.update()

    def mouseMoveEvent(self, event):
        if self._dragging:
            self.setValue(self._value_at(event.position().x()), emit=True)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self._dragging:
            self._dragging = False
            self.update()
            self.committed.emit(self._value)

    def wheelEvent(self, event):
        step = max(1, (self._max - self._min) // 50)
        self.setValue(self._value + (step if event.angleDelta().y() > 0 else -step), emit=True)
        self.committed.emit(self._value)

    def enterEvent(self, event):
        self._hover = True
        self.update()

    def leaveEvent(self, event):
        self._hover = False
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        cy = self.height() / 2
        span = self.width() - 2 * self.PAD
        ratio = (self._value - self._min) / max(1, self._max - self._min)
        x = self.PAD + span * ratio
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(BORDER_HI))
        p.drawRoundedRect(QRectF(self.PAD, cy - 2, span, 4), 2, 2)
        p.setBrush(QColor(ACCENT))
        p.drawRoundedRect(QRectF(self.PAD, cy - 2, x - self.PAD, 4), 2, 2)
        r = 8 if (self._hover or self._dragging) else 7
        p.drawEllipse(QPointF(x, cy), r, r)


class ColorSwatch(HoverWidget):
    colorPicked = Signal(str)

    def __init__(self, color, title):
        super().__init__()
        self._color, self._title = color, title
        self.setFixedSize(34, 34)
        self.setToolTip(title)
        self.clicked.connect(self._pick)

    def setColor(self, color):
        self._color = color
        self.update()

    def _pick(self):
        color = QColorDialog.getColor(QColor(self._color), self.window(), self._title)
        if color.isValid():
            self._color = color.name()
            self.update()
            self.colorPicked.emit(self._color)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(QColor(FG if self._hover else BORDER_HI), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 10, 10)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(self._color))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(4, 4, -4, -4), 7, 7)


class AppIconButton(HoverWidget):
    def __init__(self, app, glyph_font, size=28):
        super().__init__()
        self.app = app
        self._pix = app_pixmap(app, 18)
        self._font = glyph_font
        self.setFixedSize(size, size)
        self.setToolTip(app.get("name", ""))

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        if self._hover:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(HOVER))
            p.drawRoundedRect(QRectF(self.rect()), 8, 8)
        s = 18
        target = QRectF((self.width() - s) / 2, (self.height() - s) / 2, s, s)
        if self._pix:
            p.drawPixmap(target, self._pix, QRectF(self._pix.rect()))
        else:
            p.setPen(QColor(FG))
            p.setFont(self._font)
            glyph = GLYPH_GLOBE if self.app.get("kind") == "url" else GLYPH_APP
            paint_glyph(p, QRectF(self.rect()), glyph)


class AppTile(HoverWidget):
    pinToggled = Signal(str)

    def __init__(self, app, text_font, glyph_font):
        super().__init__()
        self.app = app
        self._pix = app_pixmap(app, 20)
        self._text_font, self._glyph_font = text_font, glyph_font
        self.setFixedHeight(44)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setToolTip(app.get("path", ""))

    def contextMenuEvent(self, event):
        menu = QMenu(self)
        menu.setStyleSheet(menu_qss())
        launch = QAction("Starten", menu)
        launch.triggered.connect(self.clicked.emit)
        pin = QAction("Von Leiste lösen" if self.app.get("pinned") else "An Leiste anpinnen", menu)
        pin.triggered.connect(lambda: self.pinToggled.emit(self.app.get("id", "")))
        menu.addAction(launch)
        menu.addAction(pin)
        menu.exec(event.globalPos())

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(QPen(QColor(BORDER_HI if self._hover else BORDER), 1))
        p.setBrush(QColor(HOVER if self._hover else TILE))
        p.drawRoundedRect(r, 10, 10)
        icon = QRectF(12, (self.height() - 20) / 2, 20, 20)
        if self._pix:
            p.drawPixmap(icon, self._pix, QRectF(self._pix.rect()))
        else:
            p.setPen(QColor(FG))
            p.setFont(self._glyph_font)
            paint_glyph(p, icon, GLYPH_GLOBE if self.app.get("kind") == "url" else GLYPH_APP)
        p.setPen(QColor(FG))
        p.setFont(self._text_font)
        text_rect = QRectF(42, 0, self.width() - 64, self.height())
        name = p.fontMetrics().elidedText(self.app.get("name", ""), Qt.TextElideMode.ElideRight, int(text_rect.width()))
        p.drawText(text_rect, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, name)
        if self.app.get("pinned"):
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(ACCENT))
            p.drawEllipse(QPointF(self.width() - 14, self.height() / 2), 3, 3)


class StatPill(QWidget):
    def __init__(self, title, title_font, value_font, width=46):
        super().__init__()
        self.title = QLabel(title)
        self.title.setFont(title_font)
        self.title.setStyleSheet(f"color:{MUTED};")
        self.value = QLabel("–")
        self.value.setFont(value_font)
        self.value.setStyleSheet(f"color:{FG};")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        lay.addStretch()
        lay.addWidget(self.title)
        lay.addWidget(self.value)
        lay.addStretch()
        self.setFixedWidth(width)


class SettingsWindow(CardWindow):
    def __init__(self, settings, fonts, tab=0):
        super().__init__(640)
        self.settings = settings
        self.f = fonts
        self.setWindowTitle("Einstellungen")
        self.switches = {}
        self.sliders = {}
        self.swatches = {}
        self.preset_chips = {}

        title = ThemedLabel("Einstellungen", "fg", fonts["heading"])
        sub = ThemedLabel("Design, Leiste und Apps anpassen. Änderungen gelten sofort.", "muted", fonts["hint"])
        head = QVBoxLayout()
        head.setSpacing(0)
        head.addWidget(title)
        head.addWidget(sub)
        close_btn = SquareButton(GLYPH_CLOSE, fonts["icon"], "Schliessen")
        close_btn.clicked.connect(self.close)
        top = QHBoxLayout()
        top.addLayout(head, 1)
        top.addWidget(close_btn, 0, Qt.AlignmentFlag.AlignTop)
        self.body.addLayout(top)

        self.tabs = Segmented(["Design", "Leiste", "Apps", "Allgemein"], fonts["tab"])
        self.body.addWidget(self.tabs, 0, Qt.AlignmentFlag.AlignLeft)

        self.stack = QStackedWidget()
        self.stack.setFixedHeight(500)
        for builder in (self._build_design, self._build_bar, self._build_apps, self._build_general):
            self.stack.addWidget(self._scroll(builder()))
        self.body.addWidget(self.stack)
        self.tabs.changed.connect(self.stack.setCurrentIndex)

        settings.changed.connect(self._on_changed)
        THEME_BUS.changed.connect(self.update)
        self.set_tab(tab)
        self._sync()

    def set_tab(self, index):
        self.tabs.setIndex(index)
        self.stack.setCurrentIndex(index)

    def _scroll(self, widget):
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setFrameShape(QFrame.Shape.NoFrame)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        area.setStyleSheet("QScrollArea{background:transparent;border:none;}")
        area.viewport().setAutoFillBackground(False)
        widget.setAutoFillBackground(False)
        widget.setStyleSheet("background:transparent;")
        area.setWidget(widget)
        return area

    def _page(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 4, 12, 8)
        lay.setSpacing(10)
        return page, lay

    def _section(self, lay, title, hint=None):
        lay.addSpacing(6)
        lay.addWidget(ThemedLabel(title.upper(), "muted", self.f["label"]))
        if hint:
            h = ThemedLabel(hint, "muted", self.f["hint"])
            h.setWordWrap(True)
            lay.addWidget(h)

    def _row(self, label, sub, *widgets):
        row = QHBoxLayout()
        row.setSpacing(12)
        col = QVBoxLayout()
        col.setSpacing(0)
        col.addWidget(ThemedLabel(label, "fg", self.f["row"]))
        if sub:
            col.addWidget(ThemedLabel(sub, "muted", self.f["hint"]))
        row.addLayout(col, 1)
        for w in widgets:
            row.addWidget(w, 0, Qt.AlignmentFlag.AlignVCenter)
        return row

    def _switch_row(self, section, key, label, sub, on_toggle=None):
        sw = Switch(self.settings.data[section].get(key, False))
        if on_toggle:
            sw.toggled.connect(on_toggle)
        else:
            sw.toggled.connect(lambda v, s=section, k=key: self._set(s, k, v))
        self.switches[(section, key)] = sw
        return self._row(label, sub, sw)

    def _slider_row(self, section, key, label, sub, lo, hi, suffix):
        value = self.settings.data[section].get(key, lo)
        slider = ValueSlider(lo, hi, value, 190)
        val = ThemedLabel(f"{value}{suffix}", "muted", self.f["small"])
        val.setFixedWidth(58)
        val.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        slider.valueChanged.connect(lambda v: val.setText(f"{v}{suffix}"))
        slider.committed.connect(lambda v, s=section, k=key: self._set(s, k, v))
        self.sliders[(section, key)] = (slider, val, suffix)
        return self._row(label, sub, slider, val)

    def _set(self, section, key, value):
        extra = {"preset": "Eigenes"} if section == "theme" else {}
        self.settings.update(section, **{key: value}, **extra)

    def _build_design(self):
        page, lay = self._page()
        self._section(lay, "Vorlagen", "Ein Klick übernimmt Farben, Transparenz und Blur.")
        grid = QGridLayout()
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(8)
        for i, name in enumerate(THEME_PRESETS):
            chip = Chip(name, self.f["chip"], width=QFontMetrics(self.f["chip"]).horizontalAdvance(name) + 28)
            chip.setFixedHeight(30)
            chip.clicked.connect(lambda n=name: self._apply_preset(n))
            self.preset_chips[name] = chip
            grid.addWidget(chip, i // 4, i % 4, Qt.AlignmentFlag.AlignLeft)
        lay.addLayout(grid)

        self._section(lay, "Farben", "Klick auf ein Feld öffnet den Farbwähler.")
        colors = QGridLayout()
        colors.setHorizontalSpacing(14)
        colors.setVerticalSpacing(10)
        for i, (key, label) in enumerate(THEME_COLORS):
            swatch = ColorSwatch(self.settings.theme[key], label)
            swatch.colorPicked.connect(lambda c, k=key: self._set("theme", k, c))
            self.swatches[key] = swatch
            cell = QHBoxLayout()
            cell.setSpacing(10)
            cell.addWidget(swatch)
            cell.addWidget(ThemedLabel(label, "fg", self.f["row"]), 1)
            colors.addLayout(cell, i // 3, i % 3)
        lay.addLayout(colors)

        self._section(lay, "Transparenz & Form")
        lay.addLayout(self._slider_row("theme", "bg_opacity", "Hintergrund-Deckkraft", "0 % = unsichtbar, nur die Elemente bleiben", 0, 100, " %"))
        lay.addLayout(self._slider_row("theme", "tile_opacity", "Kachel-Deckkraft", "Kacheln und Buttons im Dashboard", 0, 100, " %"))
        lay.addLayout(self._slider_row("theme", "radius", "Eckenradius", "Rundung der Leiste", 4, 28, " px"))
        lay.addLayout(self._switch_row("theme", "blur", "Blur-Effekt", "Nur in der Windows-Version verfügbar"))
        tip = ThemedLabel("Tipp: Hintergrund 0 % + Kacheln ca. 60 % ergibt den Glas-Look, bei dem nur die einzelnen Teile sichtbar sind.", "muted", self.f["hint"])
        tip.setWordWrap(True)
        lay.addWidget(tip)
        lay.addStretch()
        return page

    def _build_bar(self):
        page, lay = self._page()
        self._section(lay, "Module", "Wähle aus, was in der Leiste angezeigt wird.")
        for key, label, sub in MODULE_INFO:
            lay.addLayout(self._switch_row("modules", key, label, sub))

        self._section(lay, "Position & Grösse")
        self.position = Segmented(["Links", "Mitte", "Rechts"], self.f["tab"])
        self.position.changed.connect(lambda i: self._set("general", "position", ("left", "center", "right")[i]))
        lay.addLayout(self._row("Ausrichtung", "Wo die Leiste am oberen Rand sitzt", self.position))
        lay.addLayout(self._slider_row("general", "width", "Breite", "Breite der geschlossenen Leiste", 480, 1100, " px"))
        lay.addLayout(self._slider_row("general", "top_margin", "Abstand oben", "Abstand zum Bildschirmrand", 0, 40, " px"))
        lay.addStretch()
        return page

    def _build_apps(self):
        page, lay = self._page()
        self._section(lay, "Apps", "Angepinnte Apps erscheinen direkt in der Leiste. Alle Apps findest du im Dashboard unter „Apps“.")
        self.apps_box = QVBoxLayout()
        self.apps_box.setSpacing(8)
        lay.addLayout(self.apps_box)

        self._section(lay, "Hinzufügen")
        add_file = push_button("Programm wählen …", self.f["button"], primary=False, height=38)
        add_file.clicked.connect(self._add_program)
        restore = push_button("Standard-Apps", self.f["button"], primary=False, height=38)
        restore.clicked.connect(self.settings.restore_default_apps)
        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        buttons.addWidget(add_file)
        buttons.addWidget(restore)
        buttons.addStretch()
        lay.addLayout(buttons)

        self.url_name = line_edit(self.f["input"], "Name, z. B. YouTube")
        self.url_value = line_edit(self.f["input"], "https://…")
        add_url = push_button("Website hinzufügen", self.f["button"], height=40)
        add_url.clicked.connect(self._add_url)
        self.url_value.returnPressed.connect(self._add_url)
        url_row = QHBoxLayout()
        url_row.setSpacing(8)
        url_row.addWidget(self.url_name, 2)
        url_row.addWidget(self.url_value, 3)
        url_row.addWidget(add_url)
        lay.addLayout(url_row)
        self.apps_msg = ThemedLabel("", "muted", self.f["hint"])
        lay.addWidget(self.apps_msg)
        lay.addStretch()
        self._populate_apps()
        return page

    def _populate_apps(self):
        while self.apps_box.count():
            item = self.apps_box.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        if not self.settings.apps:
            self.apps_box.addWidget(ThemedLabel("Noch keine Apps. Füge unten welche hinzu.", "muted", self.f["hint"]))
            return
        for app in self.settings.apps:
            panel = Panel(10)
            panel.setFixedHeight(52)
            row = QHBoxLayout(panel)
            row.setContentsMargins(12, 6, 8, 6)
            row.setSpacing(10)
            icon = AppIconButton(app, self.f["icon_big"], 30)
            icon.setCursor(Qt.CursorShape.ArrowCursor)
            names = QVBoxLayout()
            names.setSpacing(0)
            names.addWidget(ThemedLabel(app.get("name", ""), "fg", self.f["row"]))
            path = app.get("path", "")
            path_lbl = ThemedLabel(path if len(path) < 58 else "…" + path[-56:], "muted", self.f["hint"])
            names.addWidget(path_lbl)
            pin = Switch(app.get("pinned"))
            pin.setToolTip("In der Leiste anpinnen")
            pin.toggled.connect(lambda _, i=app.get("id"): self.settings.toggle_pin(i))
            remove = SquareButton(GLYPH_CLOSE, self.f["icon"], "Entfernen")
            remove.clicked.connect(lambda i=app.get("id"): self.settings.remove_app(i))
            row.addWidget(icon)
            row.addLayout(names, 1)
            row.addWidget(ThemedLabel("Angepinnt", "muted", self.f["hint"]))
            row.addWidget(pin)
            row.addWidget(remove)
            self.apps_box.addWidget(panel)

    def _add_program(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Programm wählen", "/Applications",
            "Programme (*.app);;Alle Dateien (*)",
        )
        if not path:
            return
        path = os.path.normpath(path)
        self.settings.add_app({
            "id": f"custom-{secrets.token_hex(4)}", "name": Path(path).stem, "path": path,
            "args": [], "kind": "file", "pinned": True,
        })
        self.apps_msg.setText(f"„{Path(path).stem}“ hinzugefügt und angepinnt.")

    def _add_url(self):
        name, url = self.url_name.text().strip(), self.url_value.text().strip()
        if not url:
            self.apps_msg.setText("Bitte eine Adresse eingeben.")
            return
        if "://" not in url and not url.endswith(":"):
            url = "https://" + url
        if not name:
            name = url.split("://", 1)[-1].split("/", 1)[0]
        self.settings.add_app({
            "id": f"url-{secrets.token_hex(4)}", "name": name, "path": url,
            "args": [], "kind": "url", "pinned": True,
        })
        self.url_name.clear()
        self.url_value.clear()
        self.apps_msg.setText(f"„{name}“ hinzugefügt und angepinnt.")

    def _build_general(self):
        page, lay = self._page()
        self._section(lay, "Start")
        lay.addLayout(self._switch_row("general", "autostart", "Bei Anmeldung starten", "Top-Bar automatisch nach der Mac-Anmeldung öffnen", self._toggle_autostart))
        self.general_msg = ThemedLabel("", "error", self.f["hint"])
        lay.addWidget(self.general_msg)

        self._section(lay, "Dashboard")
        lay.addLayout(self._slider_row("general", "dim", "Abdunkelung", "Wie dunkel der Hintergrund beim Ausklappen wird", 0, 230, ""))
        lay.addLayout(self._slider_row("general", "anim_ms", "Animationsdauer", "0 = keine Animation", 0, 500, " ms"))

        self._section(lay, "Zurücksetzen")
        reset_theme = push_button("Design", self.f["button"], primary=False, height=38)
        reset_mods = push_button("Leiste", self.f["button"], primary=False, height=38)
        reset_general = push_button("Allgemein", self.f["button"], primary=False, height=38)
        reset_theme.clicked.connect(lambda: self.settings.reset("theme"))
        reset_mods.clicked.connect(lambda: (self.settings.reset("modules"), self.settings.reset("general")))
        reset_general.clicked.connect(lambda: self.settings.reset("general"))
        row = QHBoxLayout()
        row.setSpacing(8)
        for b in (reset_theme, reset_mods, reset_general):
            row.addWidget(b)
        row.addStretch()
        lay.addLayout(row)

        self._section(lay, "Daten")
        folder = ThemedLabel(str(APP_DIR), "muted", self.f["small"])
        folder.setWordWrap(True)
        open_btn = push_button("Ordner öffnen", self.f["button"], primary=False, height=38)
        open_btn.clicked.connect(self._open_folder)
        lay.addLayout(self._row("Datenordner", None, open_btn))
        lay.addWidget(folder)
        lay.addStretch()
        return page

    def _toggle_autostart(self, enabled):
        try:
            set_autostart(enabled)
            self.general_msg.setText("")
            self.settings.update("general", emit=False, autostart=enabled)
        except Exception as exc:
            self.general_msg.setText(f"Autostart konnte nicht gesetzt werden: {exc}")
            self.switches[("general", "autostart")].setChecked(not enabled)

    def _open_folder(self):
        APP_DIR.mkdir(parents=True, exist_ok=True)
        try:
            open_target(str(APP_DIR))
        except Exception:
            webbrowser.open(APP_DIR.as_uri())

    def _apply_preset(self, name):
        self.settings.update("theme", preset=name, **THEME_PRESETS[name])

    def _on_changed(self, section):
        if section == "apps":
            self._populate_apps()
        self._sync()

    def _sync(self):
        for (section, key), sw in self.switches.items():
            sw.setChecked(self.settings.data[section].get(key, False))
        for (section, key), (slider, val, suffix) in self.sliders.items():
            if not slider._dragging:
                v = self.settings.data[section].get(key, 0)
                slider.setValue(v)
                val.setText(f"{v}{suffix}")
        for key, swatch in self.swatches.items():
            swatch.setColor(self.settings.theme[key])
        current = self.settings.theme.get("preset")
        for name, chip in self.preset_chips.items():
            chip.setChecked(name == current)
        self.position.setIndex({"left": 0, "center": 1, "right": 2}.get(self.settings.general.get("position"), 1), emit=False)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.close()
        else:
            super().keyPressEvent(event)


class TopBar(QWidget):
    logoutRequested = Signal()
    settingsRequested = Signal(int)

    def __init__(self, store, settings, focus, worker):
        super().__init__()
        self.store, self.settings, self.focus, self.worker = store, settings, focus, worker
        self.mods = dict(settings.modules)
        self.gen = dict(settings.general)
        self.bar_w = int(self.gen.get("width", 650))
        self.exp_w = max(EXP_W, self.bar_w)
        self._profile_win = None
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.NoDropShadowWindowHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow)
        self._progress = 0.0
        self._expanded = False
        self.header = QWidget(self)
        m = self.mods

        icon_fam = icon_family()
        mono_fams = ["Share Tech Mono", "SF Mono", "Menlo"]
        sans_fams = ["Rajdhani", "SF Pro Display", "Helvetica Neue"]
        icon_font = make_font([icon_fam], 14)
        icon_small = make_font([icon_fam], 12)
        self.apps_glyph_font = make_font([icon_fam], 13)

        self.clock = QLabel()
        self.clock.setFont(make_font(mono_fams, 16))
        self.clock.setStyleSheet(f"color:{FG};")
        self.clock.setFixedWidth(84 if m["seconds"] else 56)
        self.clock.setVisible(m["clock"])
        self.date_label = QLabel()
        self.date_label.setFont(make_font(mono_fams, 10))
        self.date_label.setStyleSheet(f"color:{MUTED};")
        self.date_label.setVisible(m["date"])
        self._locale = QLocale(QLocale.Language.German, QLocale.Country.Switzerland)

        self.cover = CoverLabel(make_font([icon_fam], 13))
        self.title = ElideLabel("Nichts aktiv")
        self.title.setFont(make_font(sans_fams, 13, QFont.Weight.DemiBold))
        self.title.setStyleSheet(f"color:{FG};")
        self.artist = ElideLabel("")
        self.artist.setFont(make_font(sans_fams, 11))
        self.artist.setStyleSheet(f"color:{MUTED};")
        self.artist.hide()

        text_col = QVBoxLayout()
        text_col.setContentsMargins(0, 0, 0, 0)
        text_col.setSpacing(0)
        text_col.addStretch()
        text_col.addWidget(self.title)
        text_col.addWidget(self.artist)
        text_col.addStretch()

        self.btn_prev = IconButton(GLYPH_PREV, icon_small, 22, MUTED, FG)
        self.btn_play = PlayButton(icon_small)
        self.btn_next = IconButton(GLYPH_NEXT, icon_small, 22, MUTED, FG)
        for btn in (self.btn_prev, self.btn_play, self.btn_next):
            btn.setVisible(m["media_controls"])

        controls = QHBoxLayout()
        controls.setContentsMargins(0, 0, 0, 0)
        controls.setSpacing(4)
        controls.addWidget(self.btn_prev)
        controls.addWidget(self.btn_play)
        controls.addWidget(self.btn_next)

        track_row = QHBoxLayout()
        track_row.setContentsMargins(0, 0, 0, 0)
        track_row.setSpacing(10)
        track_row.addWidget(self.cover, 0, Qt.AlignmentFlag.AlignVCenter)
        track_row.addLayout(text_col, 1)
        track_row.addLayout(controls)

        time_font = make_font(mono_fams, 10)
        self.pos_label = QLabel("0:00")
        self.dur_label = QLabel("0:00")
        for lbl, align in ((self.pos_label, Qt.AlignmentFlag.AlignLeft), (self.dur_label, Qt.AlignmentFlag.AlignRight)):
            lbl.setFont(time_font)
            lbl.setStyleSheet(f"color:{MUTED};")
            lbl.setFixedWidth(34)
            lbl.setAlignment(align | Qt.AlignmentFlag.AlignVCenter)
        self.seekbar = SeekBar()

        self.timeline_row = QWidget()
        tl = QHBoxLayout(self.timeline_row)
        tl.setContentsMargins(0, 0, 0, 0)
        tl.setSpacing(4)
        tl.addWidget(self.pos_label)
        tl.addWidget(self.seekbar, 1)
        tl.addWidget(self.dur_label)
        self.timeline_row.hide()

        self.media_box = QWidget()
        media = QVBoxLayout(self.media_box)
        media.setContentsMargins(0, 6, 0, 6)
        media.setSpacing(2)
        media.addStretch()
        media.addLayout(track_row)
        media.addWidget(self.timeline_row)
        media.addStretch()

        pill_title = make_font(sans_fams, 9, QFont.Weight.DemiBold)
        pill_title.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 1.0)
        pill_value = make_font(mono_fams, 12)
        self.stat_pills = {}
        stats_row = QHBoxLayout()
        stats_row.setContentsMargins(0, 0, 0, 0)
        stats_row.setSpacing(10)
        for key, title, width in (("cpu", "CPU", 40), ("ram", "RAM", 40), ("net", "NETZ ↓/↑", 74), ("battery", "AKKU", 44)):
            if not m.get(key):
                continue
            if key == "battery":
                try:
                    if psutil.sensors_battery() is None:
                        continue
                except Exception:
                    continue
            pill = StatPill(title, pill_title, pill_value, width)
            self.stat_pills[key] = pill
            stats_row.addWidget(pill)

        self.apps_row = QHBoxLayout()
        self.apps_row.setContentsMargins(0, 0, 0, 0)
        self.apps_row.setSpacing(2)

        self.speaker = IconButton(GLYPH_VOL[3], icon_font, 22, FG, FG)
        self.slider = VolumeSlider()
        self.percent = QLabel("0%")
        self.percent.setFont(make_font(mono_fams, 11))
        self.percent.setFixedWidth(34)
        self.percent.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.percent.setStyleSheet(f"color:{MUTED};")

        self.vol_box = QWidget()
        vol = QHBoxLayout(self.vol_box)
        vol.setContentsMargins(0, 0, 0, 0)
        vol.setSpacing(6)
        vol.addWidget(self.speaker)
        vol.addWidget(self.slider)
        vol.addWidget(self.percent)

        self.focus_label = QLabel("")
        self.focus_label.setFont(make_font(mono_fams, 10))
        self.focus_label.setStyleSheet(f"color:{MUTED};")
        self.focus_label.hide()
        clock_col = QVBoxLayout()
        clock_col.setContentsMargins(0, 0, 0, 0)
        clock_col.setSpacing(0)
        clock_col.addStretch()
        clock_col.addWidget(self.clock)
        clock_col.addWidget(self.date_label)
        clock_col.addWidget(self.focus_label)
        clock_col.addStretch()

        self.grid_btn = GridButton()

        root = QHBoxLayout(self.header)
        root.setContentsMargins(14, 0, 16, 0)
        root.setSpacing(14)
        root.addWidget(self.grid_btn)
        root.addLayout(clock_col)
        if m["media"]:
            root.addWidget(self.media_box, 1)
        else:
            root.addStretch(1)
        if self.stat_pills:
            root.addLayout(stats_row)
        if m["apps"]:
            root.addLayout(self.apps_row)
        if m["volume"]:
            root.addWidget(self.vol_box)
        self.media_box.setMinimumWidth(200)
        self._root_layout = root

        self.dashboard = Dashboard(self, self.store, self.settings, self.focus, icon_fam, mono_fams, sans_fams)
        self.dashboard.profileRequested.connect(self.open_profile)
        self.dashboard.logoutRequested.connect(self._logout)
        self.dashboard.settingsRequested.connect(self._open_settings)
        self.focus.changed.connect(self._update_focus_label)
        self.focus.finished.connect(self._focus_finished)
        self._focus_done_until = 0.0
        self.dash_fx = QGraphicsOpacityEffect(self.dashboard)
        self.dash_fx.setOpacity(0.0)
        self.dashboard.setGraphicsEffect(self.dash_fx)
        self.dashboard.hide()
        self.dashboard.closeRequested.connect(lambda: self.set_expanded(False))
        self.dashboard.quitRequested.connect(QApplication.quit)

        self.backdrop = Backdrop()
        self.backdrop.clicked.connect(lambda: self.set_expanded(False))

        self.expand_anim = QPropertyAnimation(self, b"progress", self)
        self.expand_anim.setDuration(ANIM_MS)
        self.expand_anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        self.grid_btn.clicked.connect(self.toggle_dashboard)

        self.volume = None
        if m["volume"]:
            try:
                self.volume = SystemVolume(self)
                self.volume.updated.connect(self._on_volume_polled)
            except Exception:
                traceback.print_exc()
                self.slider.setEnabled(False)
                self.speaker.setEnabled(False)
                self.percent.setText("--")

        self._muted_ui = None
        self._pending_vol = None
        self._last_user_vol = 0.0
        self.vol_apply = QTimer(self)
        self.vol_apply.setSingleShot(True)
        self.vol_apply.setInterval(80)
        self.vol_apply.timeout.connect(self._apply_volume)

        self.slider.valueChanged.connect(self._on_slider)
        self.speaker.clicked.connect(self._toggle_mute)

        self._tl_pos, self._tl_dur, self._tl_playing, self._tl_stamp = 0.0, 0.0, False, time.monotonic()
        self._ignore_timeline_until = 0.0

        self.fast_timer = QTimer(self)
        self.fast_timer.timeout.connect(self._fast_tick)
        self.fast_timer.start(250)

        self.vol_timer = QTimer(self)
        self.vol_timer.timeout.connect(self._sync_volume)
        if self.volume:
            self.vol_timer.start(1000)

        self.top_timer = QTimer(self)
        self.top_timer.timeout.connect(self._keep_on_top)
        self.top_timer.start(1500)

        self._net_last = None
        self.stats_timer = QTimer(self)
        self.stats_timer.setInterval(2000)
        self.stats_timer.timeout.connect(self._update_stats)
        if self.stat_pills:
            psutil.cpu_percent(None)
            self._net_last = (time.monotonic(), psutil.net_io_counters())
            QTimer.singleShot(400, self._update_stats)
            self.stats_timer.start()

        self.worker.track.connect(self._on_track)
        self.worker.timeline.connect(self._on_timeline)
        self.settings.changed.connect(self._on_settings_changed)

        self.btn_prev.clicked.connect(lambda: self.worker.command("prev"))
        self.btn_next.clicked.connect(lambda: self.worker.command("next"))
        self.btn_play.clicked.connect(self._toggle_play)
        self.seekbar.seekRequested.connect(self._seek)

        if self.worker.last_track:
            self._on_track(*self.worker.last_track)
        if self.worker.last_timeline:
            pos, dur, playing, stamp = self.worker.last_timeline
            if playing:
                pos += time.monotonic() - stamp
            self._on_timeline(min(pos, dur) if dur else pos, dur, playing)

        self.refresh_apps()
        self._update_focus_label()
        self._fast_tick()
        self._sync_volume()
        self._fit_width()

    def _fit_width(self):
        self._root_layout.activate()
        needed = self._root_layout.minimumSize().width()
        self.bar_w = min(max(int(self.gen.get("width", 650)), needed), self._screen_geo().width() - 24)
        self.exp_w = max(EXP_W, self.bar_w)
        self._apply_geometry()

    def refresh_apps(self):
        while self.apps_row.count():
            item = self.apps_row.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        if not self.mods.get("apps"):
            return
        for app in self.settings.apps:
            if app.get("pinned"):
                btn = AppIconButton(app, self.apps_glyph_font)
                btn.clicked.connect(lambda a=app: self._launch(a))
                self.apps_row.addWidget(btn)

    def _launch(self, app):
        try:
            launch_app(app)
        except Exception:
            traceback.print_exc()

    def _on_settings_changed(self, section):
        if section == "apps":
            self.refresh_apps()
            self.dashboard.refresh_apps()
            self._fit_width()

    def _open_settings(self, tab=0):
        self.set_expanded(False)
        QTimer.singleShot(ANIM_MS, lambda: self.settingsRequested.emit(tab))

    def _update_stats(self):
        p = self.stat_pills
        if "cpu" in p:
            p["cpu"].value.setText(f"{psutil.cpu_percent(None):.0f}%")
        if "ram" in p:
            p["ram"].value.setText(f"{psutil.virtual_memory().percent:.0f}%")
        if "net" in p:
            now, counters = time.monotonic(), psutil.net_io_counters()
            if self._net_last:
                t0, c0 = self._net_last
                dt = max(0.001, now - t0)
                down = (counters.bytes_recv - c0.bytes_recv) / dt / 1e6
                up = (counters.bytes_sent - c0.bytes_sent) / dt / 1e6
                p["net"].value.setText(f"{down:.1f}/{up:.1f}")
            self._net_last = (now, counters)
        if "battery" in p:
            try:
                b = psutil.sensors_battery()
                p["battery"].value.setText(f"{b.percent:.0f}%{'+' if b.power_plugged else ''}")
            except Exception:
                p["battery"].value.setText("–")


    def _get_progress(self):
        return self._progress

    def _set_progress(self, value):
        self._progress = max(0.0, min(1.0, float(value)))
        self._apply_geometry()

    progress = Property(float, _get_progress, _set_progress)

    def _screen_geo(self):
        return (self.screen() or QApplication.primaryScreen()).geometry()

    def _apply_geometry(self):
        p = self._progress
        w = round(self.bar_w + (self.exp_w - self.bar_w) * p)
        h = round(BAR_H + (EXP_H - BAR_H) * p)
        geo = (self.screen() or QApplication.primaryScreen()).availableGeometry()
        position = self.gen.get("position", "center")
        if position == "left":
            x = geo.x() + 12
        elif position == "right":
            x = geo.x() + geo.width() - w - 12
        else:
            x = geo.x() + (geo.width() - w) // 2
        target = (x, geo.y() + int(self.gen.get("top_margin", 0)), w, h)
        if (self.x(), self.y(), self.width(), self.height()) != target:
            self.setGeometry(*target)
        self.dashboard.setVisible(p > 0.001)
        self.dash_fx.setOpacity(max(0.0, min(1.0, (p - 0.25) / 0.75)))
        self._layout_children()
        self.update()

    def _layout_children(self):
        self.header.setGeometry(0, 0, self.width(), BAR_H)
        self.dashboard.move((self.width() - EXP_W) // 2, BAR_H - round((1 - self._progress) * 10))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._layout_children()

    def toggle_dashboard(self):
        self.set_expanded(not self._expanded)

    def set_expanded(self, expanded):
        if expanded == self._expanded:
            return
        self._expanded = expanded
        self.grid_btn.setActive(expanded)
        if expanded:
            self.backdrop.fade_in(self._screen_geo())
            self.dashboard.start()
            set_topmost(self)
            QTimer.singleShot(40, lambda: set_topmost(self))
        else:
            self.dashboard.stop()
            self.backdrop.fade_out()
        self.expand_anim.stop()
        self.expand_anim.setStartValue(self._progress)
        self.expand_anim.setEndValue(1.0 if expanded else 0.0)
        self.expand_anim.start()

    def _keep_on_top(self):
        if not self.isVisible():
            self.show()
        if self.expand_anim.state() != QPropertyAnimation.State.Running:
            self._apply_geometry()
        if self.backdrop.isVisible():
            self.backdrop.setGeometry(self._screen_geo())
            set_topmost(self.backdrop, 24)
        set_topmost(self)

    def _fast_tick(self):
        text = QTime.currentTime().toString("HH:mm:ss" if self.mods["seconds"] else "HH:mm")
        if self.clock.text() != text:
            self.clock.setText(text)
            if self.mods["date"]:
                self.date_label.setText(self._locale.toString(QDate.currentDate(), "ddd, d. MMM").upper())
        self._render_timeline()

    def _update_volume_ui(self, value, muted):
        self.percent.setText(f"{value}%")
        self.percent.setStyleSheet(f"color:{BORDER_HI if muted else MUTED};")
        glyph = GLYPH_MUTE if (muted or value == 0) else GLYPH_VOL[min(3, 1 + value // 34)]
        if self.speaker.text() != glyph:
            self.speaker.setText(glyph)
        if self._muted_ui != muted:
            self._muted_ui = muted
            self.speaker.setColors(MUTED if muted else FG, FG)
            self.slider.setMuted(muted)

    def _on_slider(self, value):
        self._pending_vol = value
        self._last_user_vol = time.monotonic()
        self._update_volume_ui(value, False if value > 0 else bool(self._muted_ui))
        if not self.vol_apply.isActive():
            self.vol_apply.start()

    def _apply_volume(self):
        if not self.volume or self._pending_vol is None:
            return
        value, self._pending_vol = self._pending_vol, None
        self.volume.set(value)
        try:
            if value > 0 and self.volume.muted():
                self.volume.set_muted(False)
        except Exception:
            pass

    def _toggle_mute(self):
        if not self.volume:
            return
        try:
            self.volume.set_muted(not self.volume.muted())
            self._update_volume_ui(self.volume.get(), self.volume.muted())
        except Exception:
            traceback.print_exc()

    def _sync_volume(self):
        if not self.volume or self.slider.isDragging() or self.vol_apply.isActive():
            return
        if time.monotonic() - self._last_user_vol < 0.8:
            return
        self.volume.poll()

    def _on_volume_polled(self, value, muted):
        if self.slider.isDragging() or self.vol_apply.isActive():
            return
        if time.monotonic() - self._last_user_vol < 0.8:
            return
        if not self.volume.available:
            self.percent.setText("--")
            return
        self.slider.setValue(value)
        self._update_volume_ui(value, muted)

    def _toggle_play(self):
        self._tl_pos = self._current_pos()
        self._tl_stamp = time.monotonic()
        self._tl_playing = not self._tl_playing
        self.btn_play.setPlaying(self._tl_playing)
        self._ignore_timeline_until = time.monotonic() + 0.6
        self.worker.command("toggle")

    def _seek(self, ratio):
        if self._tl_dur <= 0:
            return
        target = ratio * self._tl_dur
        self._tl_pos, self._tl_stamp = target, time.monotonic()
        self._ignore_timeline_until = time.monotonic() + 1.0
        self._render_timeline()
        self.worker.command("seek", target)

    def _on_track(self, title, artist, thumb):
        if not title and not artist:
            self.title.setFullText("Nichts aktiv")
            self.artist.hide()
            self.cover.set_cover(b"")
            return
        self.title.setFullText(title or "Unbekannter Titel")
        self.artist.setFullText(artist)
        self.artist.setVisible(bool(artist))
        self.cover.set_cover(thumb)

    def _on_timeline(self, position, duration, playing):
        if time.monotonic() < self._ignore_timeline_until:
            self._tl_dur = duration or self._tl_dur
            return
        self._tl_pos, self._tl_dur, self._tl_playing = position, duration, playing
        self._tl_stamp = time.monotonic()
        self.btn_play.setPlaying(playing)
        self._render_timeline()

    def _current_pos(self):
        pos = self._tl_pos + (time.monotonic() - self._tl_stamp if self._tl_playing else 0.0)
        return min(pos, self._tl_dur) if self._tl_dur else pos

    def _render_timeline(self):
        if self._tl_dur <= 0 or not (self.mods["media"] and self.mods["progress"]):
            if self.timeline_row.isVisible():
                self.timeline_row.hide()
            return
        if not self.timeline_row.isVisible():
            self.timeline_row.show()
        if self.seekbar.isDragging():
            pos = self.seekbar.displayRatio() * self._tl_dur
        else:
            pos = self._current_pos()
            self.seekbar.setRatio(pos / self._tl_dur)
        self.pos_label.setText(fmt_time(pos))
        self.dur_label.setText(fmt_time(self._tl_dur))

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(QColor(BORDER), 1))
        p.setBrush(QColor(BG))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), RADIUS, RADIUS)
        if self._progress > 0.001:
            line = QColor(BORDER)
            line.setAlphaF(min(1.0, self._progress * 1.5))
            p.setPen(QPen(line, 1))
            p.drawLine(QPointF(18, BAR_H - 0.5), QPointF(self.width() - 18, BAR_H - 0.5))

    def _update_focus_label(self):
        if not self.mods.get("focus"):
            self.focus_label.hide()
            return
        if time.monotonic() < self._focus_done_until and not self.focus.active:
            return
        if self.focus.active:
            prefix = "FOKUS" if self.focus.running else "PAUSE"
            self.focus_label.setText(f"{prefix} {fmt_clock(self.focus.remaining)}")
            self.focus_label.setStyleSheet(f"color:{MUTED};")
            self.focus_label.show()
        else:
            self.focus_label.hide()

    def _focus_finished(self):
        if not self.mods.get("focus"):
            return
        self._focus_done_until = time.monotonic() + 10
        self.focus_label.setText("FOKUS FERTIG")
        self.focus_label.setStyleSheet(f"color:{FG};")
        self.focus_label.show()
        try:
            subprocess.Popen(["afplay", "/System/Library/Sounds/Glass.aiff"])
        except Exception:
            pass
        QTimer.singleShot(10000, self._update_focus_label)

    def open_profile(self):
        self.set_expanded(False)
        if self._profile_win is None:
            self._profile_win = ProfileWindow(self.store, card_fonts())
            self._profile_win.destroyed.connect(lambda: setattr(self, "_profile_win", None))
            self._profile_win.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        win = self._profile_win
        win.center_on_screen()

        def show():
            win.show()
            win.raise_()
            win.activateWindow()
            set_topmost(win)

        QTimer.singleShot(ANIM_MS, show)

    def _logout(self):
        self.set_expanded(False)
        if self._profile_win:
            self._profile_win.close()
        self.logoutRequested.emit()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape and self._expanded:
            self.set_expanded(False)
        else:
            super().keyPressEvent(event)

    def contextMenuEvent(self, event):
        menu = QMenu(self)
        menu.setStyleSheet(menu_qss())
        settings_action = QAction("Einstellungen", menu)
        settings_action.triggered.connect(lambda: self._open_settings(0))
        menu.addAction(settings_action)
        apps_action = QAction("Apps verwalten", menu)
        apps_action.triggered.connect(lambda: self._open_settings(2))
        menu.addAction(apps_action)
        menu.addSeparator()
        quit_action = QAction("Beenden", menu)
        quit_action.triggered.connect(QApplication.quit)
        menu.addAction(quit_action)
        menu.exec(event.globalPos())

    def shutdown(self):
        for timer in (self.fast_timer, self.vol_timer, self.top_timer, self.stats_timer, self.vol_apply):
            timer.stop()
        self.expand_anim.stop()
        for signal, slot in (
            (self.worker.track, self._on_track),
            (self.worker.timeline, self._on_timeline),
            (self.focus.changed, self._update_focus_label),
            (self.focus.finished, self._focus_finished),
            (self.settings.changed, self._on_settings_changed),
        ):
            try:
                signal.disconnect(slot)
            except (RuntimeError, TypeError):
                pass
        self.dashboard.shutdown()
        self.backdrop.hide()
        if self._profile_win:
            self._profile_win.close()


class AppController(QObject):
    def __init__(self, store, settings):
        super().__init__()
        self.store = store
        self.settings = settings
        self.bar = None
        self.auth = None
        self.settings_win = None
        self.focus = FocusTimer(self)
        self.worker = MediaWorker()
        self.worker.start()
        self.rebuild_timer = QTimer(self)
        self.rebuild_timer.setSingleShot(True)
        self.rebuild_timer.setInterval(250)
        self.rebuild_timer.timeout.connect(self.rebuild_bar)
        settings.changed.connect(self._on_settings)
        apply_theme(settings)
        if store.exists() and store.remember:
            self.start_bar()
        else:
            self.show_auth()

    def _on_settings(self, section):
        if section in ("theme", "general"):
            apply_theme(self.settings)
        if section in ("theme", "modules", "general"):
            self.rebuild_timer.start()

    def show_auth(self):
        self.auth = AuthWindow(self.store, card_fonts())
        self.auth.authenticated.connect(self.start_bar)
        self.auth.center_on_screen()
        self.auth.show()
        self.auth.raise_()
        self.auth.activateWindow()

    def start_bar(self):
        if self.auth:
            self.auth.deleteLater()
            self.auth = None
        self.bar = TopBar(self.store, self.settings, self.focus, self.worker)
        self.bar.logoutRequested.connect(self.logout)
        self.bar.settingsRequested.connect(self.open_settings)
        self.bar.show()
        set_blur(self.bar, bool(self.settings.theme.get("blur")))
        self.bar._keep_on_top()

    def _dispose_bar(self):
        bar, self.bar = self.bar, None
        if bar:
            bar.shutdown()
            bar.hide()
            bar.backdrop.deleteLater()
            bar.deleteLater()

    def rebuild_bar(self):
        if self.bar is None:
            return
        self._dispose_bar()
        self.start_bar()
        if self.settings_win:
            set_topmost(self.settings_win)

    def open_settings(self, tab=0):
        if self.settings_win is None:
            self.settings_win = SettingsWindow(self.settings, card_fonts(), tab)
            self.settings_win.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
            self.settings_win.destroyed.connect(lambda: setattr(self, "settings_win", None))
            self.settings_win.center_on_screen()
        else:
            self.settings_win.set_tab(tab)
        win = self.settings_win
        win.show()
        win.raise_()
        win.activateWindow()
        set_topmost(win)

    def logout(self):
        self.store.update(remember=False)
        if self.settings_win:
            self.settings_win.close()
        self.focus.reset()
        self._dispose_bar()
        QTimer.singleShot(0, self.show_auth)

    def shutdown(self):
        self.rebuild_timer.stop()
        if self.bar:
            self.bar.shutdown()
        self.worker.stop()
        self.worker.wait(3000)


def main():
    import signal

    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w")
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w")
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    signal.signal(signal.SIGINT, lambda *_: QApplication.quit())
    store = ProfileStore()
    settings = SettingsStore()
    controller = AppController(store, settings)
    app.aboutToQuit.connect(controller.shutdown)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
