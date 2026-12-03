from dataclasses import replace

import numpy as np
import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QMouseEvent, QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QVBoxLayout, QWidget

from chopper.gui.sample_state import SampleState
from chopper.gui.waveform_view import WaveformView


@pytest.fixture
def lane_ui(qapp, loaded_track):
    from chopper.gui.sample_lanes import SampleLanesView

    window = QWidget()
    layout = QVBoxLayout(window)
    waveform = WaveformView()
    state = SampleState(auto_play=False)
    state.load_track(loaded_track)
    lanes = SampleLanesView(state)
    layout.addWidget(waveform)
    layout.addWidget(lanes)
    waveform.set_waveform(loaded_track.samples, 1000)
    lanes.link_time_axis(waveform)
    window.resize(800, 600)
    window.show()
    qapp.processEvents()
    yield window, waveform, state, lanes
    window.close()


def test_rectangles_click_ctrl_tooltip_and_nonediting(lane_ui, qapp):
    _, _waveform, state, lanes = lane_ui
    item_id = state.items[1].id
    rect = lanes.sample_rect(item_id)
    assert rect.height() >= 22
    QTest.mouseClick(lanes.viewport(), Qt.MouseButton.LeftButton, pos=rect.center().toPoint())
    assert state.active_id == item_id
    QTest.mouseClick(
        lanes.viewport(),
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.ControlModifier,
        rect.center().toPoint(),
    )
    assert state.marked_ids == {item_id}
    assert lanes.sample_rect(item_id) == rect
    tip = lanes.sample_tooltip(item_id)
    assert "One-shot" in tip and "00:00.200" in tip and "00:01.000" in tip
    before = state.items
    QTest.mousePress(lanes.viewport(), Qt.MouseButton.LeftButton, pos=rect.center().toPoint())
    QTest.mouseMove(lanes.viewport(), rect.center().toPoint() + QPoint(40, 0))
    QTest.mouseRelease(
        lanes.viewport(), Qt.MouseButton.LeftButton, pos=rect.center().toPoint() + QPoint(40, 0)
    )
    assert state.items == before


def test_shared_time_axis_alignment_resize_pan_zoom_and_scroll(lane_ui, qapp, loaded_track):
    window, waveform, state, lanes = lane_ui
    duplicates = tuple(loaded_track.candidates[0] for _ in range(30))
    state.load_track(replace(loaded_track, candidates=duplicates))
    for width in (800, 1100, 700):
        window.resize(width, 600)
        qapp.processEvents()
        for x_range in ((0, 3), (0.4, 1.6), (0.0, 2.5)):
            waveform.setXRange(*x_range, padding=0)
            qapp.processEvents()
            rect = lanes.sample_rect(state.items[0].id)
            from PySide6.QtCore import QPointF

            point = waveform.mapFromScene(waveform.getViewBox().mapViewToScene(QPointF(0, 0)))
            expected = lanes.viewport().mapFromGlobal(waveform.viewport().mapToGlobal(point)).x()
            assert abs(rect.left() - expected) <= 1
    assert lanes.verticalScrollBar().maximum() > 0
    before = waveform.viewRange()[0][:]
    lanes.reveal(state.items[-1].id)
    assert lanes.sample_rect(state.items[-1].id).bottom() <= lanes.viewport().height()
    assert waveform.viewRange()[0] == before


def test_all_overlapping_samples_remain_clickable(lane_ui, loaded_track):
    _, _, state, lanes = lane_ui
    state.load_track(replace(loaded_track, candidates=(loaded_track.candidates[0],) * 5))
    for item in state.items:
        lanes.reveal(item.id)
        QTest.mouseClick(
            lanes.viewport(), Qt.MouseButton.LeftButton, pos=lanes.sample_rect(item.id).center().toPoint()
        )
        assert state.active_id == item.id


