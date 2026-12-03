"""Compact sample table, projecting the shared state without owning audio."""

from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtGui import QContextMenuEvent, QIcon, QMouseEvent, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QHBoxLayout,
    QHeaderView,
    QMenu,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from chopper.core.sample_render import rendered_frame_count
from chopper.gui.presentation import format_time, sample_type_label
from chopper.gui.sample_state import SampleState
from chopper.gui.theme import LIGHT, ThemePalette

_BOUNDARY_COLUMNS = {4: "start", 5: "end"}
_DRAG_COLUMN = 6
_BPM_COLUMN = 1


class _SampleHeader(QHeaderView):
    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        super().mouseMoveEvent(event)
        # Let Qt determine which boundaries are actually draggable.
        if self.cursor().shape() == Qt.CursorShape.SplitHCursor:
            self.setCursor(Qt.CursorShape.SizeHorCursor)

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        # Qt checks its own cursor to reset it after auto-sizing a section.
        if self.cursor().shape() == Qt.CursorShape.SizeHorCursor:
            self.setCursor(Qt.CursorShape.SplitHCursor)
        super().mouseDoubleClickEvent(event)
        if self.cursor().shape() == Qt.CursorShape.SplitHCursor:
            self.setCursor(Qt.CursorShape.SizeHorCursor)


class SampleTable(QTableWidget):
    sample_clicked = Signal(int, bool)
    handle_drag_requested = Signal(int)
    sample_export_requested = Signal(int)
    sample_stem_requested = Signal(int)
    boundary_edit_requested = Signal(int, str)
    bpm_edit_requested = Signal(int)

    def _request_edit(self, row: int, column: int) -> bool:
        boundary = _BOUNDARY_COLUMNS.get(column)
        cell = self.item(row, column)
        if cell is None or not self.isEnabled():
            return False
        item_id = cell.data(Qt.ItemDataRole.UserRole)
        if column == _BPM_COLUMN:
            self.bpm_edit_requested.emit(item_id)
            return True
        if boundary is not None:
            self.boundary_edit_requested.emit(item_id, boundary)
            return True
        return False

    def __init__(self, rows: int = 0, columns: int = 0, parent: QWidget | None = None) -> None:
        super().__init__(rows, columns, parent)
        self.drag_enabled = True
        self._handle_press: tuple[QPoint, int] | None = None

    def mousePressEvent(self, event) -> None:
        self._handle_press = None
        index = self.indexAt(event.position().toPoint())
        if event.button() == Qt.MouseButton.RightButton or (
            index.isValid() and index.column() == _DRAG_COLUMN and event.button() != Qt.MouseButton.LeftButton
        ):
            # Never let a context click select or preview a different sample.
            event.accept()
            return
        if event.button() == Qt.MouseButton.LeftButton and index.isValid():
            event.accept()
            if index.column() in _BOUNDARY_COLUMNS or index.column() == _BPM_COLUMN:
                return
            if index.column() != _DRAG_COLUMN:
                self.setFocus()
                cell = self.item(index.row(), 0)
                if cell is not None:
                    self.sample_clicked.emit(
                        cell.data(Qt.ItemDataRole.UserRole),
                        bool(event.modifiers() & Qt.KeyboardModifier.ControlModifier),
                    )
            elif self.drag_enabled:
                cell = self.item(index.row(), _DRAG_COLUMN)
                if cell is not None:
                    self._handle_press = (event.position().toPoint(), cell.data(Qt.ItemDataRole.UserRole))
            return
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:
        index = self.indexAt(event.position().toPoint())
        if event.button() == Qt.MouseButton.LeftButton and self._request_edit(index.row(), index.column()):
            event.accept()
            return
        self.mousePressEvent(event)

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_F2 and self._request_edit(self.currentRow(), self.currentColumn()):
            event.accept()
            return
        super().keyPressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if self._handle_press is None or not self.drag_enabled:
            super().mouseMoveEvent(event)
            return
        if not event.buttons() & Qt.MouseButton.LeftButton:
            return
        position, item_id = self._handle_press
        if (event.position().toPoint() - position).manhattanLength() < QApplication.startDragDistance():
            return
        # Reset before emitting: QDrag.exec starts a nested event loop.
        self._handle_press = None
        self.handle_drag_requested.emit(item_id)
        event.accept()

    def mouseReleaseEvent(self, event) -> None:
        self._handle_press = None
        if event.button() == Qt.MouseButton.RightButton:
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def contextMenuEvent(self, event: QContextMenuEvent) -> None:
        index = self.indexAt(event.pos())
        cell = self.item(index.row(), 0) if index.isValid() else None
        if not self.isEnabled() or cell is None:
            return
        item_id = cell.data(Qt.ItemDataRole.UserRole)
        event.accept()
        menu = QMenu()
        export = menu.addAction("Export")
        stem = menu.addAction("Send to stem separator")
        action = menu.exec(event.globalPos())
        if action == export:
            self.sample_export_requested.emit(item_id)
        elif action == stem:
            self.sample_stem_requested.emit(item_id)


