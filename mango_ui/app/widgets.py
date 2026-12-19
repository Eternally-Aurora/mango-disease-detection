# -*- coding: utf-8 -*-
"""界面上那几个自定义的小控件。

都是照着现有布局的需要随手封的，没往通用化上做，够当前用就行。
"""

import numpy as np
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView, QCheckBox, QFrame, QHBoxLayout, QHeaderView, QLabel,
    QPushButton, QSizePolicy, QSlider, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget,
)

from .theme import CLASSES, CLASS_COLOR


def bgr_to_qimage(bgr: np.ndarray) -> QImage:
    """BGR ndarray 转 QImage。这里必须 copy 一份，不然 QImage 指着 numpy 的缓冲，回头就被回收。"""
    if bgr is None:
        return QImage()
    if bgr.ndim == 2:
        bgr = np.stack([bgr] * 3, axis=-1)
    h, w = bgr.shape[:2]
    buf = np.ascontiguousarray(bgr)
    img = QImage(buf.data, w, h, 3 * w, QImage.Format_BGR888)
    return img.copy()


class Card(QFrame):
    """带小标题的卡片框，左右两个面板都在用它。"""

    def __init__(self, title: str = "", parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("Card")
        self._lay = QVBoxLayout(self)
        self._lay.setContentsMargins(12, 10, 12, 12)
        self._lay.setSpacing(8)
        if title:
            lb = QLabel(title.upper())
            lb.setObjectName("SectionTitle")
            self._lay.addWidget(lb)
        self.body = QWidget()
        self.body_lay = QVBoxLayout(self.body)
        self.body_lay.setContentsMargins(0, 0, 0, 0)
        self.body_lay.setSpacing(8)
        self._lay.addWidget(self.body)

    def add(self, w: QWidget) -> None:
        self.body_lay.addWidget(w)

    def add_layout(self, lay) -> None:
        self.body_lay.addLayout(lay)


class Badge(QLabel):
    def __init__(self, text: str, kind: str = "Badge", parent=None) -> None:
        super().__init__(text, parent)
        self.setObjectName(kind)
        self.setAlignment(Qt.AlignCenter)
        self.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)


class ImageCanvas(QLabel):
    """中间显示图的那块，按比例缩放，可以把文件直接拖进来。"""

    filesDropped = Signal(list)

    def __init__(self, placeholder: str = "暂无图像", parent=None) -> None:
        super().__init__(parent)
        self.setAlignment(Qt.AlignCenter)
        self.setMinimumSize(360, 280)
        self.setAcceptDrops(True)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self._pix: QPixmap | None = None
        self._placeholder = placeholder
        self._hint = ""
        self._drag = False
        self.setObjectName("Canvas")
        self.setStyleSheet("background: transparent;")
        self._apply_placeholder()

    # ---- 内容 ----
    def set_image(self, bgr: np.ndarray | None) -> None:
        if bgr is None:
            self._pix = None
            self._apply_placeholder()
            return
        self._pix = QPixmap.fromImage(bgr_to_qimage(bgr))
        self._hint = ""
        self._refresh()

    def set_hint(self, text: str) -> None:
        self._hint = text
        if self._pix is None:
            self._apply_placeholder()

    def clear(self) -> None:
        self._pix = None
        self._hint = ""
        self._apply_placeholder()

    def _apply_placeholder(self) -> None:
        text = self._hint or self._placeholder
        super().setText(text)
        self.setPixmap(QPixmap())

    # ---- 绘制 ----
    def _refresh(self) -> None:
        if self._pix is None:
            self._apply_placeholder()
            return
        scaled = self._pix.scaled(
            self.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation
        )
        super().setPixmap(scaled)

    def resizeEvent(self, ev) -> None:  # noqa: N802
        super().resizeEvent(ev)
        if self._pix is not None:
            self._refresh()

    # ---- 拖放 ----
    def dragEnterEvent(self, ev) -> None:  # noqa: N802
        if ev.mimeData().hasUrls():
            self._drag = True
            self.update()
            ev.acceptProposedAction()

    def dragLeaveEvent(self, ev) -> None:  # noqa: N802
        self._drag = False
        self.update()

    def dropEvent(self, ev) -> None:  # noqa: N802
        self._drag = False
        self.update()
        paths = [u.toLocalFile() for u in ev.mimeData().urls() if u.isLocalFile()]
        if paths:
            self.filesDropped.emit(paths)
            ev.acceptProposedAction()

    def paintEvent(self, ev) -> None:  # noqa: N802
        if self._drag:
            p = QPainter(self)
            p.setRenderHint(QPainter.Antialiasing)
            pen = QPen(QColor("#E0A33E"), 2, Qt.DashLine)
            p.setPen(pen)
            p.drawRoundedRect(self.rect().adjusted(3, 3, -3, -3), 8, 8)
            p.end()
        super().paintEvent(ev)


class SliderRow(QWidget):
    """一行式的滑块：左边名称，右边当前值。"""

    valueChanged = Signal(float)

    def __init__(self, label: str, minimum: float, maximum: float, value: float,
                 step: float = 0.01, decimals: int = 2, parent=None) -> None:
        super().__init__(parent)
        self._min, self._max, self._dec = minimum, maximum, decimals
        self._scale = 1.0 / step

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(3)

        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        self.lab = QLabel(label)
        self.val = QLabel(f"{value:.{decimals}f}")
        self.val.setObjectName("Muted")
        top.addWidget(self.lab)
        top.addStretch(1)
        top.addWidget(self.val)

        self.slider = QSlider(Qt.Horizontal)
        self.slider.setRange(int(minimum * self._scale), int(maximum * self._scale))
        self.slider.setValue(int(value * self._scale))

        lay.addLayout(top)
        lay.addWidget(self.slider)

        self.slider.valueChanged.connect(self._on_change)

    def _on_change(self, raw: int) -> None:
        v = raw / self._scale
        self.val.setText(f"{v:.{self._dec}f}")
        self.valueChanged.emit(v)

    def value(self) -> float:
        return self.slider.value() / self._scale

    def set_value(self, v: float) -> None:
        self.slider.setValue(int(v * self._scale))