def test_lane_gestures_change_time_only_and_empty_state_hides_lanes(lane_ui, qapp):
    _, waveform, state, lanes = lane_ui
    before_x, before_y = waveform.viewRange()
    center = lanes.viewport().rect().center()
    wheel = QWheelEvent(
        QPointF(center),
        QPointF(lanes.viewport().mapToGlobal(center)),
        QPoint(),
        QPoint(0, 120),
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
        Qt.ScrollPhase.NoScrollPhase,
        False,
    )
    QApplication.sendEvent(lanes.viewport(), wheel)
    qapp.processEvents()
    after_x, after_y = waveform.viewRange()
    assert after_x[1] - after_x[0] < before_x[1] - before_x[0]
    assert after_y == pytest.approx(before_y)
    assert lanes.verticalScrollBar().value() == 0
    state.clear()
    assert lanes.isHidden()


def test_lane_auto_second_click_stops_without_losing_mark(lane_ui):
    _, _, state, lanes = lane_ui
    state.set_auto_play(True)
    requests = []
    stops = []
    state.play_requested.connect(lambda item_id, token: requests.append((item_id, token)))
    state.stop_requested.connect(lambda: stops.append(True))
    item_id = state.items[0].id
    point = lanes.sample_rect(item_id).center().toPoint()
    QTest.mouseClick(lanes.viewport(), Qt.MouseButton.LeftButton, pos=point)
    assert requests[0][0] == item_id
    state.playback_started(requests[0][1])
    QTest.mouseClick(lanes.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.ControlModifier, point)
    assert state.playing_id == item_id
    QTest.mouseClick(lanes.viewport(), Qt.MouseButton.LeftButton, pos=point)
    assert state.playing_id is None
    assert stops == [True]
    assert state.marked_ids == {item_id}


def test_quarter_bar_rectangle_is_clickable_and_labeled(lane_ui, loaded_track):
    _, _, state, lanes = lane_ui
    quarter = replace(loaded_track.candidates[0], bars=0.25, end_seconds=0.25)
    state.load_track(replace(loaded_track, candidates=(quarter,)))
    item_id = state.items[0].id
    QTest.mouseClick(
        lanes.viewport(), Qt.MouseButton.LeftButton, pos=lanes.sample_rect(item_id).center().toPoint()
    )
    assert state.active_id == item_id
    assert "¼-bar loop" in lanes.sample_tooltip(item_id)
    assert "Length:" in lanes.sample_tooltip(item_id)


def test_manual_long_loop_rectangles_headers_and_clicks(lane_ui, qapp, loaded_track):
    _, waveform, state, lanes = lane_ui
    audio = np.ones((12000, 2), dtype=np.float32)
    candidates = (
        replace(loaded_track.candidates[0], bars=4.0, start_seconds=0.0, end_seconds=8.0),
        replace(loaded_track.candidates[0], bars=2.0, start_seconds=2.0, end_seconds=6.0),
    )
    waveform.set_waveform(audio, 1000)
    state.load_track(replace(loaded_track, samples=audio, candidates=candidates))
    qapp.processEvents()
    assert [text for text, _ in lanes._headers] == ["4-bar loops", "2-bar loops"]
    for item, label in zip(state.items, ["4-bar loop", "2-bar loop"], strict=True):
        rect = lanes.sample_rect(item.id)
        assert rect.width() > 0
        QTest.mouseClick(lanes.viewport(), Qt.MouseButton.LeftButton, pos=rect.center().toPoint())
        assert state.active_id == item.id
        assert label in lanes.sample_tooltip(item.id)


def test_lane_zoom_out_and_drag_share_track_bounds(lane_ui, qapp):
    _, waveform, _, lanes = lane_ui
    center = lanes.viewport().rect().center()
    before_y = waveform.viewRange()[1][:]
    for _ in range(3):
        event = QWheelEvent(
            QPointF(center),
            QPointF(lanes.viewport().mapToGlobal(center)),
            QPoint(),
            QPoint(0, -1200),
            Qt.MouseButton.NoButton,
            Qt.KeyboardModifier.NoModifier,
            Qt.ScrollPhase.NoScrollPhase,
            False,
        )
        QApplication.sendEvent(lanes.viewport(), event)
        qapp.processEvents()
        assert waveform.viewRange()[0] == pytest.approx([0, 3])
    for distance, expected in [(1000, (0, 1)), (-1000, (2, 3))]:
        waveform.setXRange(1, 2, padding=0)
        QTest.mousePress(lanes.viewport(), Qt.MouseButton.MiddleButton, pos=center)
        QTest.mouseMove(lanes.viewport(), center + QPoint(distance, 0))
        QTest.mouseRelease(lanes.viewport(), Qt.MouseButton.MiddleButton, pos=center + QPoint(distance, 0))
        qapp.processEvents()
        assert waveform.viewRange()[0] == pytest.approx(expected)
    assert waveform.viewRange()[1] == pytest.approx(before_y)