class CandidatesPanel(QWidget):
    export_requested = Signal(str)
    sample_export_requested = Signal(int)
    sample_stem_requested = Signal(int)
    drag_requested = Signal(int)
    boundary_edit_requested = Signal(int, str)
    bpm_edit_requested = Signal(int)

    def __init__(self, state: SampleState, parent: QWidget | None = None):
        super().__init__(parent)
        self.state = state
        self._theme = LIGHT
        self._item_ids: tuple[int, ...] = ()
        self._syncing = False
        self.table = SampleTable(0, 7)
        self.table.setHorizontalHeader(_SampleHeader(Qt.Orientation.Horizontal, self.table))
        self.table.setHorizontalHeaderLabels(
            ["Type", "BPM", "Length", "Position", "Start offset (ms)", "End offset (ms)", "⠿"]
        )
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(26)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        self.table.horizontalHeader().setHighlightSections(True)
        self.table.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.table.horizontalHeader().setSectionsClickable(True)
        self.table.horizontalHeader().setSortIndicator(-1, Qt.SortOrder.AscendingOrder)
        self.table.horizontalHeader().setSortIndicatorShown(True)
        self.table.horizontalHeader().sortIndicatorChanged.connect(self._sort)
        for column, width in enumerate((240, 90, 90, 100, 122, 122, 36)):
            self.table.setColumnWidth(column, width)
        self.table.sample_clicked.connect(state.click)
        self.table.handle_drag_requested.connect(self.drag_requested.emit)
        self.table.sample_export_requested.connect(self.sample_export_requested.emit)
        self.table.sample_stem_requested.connect(self.sample_stem_requested.emit)
        self.table.boundary_edit_requested.connect(self.boundary_edit_requested.emit)
        self.table.bpm_edit_requested.connect(self.bpm_edit_requested.emit)
        self.table.currentCellChanged.connect(self._navigate)
        self.export_marked_button = QPushButton()
        self.export_marked_button.setProperty("materialPrimary", True)
        self.export_all_button = QPushButton()
        self.export_marked_button.clicked.connect(lambda: self.export_requested.emit("marked"))
        self.export_all_button.clicked.connect(lambda: self.export_requested.emit("all"))
        buttons = QHBoxLayout()
        buttons.addWidget(self.export_marked_button)
        buttons.addWidget(self.export_all_button)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.table)
        layout.addLayout(buttons)
        state.changed.connect(self._sync)
        self._sync()

    def apply_theme(self, palette: ThemePalette) -> None:
        self._theme = palette
        self.setPalette(palette.to_qpalette())
        self._sync()

    def set_drag_enabled(self, enabled: bool) -> None:
        self.table.drag_enabled = enabled
        self.table._handle_press = None
        self._sync()

    def _sort(self, column: int, order: Qt.SortOrder) -> None:
        if column < 0:
            return
        # Qt has already toggled the indicator; apply its order without reversing it again.
        self._syncing = True
        try:
            self.table.sortItems(column, order)
        finally:
            self._syncing = False
        self._sync()

    def _navigate(self, row: int, column: int, old_row: int, old_column: int) -> None:
        if not self._syncing and row >= 0:
            cell = self.table.item(row, 0)
            if cell is not None:
                self.state.navigate(cell.data(Qt.ItemDataRole.UserRole))

    def _sync(self) -> None:
        self._syncing = True
        try:
            ids = tuple(item.id for item in self.state.items)
            if ids != self._item_ids:
                self.table.setRowCount(0)
                self.table.setRowCount(len(ids))
                for row, item in enumerate(self.state.items):
                    for column in range(self.table.columnCount()):
                        new_cell = QTableWidgetItem("⠿" if column == _DRAG_COLUMN else "")
                        new_cell.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
                        new_cell.setData(Qt.ItemDataRole.UserRole, item.id)
                        if 0 < column < _DRAG_COLUMN:
                            new_cell.setTextAlignment(
                                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
                            )
                        self.table.setItem(row, column, new_cell)
                self._item_ids = ids
            by_id = {item.id: item for item in self.state.items}
            for row in range(self.table.rowCount()):
                cell = self.table.item(row, 0)
                if cell is None:
                    continue
                item_id = cell.data(Qt.ItemDataRole.UserRole)
                item = by_id[item_id]
                candidate = item.candidate
                duration = candidate.duration_seconds
                loaded = self.state.loaded_track
                if loaded is not None and candidate.playback_rate != 1:
                    channels = loaded.samples.shape[1] if loaded.samples.ndim == 2 else 1
                    duration = (
                        rendered_frame_count(
                            len(loaded.samples), loaded.sample_rate, candidate, channels=channels
                        )
                        / loaded.sample_rate
                    )
                for column, value in enumerate(
                    (
                        f"{candidate.bpm:.1f}" if candidate.bpm else "—",
                        format_time(duration),
                        format_time(candidate.start_seconds),
                        item.start_offset_ms,
                        item.end_offset_ms,
                    ),
                    start=1,
                ):
                    if (value_cell := self.table.item(row, column)) is not None:
                        value_cell.setData(Qt.ItemDataRole.DisplayRole, value)
                label = sample_type_label(candidate)
                marks = "✓ " if item_id in self.state.marked_ids else ""
                playing = "▶ " if item_id == self.state.playing_id else ""
                cell.setText(playing + marks + label)
                swatch = QPixmap(10, 10)
                swatch.fill(
                    self._theme.sample_color(candidate.type.value, marked=item_id in self.state.marked_ids)
                )
                cell.setIcon(QIcon(swatch))
                handle = self.table.item(row, _DRAG_COLUMN)
                if handle is not None:
                    handle.setToolTip(
                        "Drag a permanent WAV copy. On first use, choose your sample folder, then drag again."
                        if self.table.drag_enabled
                        else "Dragging is unavailable."
                    )
                    handle.setFlags(
                        Qt.ItemFlag.ItemIsEnabled if self.table.drag_enabled else Qt.ItemFlag.NoItemFlags
                    )
            header = self.table.horizontalHeader()
            if header.sortIndicatorSection() >= 0:
                self.table.sortItems(header.sortIndicatorSection(), header.sortIndicatorOrder())
            for row in range(self.table.rowCount()):
                cell = self.table.item(row, 0)
                if cell is not None and cell.data(Qt.ItemDataRole.UserRole) == self.state.active_id:
                    if self.table.currentRow() != row:
                        self.table.setCurrentCell(row, 0)
                    break
            if self.state.active_id is None:
                self.table.setCurrentCell(-1, -1)
                self.table.clearSelection()
            marked = len(self.state.marked_ids)
            self.export_marked_button.setText(f"Export marked ({marked})")
            self.export_all_button.setText(f"Export all ({len(ids)})")
            self.export_marked_button.setEnabled(marked > 0)
            self.export_all_button.setEnabled(bool(ids))
        finally:
            self._syncing = False
