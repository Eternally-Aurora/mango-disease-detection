# -*- coding: utf-8 -*-
"""主窗口。

界面拼装、按钮回调、结果刷新都堆在这一个文件里，确实偏长，
但拆成几个小文件反而不好顺着事件找下去，就先这样放着。
"""

import os

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFont, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication, QComboBox, QFileDialog, QFrame, QGridLayout, QHBoxLayout,
    QLabel, QMainWindow, QMessageBox, QProgressBar, QPushButton, QScrollArea,
    QSizePolicy, QSplitter, QStackedWidget, QStatusBar, QVBoxLayout, QWidget,
)

from .engine import Job, MangoEngine, export_csv, export_json, imwrite_u, list_images
from .theme import DARK, LIGHT, qss
from .widgets import (
    Badge, Card, ClassFilter, DistBar, ImageCanvas, ResultTable, SliderRow, StatRow,
)
from .worker import InferWorker

try:
    APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
except NameError:
    APP_DIR = os.getcwd()
PROJECT_DIR = os.path.dirname(APP_DIR)

# 论文中对比的四个干净数据集模型，按顺序作为预设
WEIGHT_PRESETS = [
    ("YOLOv8s（模型）", r"runs\y8_M_clean\weights\best.pt"),
    ("YOLO11s（对比）",       r"runs\y11_M_clean\weights\best.pt"),
    ("YOLOv8s-P2（对比）",    r"runs\y8_P2_M_clean\weights\best.pt"),
    ("YOLO26s（对比）",       r"runs\y26s_M_clean\weights\best.pt"),
]