def test_left_lane_drag_does_not_pan_or_edit_samples(lane_ui, qapp):
    _, waveform, state, lanes = lane_ui
    waveform.setXRange(1.0, 2.0, padding=0)
    before = waveform.viewRange()
    items = state.items
    center = lanes.viewport().rect().center()
    QTest.mousePress(lanes.viewport(), Qt.MouseButton.LeftButton, pos=center)
    QTest.mouseMove(lanes.viewport(), center + QPoint(40, 0))
    QTest.mouseRelease(lanes.viewport(), Qt.MouseButton.LeftButton, pos=center + QPoint(40, 0))
    qapp.processEvents()
    assert waveform.viewRange() == before and state.items == items


def test_shift_wheel_on_lanes_pans_without_zooming(lane_ui, qapp):
    _, waveform, _, lanes = lane_ui
    waveform.setXRange(1.0, 2.0, padding=0)
    before_y = waveform.viewRange()[1][:]
    center = lanes.viewport().rect().center()
    event = QWheelEvent(
        QPointF(center),
        QPointF(lanes.viewport().mapToGlobal(center)),
        QPoint(),
        QPoint(0, -120),
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.ShiftModifier,
        Qt.ScrollPhase.NoScrollPhase,
        False,
    )
    QApplication.sendEvent(lanes.viewport(), event)
    qapp.processEvents()
    low, high = waveform.viewRange()[0]
    assert low > 1.0 and high - low == pytest.approx(1.0)
    assert waveform.viewRange()[1] == before_y


def test_edge_drag_escape_and_stale_target(lane_ui, loaded_track):
    _, _, state, lanes = lane_ui
    original = loaded_track.candidates[0]
    following = replace(original, start_seconds=1.04, end_seconds=1.4)
    candidates = (original, following)
    state.replace_candidates(candidates)
    item, neighbour = state.items
    state.set_boundary_offset(item.id, "end", 10)
    state.set_auto_play(True)
    requests = []
    state.play_requested.connect(lambda *args: requests.append(args))
    viewport = lanes.viewport()
    rect = lanes.sample_rect(item.id)
    press = QPoint(round(rect.right() - 1), round(rect.center().y()))
    before_row = lanes.sample_rect(neighbour.id).top()
    move = press + QPoint(45, 0)
    QTest.mousePress(viewport, Qt.MouseButton.LeftButton, pos=press)
    QTest.mouseMove(viewport, move)
    moved_row = lanes.sample_rect(neighbour.id)
    assert moved_row.top() > before_row
    QTest.mouseMove(viewport, QPoint(move.x() + 15, round(moved_row.center().y())))
    assert state.items[0].end_offset_ms > 10 and state.items[1] == neighbour
    QTest.keyClick(lanes, Qt.Key.Key_Escape)
    QTest.mouseRelease(viewport, Qt.MouseButton.LeftButton, pos=move)
    assert state.items[0].end_offset_ms == 10
    assert state.active_id is None and not requests

    QTest.mousePress(viewport, Qt.MouseButton.LeftButton, pos=press)
    QTest.mouseMove(viewport, move)
    state.replace_candidates(candidates)
    QTest.mouseRelease(viewport, Qt.MouseButton.LeftButton, pos=move)
    assert all(sample.end_offset_ms == 0 for sample in state.items)
    assert state.active_id is None and not requests


