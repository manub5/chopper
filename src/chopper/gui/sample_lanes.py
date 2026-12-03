"""Scrollable sample rows mapped to the waveform's actual time-to-pixel transform."""

import math
from dataclasses import dataclass
from typing import Literal

from PySide6.QtCore import QEvent, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QContextMenuEvent, QKeyEvent, QPainter, QPen
from PySide6.QtWidgets import QAbstractScrollArea, QApplication, QMenu, QWidget

from chopper.gui.lane_layout import CATEGORIES, LanePlacement, layout_samples
from chopper.gui.presentation import format_time, sample_type_label
from chopper.gui.sample_state import SampleState
from chopper.gui.theme import LIGHT, ThemePalette
from chopper.gui.waveform_view import WaveformView

_ROW_HEIGHT = 26
_HEADER_HEIGHT = 24
_EDGE_WIDTH = 6
_FINE_DRAG_STEP_PIXELS = 4
_FINE_DRAG_STEP_MS = 5


@dataclass
class _BoundaryDrag:
    item_id: int
    boundary: Literal["start", "end"]
    initial_offset: int
    press_x: float
    ms_per_pixel: float | None
    moved: bool = False


class SampleLanesView(QAbstractScrollArea):
    sample_export_requested = Signal(int)
    sample_stem_requested = Signal(int)

    def __init__(self, state: SampleState, parent: QWidget | None = None):
        super().__init__(parent)
        self.state = state
        self._theme = LIGHT
        self._waveform: WaveformView | None = None
        self._placements: tuple[LanePlacement, ...] = ()
        self._tops: dict[int, int] = {}
        self._headers: list[tuple[str, int]] = []
        self._content_height = 0
        self._last_active: int | None = None
        self._boundary_drag: _BoundaryDrag | None = None
        self._pressed: tuple[QPointF, int | None, Qt.KeyboardModifier, list[float], Qt.MouseButton] | None = (
            None
        )
        self.setFrameShape(QAbstractScrollArea.Shape.NoFrame)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setMinimumHeight(_HEADER_HEIGHT + _ROW_HEIGHT + 6)
        self.viewport().setMouseTracking(True)
        self.verticalScrollBar().valueChanged.connect(lambda _value: self.viewport().update())
        state.changed.connect(self._sync)
        self._sync()

    def apply_theme(self, palette: ThemePalette) -> None:
        self._theme = palette
        self.setPalette(palette.to_qpalette())
        self.viewport().update()

    def link_time_axis(self, waveform: WaveformView) -> None:
        self._waveform = waveform
        # Reserve the same scrollbar gutter even when there are no overlapping rows.
        waveform.setViewportMargins(0, 0, self.verticalScrollBar().sizeHint().width(), 0)
        waveform.getViewBox().sigXRangeChanged.connect(lambda *_: self.viewport().update())
        waveform.getViewBox().sigResized.connect(lambda *_: self.viewport().update())
        self.viewport().update()

    def _sync(self) -> None:
        drag = self._boundary_drag
        if drag is not None and not any(item.id == drag.item_id for item in self.state.items):
            self._clear_boundary_drag()
        self._placements = layout_samples(self.state.items)
        self.setVisible(bool(self._placements))
        self._tops.clear()
        self._headers.clear()
        y = 0
        for category in CATEGORIES:
            group = [placement for placement in self._placements if placement.category == category]
            if not group:
                continue
            label = (
                "One-shots"
                if category[0] == "shot"
                else {
                    4.0: "4-bar loops",
                    2.0: "2-bar loops",
                    1.0: "1-bar loops",
                    0.5: "½-bar loops",
                    0.25: "¼-bar loops",
                }[category[1]]
            )
            self._headers.append((label, y))
            y += _HEADER_HEIGHT
            for placement in group:
                self._tops[placement.item_id] = y + placement.row * _ROW_HEIGHT
            y += (max(placement.row for placement in group) + 1) * _ROW_HEIGHT + 6
        self._content_height = y
        self._update_scroll_range()
        if self.state.active_id != self._last_active:
            self._last_active = self.state.active_id
            if self._last_active is not None:
                self.reveal(self._last_active)
        self.viewport().update()

    def _update_scroll_range(self) -> None:
        self.verticalScrollBar().setRange(0, max(0, self._content_height - self.viewport().height()))
        self.verticalScrollBar().setPageStep(self.viewport().height())

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._update_scroll_range()

    def _time_x(self, seconds: float) -> float:
        if self._waveform is None:
            return 0.0
        waveform = self._waveform
        scene_point = waveform.getViewBox().mapViewToScene(QPointF(seconds, 0))
        # Keep fractional pixels; integer QWidget origins cancel separately.
        origin = self.viewport().mapFromGlobal(
            waveform.viewport().mapToGlobal(waveform.viewport().rect().topLeft())
        )
        viewport_point = waveform.viewportTransform().map(scene_point)
        return origin.x() + viewport_point.x()

    def sample_rect(self, item_id: int) -> QRectF:
        placement = next(p for p in self._placements if p.item_id == item_id)
        left = self._time_x(placement.start_seconds)
        right = self._time_x(placement.end_seconds)
        return QRectF(
            left, self._tops[item_id] - self.verticalScrollBar().value(), right - left, _ROW_HEIGHT - 2
        )

    def sample_tooltip(self, item_id: int) -> str:
        candidate = next(item.candidate for item in self.state.items if item.id == item_id)
        label = sample_type_label(candidate)
        tempo = f"{candidate.bpm:.1f} BPM" if candidate.bpm else "Unknown tempo"
        return (
            f"{label}\n{tempo}\nLength: {format_time(candidate.duration_seconds)}\n"
            f"Position: {format_time(candidate.start_seconds)}"
        )

    def reveal(self, item_id: int) -> None:
        if item_id not in self._tops:
            return
        bar = self.verticalScrollBar()
        top = self._tops[item_id]
        if top < bar.value():
            bar.setValue(top)
        elif top + _ROW_HEIGHT > bar.value() + self.viewport().height():
            bar.setValue(top + _ROW_HEIGHT - self.viewport().height())

    def paintEvent(self, event) -> None:
        painter = QPainter(self.viewport())
        painter.fillRect(self.viewport().rect(), self.palette().base())
        painter.setPen(self.palette().text().color())
        for label, y in self._headers:
            painter.drawText(
                QRectF(4, y - self.verticalScrollBar().value(), self.viewport().width() - 8, _HEADER_HEIGHT),
                Qt.AlignmentFlag.AlignVCenter,
                label,
            )
        for placement in self._placements:
            rect = self.sample_rect(placement.item_id)
            if not rect.intersects(QRectF(self.viewport().rect())):
                continue
            color = self._theme.sample_color(
                placement.category[0], marked=placement.item_id in self.state.marked_ids
            )
            painter.setBrush(color)
            painter.setPen(
                QPen(
                    QColor(self._theme.active)
                    if placement.item_id == self.state.active_id
                    else color.darker(130),
                    2 if placement.item_id == self.state.active_id else 1,
                )
            )
            painter.drawRect(rect)
            if placement.item_id == self.state.playing_id:
                painter.setPen(QColor(self._theme.sample_text))
                painter.drawText(rect.adjusted(3, 0, -3, 0), Qt.AlignmentFlag.AlignVCenter, "▶")

    def _hit(self, point: QPointF) -> int | None:
        return next(
            (p.item_id for p in self._placements if self.sample_rect(p.item_id).contains(point)), None
        )

    def _edge_at(self, point: QPointF) -> tuple[int, Literal["start", "end"]] | None:
        if not QRectF(self.viewport().rect()).contains(point):
            return None
        nearest: tuple[int, Literal["start", "end"]] | None = None
        closest = (float(_EDGE_WIDTH + 1), True)
        width = self.viewport().width()
        for placement in self._placements:
            rect = self.sample_rect(placement.item_id)
            if not rect.top() <= point.y() <= rect.bottom():
                continue
            edges: tuple[tuple[Literal["start", "end"], float], ...] = (
                ("start", rect.left()),
                ("end", rect.right()),
            )
            for boundary, x in edges:
                gap = abs(point.x() - x)
                # At a shared edge, prefer the rectangle under the pointer.
                rank = (gap, not rect.left() < point.x() < rect.right())
                if 0 <= x < width and gap <= _EDGE_WIDTH and rank < closest:
                    nearest = (placement.item_id, boundary)
                    closest = rank
        return nearest

    def _move_boundary(self, point: QPointF) -> None:
        drag = self._boundary_drag
        if drag is None:
            return
        dx = point.x() - drag.press_x
        if drag.ms_per_pixel is None:
            steps = math.trunc(dx / _FINE_DRAG_STEP_PIXELS)
            delta = steps * _FINE_DRAG_STEP_MS
        else:
            delta = round(dx * drag.ms_per_pixel)
        if delta != 0 or drag.moved:
            drag.moved = True
            self.state.drag_boundary_to(drag.item_id, drag.boundary, drag.initial_offset + delta)

    def _clear_boundary_drag(self) -> None:
        self._boundary_drag = None
        self._pressed = None
        self.viewport().unsetCursor()

    def _cancel_boundary_drag(self) -> None:
        drag = self._boundary_drag
        if drag is not None:
            self._clear_boundary_drag()
            self.state.set_boundary_offset(drag.item_id, drag.boundary, drag.initial_offset)

    def _update_edge_cursor(self, point: QPointF) -> None:
        if self._waveform is not None and self._edge_at(point) is not None:
            self.viewport().setCursor(Qt.CursorShape.SizeHorCursor)
        else:
            self.viewport().unsetCursor()

    def event(self, event: QEvent) -> bool:
        if (
            event.type() == QEvent.Type.ShortcutOverride
            and isinstance(event, QKeyEvent)
            and event.key() == Qt.Key.Key_Escape
            and self._boundary_drag is not None
        ):
            event.accept()
            return True
        return super().event(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Escape and self._boundary_drag is not None:
            self._cancel_boundary_drag()
            event.accept()
            return
        super().keyPressEvent(event)

    def viewportEvent(self, event: QEvent) -> bool:
        if event.type() == QEvent.Type.UngrabMouse:
            self._cancel_boundary_drag()
        elif event.type() == QEvent.Type.Leave and self._boundary_drag is None:
            self.viewport().unsetCursor()
        return super().viewportEvent(event)

    def contextMenuEvent(self, event: QContextMenuEvent) -> None:
        item_id = self._hit(QPointF(event.pos()))
        if not self.isEnabled() or item_id is None:
            return
        event.accept()
        menu = QMenu()
        export = menu.addAction("Export")
        stem = menu.addAction("Send to stem separator")
        action = menu.exec(event.globalPos())
        if action == export:
            self.sample_export_requested.emit(item_id)
        elif action == stem:
            self.sample_stem_requested.emit(item_id)

    def mousePressEvent(self, event) -> None:
        if self._boundary_drag is not None:
            event.accept()
            return
        if (
            event.button() in (Qt.MouseButton.LeftButton, Qt.MouseButton.MiddleButton)
            and self._waveform is not None
        ):
            self._pressed = (
                event.position(),
                self._hit(event.position()),
                event.modifiers(),
                self._waveform.viewRange()[0][:],
                event.button(),
            )
            if event.button() == Qt.MouseButton.LeftButton and (edge := self._edge_at(event.position())):
                item_id, boundary = edge
                item = next(item for item in self.state.items if item.id == item_id)
                offset = item.start_offset_ms if boundary == "start" else item.end_offset_ms
                press_x = event.position().x()
                fine_drag = bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier)
                # Zooming during a drag must not move the edge by itself.
                ms_per_pixel = None if fine_drag else 1000 / (self._time_x(1) - self._time_x(0))
                self._boundary_drag = _BoundaryDrag(item_id, boundary, offset, press_x, ms_per_pixel)
                self.setFocus(Qt.FocusReason.MouseFocusReason)
                self.viewport().setCursor(Qt.CursorShape.SizeHorCursor)
            event.accept()

    def mouseMoveEvent(self, event) -> None:
        if self._boundary_drag is not None:
            if event.buttons() & Qt.MouseButton.LeftButton:
                self._move_boundary(event.position())
            else:
                self._cancel_boundary_drag()
            event.accept()
        elif self._pressed is not None and self._waveform is not None:
            position, _item_id, _modifiers, x_range, button = self._pressed
            dx = event.position().x() - position.x()
            if button == Qt.MouseButton.MiddleButton and abs(dx) >= QApplication.startDragDistance():
                width = self._waveform.getViewBox().width()
                shift = -dx * (x_range[1] - x_range[0]) / max(width, 1)
                self._waveform.setXRange(x_range[0] + shift, x_range[1] + shift, padding=0)
        else:
            item_id = self._hit(event.position())
            self.viewport().setToolTip(self.sample_tooltip(item_id) if item_id is not None else "")
            self._update_edge_cursor(event.position())

    def mouseReleaseEvent(self, event) -> None:
        drag = self._boundary_drag
        if drag is not None:
            event.accept()
            if event.button() != Qt.MouseButton.LeftButton:
                return
            self._move_boundary(event.position())
            if self._boundary_drag is None:
                return
            if drag.moved:
                self._clear_boundary_drag()
                item = next(item for item in self.state.items if item.id == drag.item_id)
                offset = item.start_offset_ms if drag.boundary == "start" else item.end_offset_ms
                if offset != drag.initial_offset:
                    self.state.click(drag.item_id)
                self._update_edge_cursor(event.position())
                return
            self._boundary_drag = None
        if self._pressed is not None:
            position, item_id, modifiers, _x_range, button = self._pressed
            self._pressed = None
            if (
                button == event.button() == Qt.MouseButton.LeftButton
                and (event.position() - position).manhattanLength() < QApplication.startDragDistance()
                and item_id is not None
            ):
                self.state.click(item_id, bool(modifiers & Qt.KeyboardModifier.ControlModifier))
            event.accept()

    def wheelEvent(self, event) -> None:
        if self._waveform is not None:
            self._waveform.navigate_wheel(
                float(event.angleDelta().y()),
                shift=bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier),
            )
            event.accept()