def _resolve_weights(rel: str) -> str:
    """找权重文件。

    先在项目根目录找，找不到就往上翻几级。这样整个 mango_ui 目录
    挪到别的地方、或者连盘一起拷走，都不用改代码。
    """
    roots = [PROJECT_DIR]
    cur = PROJECT_DIR
    for _ in range(3):
        cur = os.path.dirname(cur)
        if cur and cur not in roots:
            roots.append(cur)
    for root in roots:
        cand = os.path.join(root, rel)
        if os.path.exists(cand):
            return cand
    return os.path.join(PROJECT_DIR, rel)


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("芒果果皮病害检测系统")
        self.resize(1500, 940)
        self.setMinimumSize(1180, 760)

        self.theme = DARK
        self.engine = MangoEngine()
        self.worker: InferWorker | None = None
        self.results: list[dict] = []
        self.last = None
        self.view_mode = "result"

        self._build_ui()
        self._wire_shortcuts()
        QTimer.singleShot(80, self._load_model)

    # ==================== 界面 ====================
    def _build_ui(self) -> None:
        root = QWidget()
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        outer.addWidget(self._build_header())

        body = QSplitter(Qt.Horizontal)
        body.setHandleWidth(6)
        body.addWidget(self._wrap_scroll(self._build_left(), 246))
        body.addWidget(self._build_center())
        body.addWidget(self._wrap_scroll(self._build_right(), 344))
        body.setStretchFactor(0, 0)
        body.setStretchFactor(1, 1)
        body.setStretchFactor(2, 0)
        body.setSizes([246, 880, 344])
        outer.addWidget(body, 1)

        self.setStatusBar(QStatusBar())
        self.prog = QProgressBar()
        self.prog.setTextVisible(False)
        self.prog.setFixedWidth(190)
        self.prog.setRange(0, 100)
        self.prog.setValue(0)
        self.statusBar().addPermanentWidget(self.prog)
        self.statusBar().showMessage("正在加载模型 …")

    @staticmethod
    def _wrap_scroll(w: QWidget, width: int) -> QScrollArea:
        sa = QScrollArea()
        sa.setWidget(w)
        sa.setWidgetResizable(True)
        sa.setFrameShape(QFrame.NoFrame)
        sa.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        sa.setMinimumWidth(width)
        sa.setMaximumWidth(width + 60)
        return sa

    # ---- 顶部标题栏 ----
    def _build_header(self) -> QWidget:
        bar = QFrame()
        bar.setObjectName("HeaderBar")
        bar.setFixedHeight(58)
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(16, 0, 16, 0)
        lay.setSpacing(10)

        mark = QLabel("芒")
        mark.setFixedSize(30, 30)
        mark.setAlignment(Qt.AlignCenter)
        mf = QFont()
        mf.setPointSize(13)
        mf.setBold(True)
        mark.setFont(mf)
        mark.setStyleSheet(
            "background:#E0A33E; color:#20160A; border-radius:8px; font-weight:700;"
        )

        title = QLabel("芒果果皮病害检测系统")
        title.setObjectName("AppTitle")
        sub = QLabel("fruit localization + disease classification")
        sub.setObjectName("Hint")

        tbox = QVBoxLayout()
        tbox.setSpacing(0)
        tbox.addWidget(title)
        tbox.addWidget(sub)

        lay.addWidget(mark)
        lay.addLayout(tbox)
        lay.addSpacing(10)

        self.b_model = Badge("YOLOv8s", "BadgeAccent")
        self.b_classes = Badge("5 类")
        self.b_device = Badge("设备 …")
        for b in (self.b_model, self.b_classes, self.b_device):
            lay.addWidget(b)

        lay.addStretch(1)

        self.b_state = Badge("空闲", "BadgeOk")
        lay.addWidget(self.b_state)

        self.btn_theme = QPushButton("☾  深色" if self.theme["name"] == "dark" else "☀  浅色")
        self.btn_theme.setFixedWidth(92)
        self.btn_theme.clicked.connect(self._toggle_theme)
        lay.addWidget(self.btn_theme)
        return bar

    # ---- 左侧面板 ----
    def _build_left(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(12, 12, 6, 12)
        lay.setSpacing(12)

        # --- 输入源
        card_src = Card("输入源")
        grid = QGridLayout()
        grid.setSpacing(7)
        self.btn_img = QPushButton("图片检测")
        self.btn_dir = QPushButton("批量文件夹")
        self.btn_vid = QPushButton("视频文件")
        self.btn_cam = QPushButton("摄像头")
        self.btn_img.setObjectName("Primary")
        for i, b in enumerate((self.btn_img, self.btn_dir, self.btn_vid, self.btn_cam)):
            grid.addWidget(b, i // 2, i % 2)
        card_src.add_layout(grid)

        self.btn_stop = QPushButton("■  停止")
        self.btn_stop.setObjectName("Danger")
        self.btn_stop.setEnabled(False)
        card_src.add(self.btn_stop)

        hint = QLabel("提示：可直接把图片拖到中间画布")
        hint.setObjectName("Hint")
        hint.setWordWrap(True)
        card_src.add(hint)

        self.btn_img.clicked.connect(self._pick_image)
        self.btn_dir.clicked.connect(self._pick_folder)
        self.btn_vid.clicked.connect(self._pick_video)
        self.btn_cam.clicked.connect(self._open_camera)
        self.btn_stop.clicked.connect(self._stop)
        lay.addWidget(card_src)

        # --- 参数
        card_p = Card("推理参数")
        self.s_conf = SliderRow("置信度阈值", 0.05, 0.95, 0.25, 0.01, 2)
        self.s_iou = SliderRow("NMS IoU", 0.10, 0.90, 0.45, 0.01, 2)
        self.s_lw = SliderRow("标注线宽", 1, 8, 2, 1, 0)
        for s in (self.s_conf, self.s_iou, self.s_lw):
            card_p.add(s)
        self._link_sliders()
        lay.addWidget(card_p)

        # --- 类别过滤
        card_c = Card("类别过滤")
        self.filter = ClassFilter()
        card_c.add(self.filter)
        row = QHBoxLayout()
        b_all = QPushButton("全选")
        b_none = QPushButton("全不选")
        b_all.clicked.connect(lambda: self.filter.set_all(True))
        b_none.clicked.connect(lambda: self.filter.set_all(False))
        row.addWidget(b_all)
        row.addWidget(b_none)
        card_c.add_layout(row)
        lay.addWidget(card_c)

        # --- 模型
        card_m = Card("模型")
        self.cmb_model = QComboBox()
        for name, rel in WEIGHT_PRESETS:
            self.cmb_model.addItem(name, _resolve_weights(rel))
        self.cmb_model.addItem("自定义权重 …", "")
        self.cmb_model.currentIndexChanged.connect(self._on_model_changed)
        card_m.add(self.cmb_model)

        self.cmb_device = QComboBox()
        self.cmb_device.addItems(["自动 (auto)", "CPU", "GPU (cuda:0)"])
        card_m.add(self.cmb_device)

        self.lb_load = QLabel("尚未加载")
        self.lb_load.setObjectName("Hint")
        self.lb_load.setWordWrap(True)
        card_m.add(self.lb_load)
        lay.addWidget(card_m)

        lay.addStretch(1)
        return w

    def _link_sliders(self) -> None:
        self.s_conf.slider.valueChanged.connect(self._mark_dirty)
        self.s_iou.slider.valueChanged.connect(self._mark_dirty)
        self.s_lw.slider.valueChanged.connect(self._redraw_last)

    def _mark_dirty(self, *_) -> None:
        pass

    # ---- 中间区 ----
    def _build_center(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(6, 12, 6, 12)
        lay.setSpacing(9)

        # 视图切换
        bar = QHBoxLayout()
        bar.setSpacing(4)
        self.seg: dict[str, QPushButton] = {}
        holder = QFrame()
        holder.setObjectName("Card")
        hl = QHBoxLayout(holder)
        hl.setContentsMargins(5, 5, 5, 5)
        hl.setSpacing(3)
        for key, text in (("result", "检测结果"), ("original", "原图"), ("compare", "对比")):
            b = QPushButton(text)
            b.setObjectName("Seg")
            b.setCheckable(True)
            b.setChecked(key == "result")
            b.clicked.connect(lambda _c=False, k=key: self._set_view(k))
            self.seg[key] = b
            hl.addWidget(b)
        bar.addWidget(holder)
        bar.addStretch(1)

        self.lb_src = QLabel("—")
        self.lb_src.setObjectName("Muted")
        bar.addWidget(self.lb_src)
        lay.addLayout(bar)

        # 画布
        self.stack = QStackedWidget()
        self.canvas = ImageCanvas("拖入图片，或点击左侧「图片检测」开始")
        self.canvas.filesDropped.connect(self._on_dropped)
        self.stack.addWidget(self.canvas)

        cmp_w = QWidget()
        cl = QHBoxLayout(cmp_w)
        cl.setContentsMargins(0, 0, 0, 0)
        cl.setSpacing(6)
        self.canvas_a = ImageCanvas("原图")
        self.canvas_b = ImageCanvas("检测结果")
        cl.addWidget(self.canvas_a, 1)
        cl.addWidget(self.canvas_b, 1)
        self.stack.addWidget(cmp_w)
        lay.addWidget(self.stack, 1)

        # 底部信息条
        info = QHBoxLayout()
        self.lb_frame = QLabel("")
        self.lb_frame.setObjectName("Muted")
        self.lb_shape = QLabel("")
        self.lb_shape.setObjectName("Muted")
        info.addWidget(self.lb_frame)
        info.addStretch(1)
        info.addWidget(self.lb_shape)
        lay.addLayout(info)
        return w

    # ---- 右侧面板 ----
    def _build_right(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(6, 12, 12, 12)
        lay.setSpacing(12)

        card_s = Card("本帧统计")
        self.st_targets = StatRow("检出目标", "0", accent=True)
        self.st_ms = StatRow("推理耗时", "-")
        self.st_fps = StatRow("处理速率", "-")
        for s in (self.st_targets, self.st_ms, self.st_fps):
            card_s.add(s)
        lay.addWidget(card_s)

        card_d = Card("类别分布（本帧）")
        self.dist = DistBar()
        card_d.add(self.dist)
        lay.addWidget(card_d)

        card_t = Card("检测明细")
        self.table = ResultTable()
        self.table.setMinimumHeight(190)
        card_t.add(self.table)
        lay.addWidget(card_t, 1)

        card_e = Card("导出")
        r1 = QHBoxLayout()
        self.btn_csv = QPushButton("汇总 CSV")
        self.btn_json = QPushButton("汇总 JSON")
        r1.addWidget(self.btn_csv)
        r1.addWidget(self.btn_json)
        card_e.add_layout(r1)
        self.btn_saveimg = QPushButton("保存标注图片")
        self.btn_savebatch = QPushButton("导出批量结果到文件夹")
        card_e.add(self.btn_saveimg)
        card_e.add(self.btn_savebatch)
        self.lb_count = QLabel("已处理 0 帧")
        self.lb_count.setObjectName("Hint")
        card_e.add(self.lb_count)

        self.btn_csv.clicked.connect(self._export_csv)
        self.btn_json.clicked.connect(self._export_json)
        self.btn_saveimg.clicked.connect(self._save_annotated)
        self.btn_savebatch.clicked.connect(self._save_batch)
        lay.addWidget(card_e)
        return w

    def _wire_shortcuts(self) -> None:
        QShortcut(QKeySequence("Ctrl+O"), self, self._pick_image)
        QShortcut(QKeySequence("Ctrl+D"), self, self._pick_folder)
        QShortcut(QKeySequence("Ctrl+Shift+S"), self, self._save_annotated)
        QShortcut(QKeySequence("Esc"), self, self._stop)
        QShortcut(QKeySequence("Ctrl+T"), self, self._toggle_theme)

    # ==================== 主题 ====================
    def _apply_theme(self) -> None:
        app = QApplication.instance()
        if app:
            app.setStyleSheet(qss(self.theme))
        self.btn_theme.setText("☾  深色" if self.theme["name"] == "dark" else "☀  浅色")

    def _toggle_theme(self) -> None:
        self.theme = LIGHT if self.theme["name"] == "dark" else DARK
        self._apply_theme()

    # ==================== 模型 ====================
    def _on_model_changed(self, idx: int) -> None:
        path = self.cmb_model.itemData(idx)
        if not path:
            f, _ = QFileDialog.getOpenFileName(self, "选择权重文件", PROJECT_DIR, "PyTorch (*.pt)")
            if not f:
                self.cmb_model.setCurrentIndex(0)
                return
            self.cmb_model.setItemData(idx, f)
        self._load_model()

    def _device_arg(self) -> str:
        i = self.cmb_device.currentIndex()
        return "cpu" if i == 1 else ("cuda:0" if i == 2 else ("cuda:0" if self._cuda() else "cpu"))

    @staticmethod
    def _cuda() -> bool:
        try:
            import torch
            return torch.cuda.is_available()
        except Exception:
            return False

    def _load_model(self) -> None:
        path = self.cmb_model.currentData() or self.cmb_model.itemData(0)
        if not path or not os.path.exists(path):
            self.lb_load.setText("权重文件不存在：\n" + str(path))
            self.b_state.setText("无模型")
            return
        QApplication.setOverrideCursor(Qt.WaitCursor)
        self.statusBar().showMessage(f"正在加载 {os.path.basename(os.path.dirname(os.path.dirname(path)))} …")
        QApplication.processEvents()
        try:
            info = self.engine.load(path, self._device_arg())
            self.b_model.setText(self.cmb_model.currentText().split("（")[0].strip() or "model")
            self.b_classes.setText(f"{len(info['classes'])} 类")
            dev = info["device"]
            self.b_device.setText(("GPU " if dev.startswith("cuda") else "CPU ") + dev.split(":")[0])
            self.lb_load.setText(
                f"{info['params_m'] * 100:.0f} 万参数（{info['params_m']:.1f} M）\n"
                f"{len(info['classes'])} 类\n加载 {info['load_s']:.1f}s，预热 {info.get('warm_s', 0):.1f}s\n"
                + "\n".join(f"  {i}  {n}" for i, n in enumerate(info["classes"]))
            )
            self.b_state.setText("就绪")
            self.statusBar().showMessage(f"模型已加载：{os.path.basename(path)}")
            self.canvas.set_hint("拖入图片，或点击左侧「图片检测」开始")
        except Exception as exc:  # noqa: BLE001
            QMessageBox.critical(self, "模型加载失败", f"{type(exc).__name__}: {exc}")
            self.b_state.setText("加载失败")
            self.statusBar().showMessage("模型加载失败")
        finally:
            QApplication.restoreOverrideCursor()

    # ==================== 任务 ====================
    def _current_job(self, kind: str, path: str, save_dir: str = "") -> Job:
        return Job(
            kind=kind,
            path=path,
            conf=float(self.s_conf.value()),
            iou=float(self.s_iou.value()),
            line_width=int(self.s_lw.value()),
            enabled=self.filter.enabled(),
            save_dir=save_dir,
        )

    def _busy(self, on: bool, text: str = "") -> None:
        self.btn_stop.setEnabled(on)
        for b in (self.btn_img, self.btn_dir, self.btn_vid, self.btn_cam):
            b.setEnabled(not on)
        if text:
            self.b_state.setText(text)

    def _start(self, job: Job) -> None:
        if self.engine.model is None:
            QMessageBox.warning(self, "尚未就绪", "模型还在加载或加载失败，请稍候。")
            return
        if self.worker is not None and self.worker.isRunning():
            self._stop()
            return
        if job.kind == "image":
            self.results.clear()
            self.prog.setRange(0, 100)
            self.prog.setValue(0)

        self._busy(True, "运行中")
        self.statusBar().showMessage("正在推理 …")
        self.worker = InferWorker(self.engine, job)
        self.worker.frame.connect(self._on_frame)
        self.worker.progressed.connect(self._on_progress)
        self.worker.failed.connect(self._on_failed)
        self.worker.done.connect(self._on_done)
        self.worker.start()

    def _stop(self) -> None:
        if self.worker is not None and self.worker.isRunning():
            self.worker.stop()
            self.statusBar().showMessage("正在停止 …")

    def _pick_image(self) -> None:
        f, _ = QFileDialog.getOpenFileName(
            self, "选择图片", PROJECT_DIR,
            "图片 (*.jpg *.jpeg *.png *.bmp *.webp *.tif *.tiff);;所有文件 (*)",
        )
        if f:
            self._start(self._current_job("image", f))

    def _pick_folder(self) -> None:
        d = QFileDialog.getExistingDirectory(self, "选择图片文件夹（含子目录）", PROJECT_DIR)
        if d:
            n = len(list_images(d))
            if n == 0:
                QMessageBox.information(self, "没有图片", "该文件夹下没有找到图片文件。")
                return
            self._start(self._current_job("folder", d))

    def _pick_video(self) -> None:
        f, _ = QFileDialog.getOpenFileName(
            self, "选择视频", PROJECT_DIR,
            "视频 (*.mp4 *.avi *.mkv *.mov *.wmv *.flv *.m4v);;所有文件 (*)",
        )
        if f:
            self._start(self._current_job("video", f))

    def _open_camera(self) -> None:
        self._start(self._current_job("camera", "0"))

    def _on_dropped(self, paths: list[str]) -> None:
        if not paths:
            return
        first = paths[0]
        if os.path.isdir(first):
            self._start(self._current_job("folder", first))
        else:
            self._start(self._current_job("image", first))

    # ==================== 回调 ====================
    def _on_progress(self, done: int, total: int) -> None:
        if total > 0:
            self.prog.setRange(0, total)
            self.prog.setValue(done)
        else:
            self.prog.setRange(0, 0)

    def _on_frame(self, r: dict) -> None:
        self.last = r
        if r.get("error"):
            self.statusBar().showMessage(f"{r['name']}：{r['error']}")
            return

        annotated = r["annotated"]
        original = r["original"]
        self.canvas.set_image(annotated if self.view_mode != "original" else original)
        self.canvas_a.set_image(original)
        self.canvas_b.set_image(annotated)

        dets = r["dets"]
        self.table.load(dets)
        self.st_targets.set_value(str(len(dets)), "#E0A33E" if dets else None)
        self.st_ms.set_value(f"{r['ms']:.0f} ms")
        self.st_fps.set_value(f"{1000.0 / r['ms']:.1f} FPS" if r["ms"] > 0 else "-")
        self.dist.load(self._counts(dets))

        self.lb_src.setText(r["name"])
        h, w = (annotated.shape[:2] if annotated is not None else (0, 0))
        self.lb_shape.setText(f"{w} × {h}")
        self.lb_frame.setText(
            f"第 {r['index']} / {r['total'] or '?'} 帧"
        )

        self.results.append({"name": r["name"], "dets": dets, "ms": r["ms"]})
        if len(self.results) > 20000:
            self.results = self.results[-20000:]
        self.lb_count.setText(f"已处理 {len(self.results)} 帧")

    @staticmethod
    def _counts(dets: list[dict]) -> dict[str, int]:
        c: dict[str, int] = {}
        for d in dets:
            c[d["en"]] = c.get(d["en"], 0) + 1
        return c

    def _on_failed(self, msg: str) -> None:
        QMessageBox.warning(self, "推理中断", msg)
        self.statusBar().showMessage("推理中断：" + msg)
        self._busy(False, "空闲")

    def _on_done(self, s: dict) -> None:
        self._busy(False, "空闲")
        self.prog.setRange(0, 100)
        self.prog.setValue(100 if s["frames"] else 0)
        self.statusBar().showMessage(
            f"完成：{s['frames']} 帧，{s['detections']} 个目标，用时 {s['elapsed']:.1f}s"
            + (f"，已保存 {s['saved']} 张" if s["saved"] else "")
        )
        self.worker = None

    # ==================== 视图 ====================
    def _set_view(self, mode: str) -> None:
        self.view_mode = mode
        for k, b in self.seg.items():
            b.setChecked(k == mode)
        self.stack.setCurrentIndex(1 if mode == "compare" else 0)
        if self.last and not self.last.get("error"):
            if mode == "original":
                self.canvas.set_image(self.last["original"])
            elif mode == "result":
                self.canvas.set_image(self.last["annotated"])

    def _redraw_last(self, *_) -> None:
        if not self.last or self.last.get("error") or self.engine.model is None:
            return
        from .engine import draw_detections
        lw = int(self.s_lw.value())
        ann = draw_detections(self.last["original"], self.last["dets"], line_width=lw)
        self.last["annotated"] = ann
        self.canvas.set_image(ann)
        self.canvas_b.set_image(ann)

    # ==================== 导出 ====================
    def _export_csv(self) -> None:
        if not self.results:
            QMessageBox.information(self, "没有结果", "当前还没有检测结果可导出。")
            return
        f, _ = QFileDialog.getSaveFileName(self, "导出 CSV", os.path.join(PROJECT_DIR, "检测汇总.csv"), "CSV (*.csv)")
        if not f:
            return
        export_csv(f, [r for r in self.results if r["dets"]])
        self.statusBar().showMessage("已导出：" + f)

    def _export_json(self) -> None:
        if not self.results:
            QMessageBox.information(self, "没有结果", "当前还没有检测结果可导出。")
            return
        f, _ = QFileDialog.getSaveFileName(self, "导出 JSON", os.path.join(PROJECT_DIR, "检测汇总.json"), "JSON (*.json)")
        if not f:
            return
        export_json(
            f,
            [r for r in self.results if r["dets"]],
            meta={"weights": self.engine.weights, "device": self.engine.device,
                  "conf": self.s_conf.value(), "iou": self.s_iou.value()},
        )
        self.statusBar().showMessage("已导出：" + f)

    def _save_annotated(self) -> None:
        if not self.last or self.last.get("error") or self.last.get("annotated") is None:
            QMessageBox.information(self, "没有图像", "当前没有可保存的标注图。")
            return
        f, _ = QFileDialog.getSaveFileName(
            self, "保存标注图",
            os.path.join(PROJECT_DIR, "标注_" + os.path.basename(self.last.get("name", "result.jpg"))),
            "图片 (*.jpg *.png)",
        )
        if not f:
            return
        imwrite_u(f, self.last["annotated"])
        self.statusBar().showMessage("已保存：" + f)

    def _save_batch(self) -> None:
        """选好源文件夹和输出文件夹，重跑一遍，把带框的图逐张存下来。

        这里没有复用已经算出来的结果，图一多就慢，先这么放着。
        """
        src_dir = QFileDialog.getExistingDirectory(
            self, "第一步：选择要批量检测的图片文件夹", PROJECT_DIR
        )
        if not src_dir:
            return
        n = len(list_images(src_dir))
        if n == 0:
            QMessageBox.information(self, "没有图片", "该文件夹下没有找到图片。")
            return
        out_dir = QFileDialog.getExistingDirectory(
            self, "第二步：选择标注图的输出文件夹", PROJECT_DIR
        )
        if not out_dir:
            return
        if os.path.abspath(out_dir).startswith(os.path.abspath(src_dir)):
            QMessageBox.warning(self, "路径冲突", "输出文件夹不能在输入文件夹内部。")
            return
        self.results.clear()
        self.lb_count.setText("已处理 0 帧")
        self._start(self._current_job("folder", src_dir, save_dir=out_dir))
        self.statusBar().showMessage(f"批量任务已启动：{n} 张图片 → {out_dir}")

    # ==================== 关闭 ====================
    def closeEvent(self, ev) -> None:  # noqa: N802
        if self.worker is not None and self.worker.isRunning():
            self.worker.stop()
            self.worker.wait(3000)
        ev.accept()