@pytest.mark.parametrize("zoom", [(0, 3), (0.25, 1.65)])
@pytest.mark.parametrize("boundary", ["start", "end"])
@pytest.mark.parametrize("direction", [-1, 1])
def test_shift_edge_drag_uses_fixed_steps_at_any_zoom(lane_ui, loaded_track, zoom, boundary, direction):
    _, waveform, state, lanes = lane_ui
    loop = replace(loaded_track.candidates[0], start_seconds=0.5, end_seconds=1.3)
    state.replace_candidates((loop,))
    waveform.setXRange(*zoom, padding=0)
    item_id = state.items[0].id
    state.set_boundary_offset(item_id, boundary, 17)
    state.set_auto_play(True)
    requests = []
    state.play_requested.connect(lambda sample_id, token: requests.append(sample_id))

    viewport = lanes.viewport()
    rect = lanes.sample_rect(item_id)
    x = rect.left() + 1 if boundary == "start" else rect.right() - 1
    origin = QPoint(round(x), round(rect.center().y()))
    QTest.mousePress(viewport, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.ShiftModifier, origin)
    for pixels, milliseconds in ((3, 0), (4, 5), (8, 10)):
        # Mouse moves and release have no Shift modifier after the initial press.
        QTest.mouseMove(viewport, origin + QPoint(direction * pixels, 0))
        item = state.items[0]
        expected = 17 + direction * milliseconds
        expected_offsets = (expected, 0) if boundary == "start" else (0, expected)
        assert (item.start_offset_ms, item.end_offset_ms) == expected_offsets
        assert not requests

    QTest.mouseRelease(viewport, Qt.MouseButton.LeftButton, pos=origin + QPoint(direction * 8, 0))
    assert state.active_id == item_id
    assert requests == [item_id]
    assert (state.items[0].start_offset_ms, state.items[0].end_offset_ms) == expected_offsets


def test_shift_edge_drag_can_reach_track_boundary_and_cancel(lane_ui):
    _, _, state, lanes = lane_ui
    viewport = lanes.viewport()
    item_id = state.items[0].id
    state.set_boundary_offset(item_id, "start", 2)
    state.set_auto_play(True)
    requests = []
    state.play_requested.connect(lambda *args: requests.append(args))
    rect = lanes.sample_rect(item_id)
    origin = QPoint(round(rect.left() + 1), round(rect.center().y()))
    QTest.mousePress(viewport, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.ShiftModifier, origin)
    QTest.mouseMove(viewport, origin - QPoint(3, 0))
    assert state.items[0].start_offset_ms == 2
    QTest.mouseMove(viewport, origin - QPoint(4, 0))
    assert state.items[0].start_offset_ms == 0
    QTest.keyClick(lanes, Qt.Key.Key_Escape)
    QTest.mouseRelease(viewport, Qt.MouseButton.LeftButton, pos=origin - QPoint(4, 0))
    assert state.items[0].start_offset_ms == 2
    assert not requests


def test_edge_hover_narrow_rectangles_and_navigation(lane_ui, loaded_track, qapp):
    _, waveform, state, lanes = lane_ui
    viewport = lanes.viewport()

    def hover(point: QPoint) -> None:
        # QTest does not deliver no-button mouse moves under Wayland.
        position = QPointF(point)
        QApplication.sendEvent(
            viewport,
            QMouseEvent(
                QEvent.Type.MouseMove,
                position,
                viewport.mapToGlobal(position),
                Qt.MouseButton.NoButton,
                Qt.MouseButton.NoButton,
                Qt.KeyboardModifier.NoModifier,
            ),
        )

    item_id = state.items[0].id
    rect = lanes.sample_rect(item_id)
    for x in (rect.left() + 1, rect.right() - 1):
        edge = QPoint(round(x), round(rect.center().y()))
        hover(edge)
        assert viewport.cursor().shape() == Qt.CursorShape.SizeHorCursor
        QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, pos=edge)
        assert state.active_id == item_id

    QApplication.sendEvent(viewport, QEvent(QEvent.Type.Leave))
    assert viewport.cursor().shape() == Qt.CursorShape.ArrowCursor
    hover(rect.center().toPoint())
    assert viewport.cursor().shape() == Qt.CursorShape.ArrowCursor
    waveform.setXRange(0.5, 1.5, padding=0)
    qapp.processEvents()
    clipped = lanes.sample_rect(item_id)
    hover(QPoint(1, round(clipped.center().y())))
    assert viewport.cursor().shape() == Qt.CursorShape.ArrowCursor

    narrow = replace(loaded_track.candidates[0], start_seconds=0.8, end_seconds=0.813)
    state.replace_candidates((narrow,))
    item_id = state.items[0].id
    rect = lanes.sample_rect(item_id)
    press = QPoint(round(rect.right() - 1), round(rect.center().y()))
    move = press + QPoint(25, 0)
    hover(press)
    assert viewport.cursor().shape() == Qt.CursorShape.SizeHorCursor
    QTest.mousePress(viewport, Qt.MouseButton.LeftButton, pos=press)
    QTest.mouseMove(viewport, move)
    QTest.mouseRelease(viewport, Qt.MouseButton.LeftButton, pos=move)
    assert state.items[0].start_offset_ms == 0 < state.items[0].end_offset_ms