class ClassFilter(QWidget):
    """五个类别的勾选框，前面那个小色块跟画框的颜色是对上的。"""

    changed = Signal(set)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(5)
        self.boxes: dict[str, QCheckBox] = {}

        for c in CLASSES:
            row = QHBoxLayout()
            row.setContentsMargins(0, 0, 0, 0)
            row.setSpacing(7)

            chip = QLabel()
            chip.setFixedSize(11, 11)
            chip.setStyleSheet(
                f"background:{c['color']}; border-radius:3px;"
            )
            chip.setToolTip(c["tip"])

            cb = QCheckBox(c["zh"])
            cb.setChecked(True)
            cb.setToolTip(c["tip"])
            cb.toggled.connect(self._emit)
            self.boxes[c["en"]] = cb

            row.addWidget(chip)
            row.addWidget(cb)
            row.addStretch(1)
            lay.addLayout(row)

    def _emit(self) -> None:
        self.changed.emit(self.enabled())

    def enabled(self) -> set[str]:
        return {en for en, cb in self.boxes.items() if cb.isChecked()}

    def set_all(self, on: bool) -> None:
        for cb in self.boxes.values():
            cb.blockSignals(True)
            cb.setChecked(on)
            cb.blockSignals(False)
        self._emit()


class ResultTable(QTableWidget):
    """右下角的检测明细表。"""

    HEADERS = ["#", "类别", "置信度", "定位框 (x1, y1, x2, y2)"]

    def __init__(self, parent=None) -> None:
        super().__init__(0, len(self.HEADERS), parent)
        self.setHorizontalHeaderLabels(self.HEADERS)
        self.verticalHeader().setVisible(False)
        self.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.setSelectionMode(QAbstractItemView.SingleSelection)
        self.setAlternatingRowColors(True)
        self.setShowGrid(False)
        self.setWordWrap(False)
        self.verticalHeader().setDefaultSectionSize(28)

        hh = self.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.Fixed)
        hh.setSectionResizeMode(1, QHeaderView.Stretch)
        hh.setSectionResizeMode(2, QHeaderView.Fixed)
        hh.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.setColumnWidth(0, 34)
        self.setColumnWidth(2, 74)

    def load(self, dets: list[dict]) -> None:
        self.setRowCount(len(dets))
        for r, d in enumerate(dets):
            color = CLASS_COLOR.get(d["en"], "#E0A33E")

            it_no = QTableWidgetItem(str(r + 1))
            it_no.setTextAlignment(Qt.AlignCenter)
            self.setItem(r, 0, it_no)

            it_cls = QTableWidgetItem(d["zh"])
            it_cls.setForeground(QColor(color))
            f = QFont()
            f.setBold(True)
            it_cls.setFont(f)
            it_cls.setToolTip(f"{d['zh']} / {d['en']}")
            self.setItem(r, 1, it_cls)

            it_cf = QTableWidgetItem(f"{d['conf']:.3f}")
            it_cf.setTextAlignment(Qt.AlignCenter)
            self.setItem(r, 2, it_cf)

            x1, y1, x2, y2 = d["xyxy"]
            it_box = QTableWidgetItem(
                f"{x1:.0f}, {y1:.0f} → {x2:.0f}, {y2:.0f}"
            )
            it_box.setTextAlignment(Qt.AlignCenter)
            self.setItem(r, 3, it_box)


class StatRow(QWidget):
    """统计区的一行，左边名字右边数值。"""

    def __init__(self, name: str, value: str = "-", accent: bool = False, parent=None) -> None:
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.lab = QLabel(name)
        self.lab.setObjectName("Muted")
        self.val = QLabel(value)
        f = QFont()
        f.setBold(True)
        self.val.setFont(f)
        if accent:
            self.val.setStyleSheet("color:#E0A33E;")
        lay.addWidget(self.lab)
        lay.addStretch(1)
        lay.addWidget(self.val)

    def set_value(self, v: str, color: str | None = None) -> None:
        self.val.setText(v)
        if color:
            self.val.setStyleSheet(f"color:{color};font-weight:600;")


class DistBar(QWidget):
    """类别分布那一小段，每条显示本帧该类检出几个。"""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(6)
        self.rows: dict[str, tuple[QLabel, QLabel]] = {}

        for c in CLASSES:
            row = QHBoxLayout()
            row.setContentsMargins(0, 0, 0, 0)
            row.setSpacing(7)
            chip = QLabel()
            chip.setFixedSize(9, 9)
            chip.setStyleSheet(f"background:{c['color']}; border-radius:2px;")
            name = QLabel(c["zh"])
            name.setObjectName("Muted")
            cnt = QLabel("0")
            f = QFont()
            f.setBold(True)
            cnt.setFont(f)
            row.addWidget(chip)
            row.addWidget(name)
            row.addStretch(1)
            row.addWidget(cnt)
            lay.addLayout(row)
            self.rows[c["en"]] = (name, cnt)

    def load(self, counts: dict[str, int]) -> None:
        for en, (_name, cnt) in self.rows.items():
            n = counts.get(en, 0)
            cnt.setText(str(n))
            cnt.setStyleSheet(
                f"color:{CLASS_COLOR[en]};" if n else "color:#8C9AAA;"
            )