def test_contiguous_rectangles_use_edge_on_pressed_side(lane_ui, loaded_track):
    _, _, state, lanes = lane_ui
    loop = loaded_track.candidates[0]
    state.replace_candidates((loop, replace(loop, start_seconds=1.0, end_seconds=2.0)))
    first, second = state.items
    rect = lanes.sample_rect(second.id)
    assert lanes.sample_rect(first.id).right() == rect.left()
    press = QPoint(round(rect.left() + 2), round(rect.center().y()))
    move = press + QPoint(24, 0)
    QTest.mousePress(lanes.viewport(), Qt.MouseButton.LeftButton, pos=press)
    QTest.mouseMove(lanes.viewport(), move)
    QTest.mouseRelease(lanes.viewport(), Qt.MouseButton.LeftButton, pos=move)
    assert state.items[0] == first
    assert state.items[1].start_offset_ms > 0


def test_zoom_during_edge_press_does_not_change_boundaries(lane_ui):
    _, waveform, state, lanes = lane_ui
    item = state.items[0]
    viewport = lanes.viewport()
    rect = lanes.sample_rect(item.id)
    press = QPoint(round(rect.right() - 1), round(rect.center().y()))
    before = waveform.viewRange()[0]
    QTest.mousePress(viewport, Qt.MouseButton.LeftButton, pos=press)
    QApplication.sendEvent(
        viewport,
        QWheelEvent(
            QPointF(press),
            QPointF(viewport.mapToGlobal(press)),
            QPoint(),
            QPoint(0, 120),
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
            Qt.ScrollPhase.NoScrollPhase,
            False,
        ),
    )
    QTest.mouseRelease(viewport, Qt.MouseButton.LeftButton, pos=press)
    assert waveform.viewRange()[0] != before
    assert state.items[0] == item


def test_lost_mouse_capture_cancels_edge_drag(lane_ui):
    _, _, state, lanes = lane_ui
    item = state.items[0]
    viewport = lanes.viewport()
    rect = lanes.sample_rect(item.id)
    press = QPoint(round(rect.right() - 1), round(rect.center().y()))
    QTest.mousePress(viewport, Qt.MouseButton.LeftButton, pos=press)
    QTest.mouseMove(viewport, press + QPoint(40, 0))
    assert state.items[0].end_offset_ms > 0
    QApplication.sendEvent(viewport, QEvent(QEvent.Type.UngrabMouse))
    assert state.items[0] == item
    point = QPointF(press + QPoint(90, 0))
    QApplication.sendEvent(
        viewport,
        QMouseEvent(
            QEvent.Type.MouseMove,
            point,
            viewport.mapToGlobal(point),
            Qt.MouseButton.NoButton,
            Qt.MouseButton.NoButton,
            Qt.KeyboardModifier.NoModifier,
        ),
    )
    QTest.mouseRelease(viewport, Qt.MouseButton.LeftButton, pos=point.toPoint())
    assert state.items[0] == item and state.active_id is None
