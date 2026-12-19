# -*- coding: utf-8 -*-
"""推理引擎。

有两个坑是先踩过才写在这里的：

1) 中文路径下 cv2.imread / cv2.imwrite 可能返回空，
   所以读写都绕开它，走 np.fromfile + cv2.imdecode 和 cv2.imencode + tofile。
2) Ultralytics 自带的 Arial.ttf 没有中文字形，调它的 plot() 画出来是方块，
   所以标注这一段自己写了，字体从系统里挑。
"""

import csv
import json
import os
import time
from dataclasses import dataclass, field
from typing import Iterable

import cv2
import numpy as np

from .theme import CLASS_COLOR, CLASS_ZH

IMAGE_EXT = (".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tif", ".tiff")
VIDEO_EXT = (".mp4", ".avi", ".mkv", ".mov", ".wmv", ".flv", ".m4v")


# ---- 图片读写 ----
def imread_u(path: str, flags: int = cv2.IMREAD_COLOR):
    """读图。为了能认中文路径，没走 cv2.imread。"""
    data = np.fromfile(path, dtype=np.uint8)
    if data.size == 0:
        return None
    return cv2.imdecode(data, flags)


def imwrite_u(path: str, img: np.ndarray) -> bool:
    """写图，同上，也是绕开 cv2 的那套。"""
    ext = os.path.splitext(path)[1] or ".jpg"
    ok, buf = cv2.imencode(ext, img)
    if not ok:
        return False
    buf.tofile(path)
    return True


# ---- 中文字体 ----
_FONT_CANDIDATES = (
    r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\msyhl.ttc",
    r"C:\Windows\Fonts\simhei.ttf",
    r"C:\Windows\Fonts\simsun.ttc",
    r"C:\Windows\Fonts\Deng.ttf",
)
_font_cache: dict[int, object] = {}


def _font(size: int):
    if size in _font_cache:
        return _font_cache[size]
    from PIL import ImageFont

    for path in _FONT_CANDIDATES:
        if os.path.exists(path):
            try:
                f = ImageFont.truetype(path, size)
                _font_cache[size] = f
                return f
            except Exception:
                continue
    f = ImageFont.load_default()
    _font_cache[size] = f
    return f


# ---- 标注绘制 ----
def draw_detections(
    bgr: np.ndarray,
    dets: list[dict],
    line_width: int = 2,
    show_conf: bool = True,
) -> np.ndarray:
    """画框、贴中文标签。返回一张新图，传进来的原图不动。"""
    from PIL import Image, ImageDraw

    if not dets:
        return bgr.copy()

    h, w = bgr.shape[:2]
    scale = max(h, w) / 1000.0
    lw = max(2, int(round(line_width * max(0.75, scale))))
    fs = int(np.clip(min(h, w) * 0.030, 15, 44))
    font = _font(fs)
    pad = max(4, fs // 5)

    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    pil = Image.fromarray(rgb)
    dr = ImageDraw.Draw(pil, "RGBA")

    for d in dets:
        x1, y1, x2, y2 = [int(round(v)) for v in d["xyxy"]]
        x1, y1 = max(0, x1), max(0, y1)
        x2, y2 = min(w - 1, x2), min(h - 1, y2)
        if x2 <= x1 or y2 <= y1:
            continue

        hexc = CLASS_COLOR.get(d["en"], "#E0A33E")
        r, g, b = (int(hexc[i : i + 2], 16) for i in (1, 3, 5))
        color = (r, g, b)

        dr.rectangle([x1, y1, x2, y2], outline=color, width=lw)

        label = d["zh"] + (f"  {d['conf']:.2f}" if show_conf else "")
        tb = dr.textbbox((0, 0), label, font=font)
        tw, th = tb[2] - tb[0], tb[3] - tb[1]
        ch_h = th + 2 * pad
        ch_w = tw + 2 * pad

        # 标签块默认放框上方，越界则落到框内顶部
        ly = y1 - ch_h - lw
        if ly < 0:
            ly = min(y1 + lw, h - ch_h - 1)
        lx = min(max(0, x1), max(0, w - ch_w - 1))

        dr.rectangle([lx, ly, lx + ch_w, ly + ch_h], fill=(r, g, b, 235))
        lum = 0.299 * r + 0.587 * g + 0.114 * b
        dr.text(
            (lx + pad - tb[0], ly + pad - tb[1]),
            label,
            font=font,
            fill=(25, 25, 25, 255) if lum > 150 else (255, 255, 255, 255),
        )

    return cv2.cvtColor(np.asarray(pil), cv2.COLOR_RGB2BGR)


# ---- 文件列举 ----
def list_images(folder: str) -> list[str]:
    out: list[str] = []
    for root, _dirs, files in os.walk(folder):
        for f in sorted(files):
            if f.lower().endswith(IMAGE_EXT):
                out.append(os.path.join(root, f))
    return out


def list_videos(folder: str) -> list[str]:
    out: list[str] = []
    for root, _dirs, files in os.walk(folder):
        for f in sorted(files):
            if f.lower().endswith(VIDEO_EXT):
                out.append(os.path.join(root, f))
    return out


# ---- 结果导出 ----
def export_csv(path: str, rows: Iterable[dict]) -> None:
    rows = list(rows)
    with open(path, "w", newline="", encoding="utf-8-sig") as fh:
        wr = csv.writer(fh)
        wr.writerow(["文件", "序号", "类别", "类别(EN)", "置信度", "x1", "y1", "x2", "y2", "耗时ms"])
        for r in rows:
            for i, d in enumerate(r["dets"], 1):
                wr.writerow(
                    [
                        r["name"], i, d["zh"], d["en"], f"{d['conf']:.4f}",
                        *[f"{v:.1f}" for v in d["xyxy"]], f"{r['ms']:.1f}",
                    ]
                )


def export_json(path: str, rows: Iterable[dict], meta: dict | None = None) -> None:
    payload = {
        "meta": meta or {},
        "results": [
            {
                "file": r["name"],
                "ms": round(r["ms"], 2),
                "detections": [
                    {
                        "class": d["en"], "class_zh": d["zh"],
                        "conf": round(d["conf"], 4),
                        "xyxy": [round(float(v), 1) for v in d["xyxy"]],
                    }
                    for d in r["dets"]
                ],
            }
            for r in rows
        ],
    }
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)


# ---- 推理引擎 ----
@dataclass
class Job:
    kind: str                       # image | folder | video | camera
    path: str = ""
    conf: float = 0.25
    iou: float = 0.45
    imgsz: int = 640
    line_width: int = 2
    enabled: set[str] = field(default_factory=set)
    save_dir: str = ""              # 非空则保存标注结果
    delay_ms: int = 0               # 逐帧间隔，0 为不限速
    max_frames: int = 0             # 0 为不限制


class MangoEngine:
    """YOLO 的加载和单帧推理包一层，界面那边只认这个类。"""

    def __init__(self) -> None:
        self.model = None
        self.device = "cpu"
        self.names: dict[int, str] = {}
        self.weights = ""
        self.params_m: float = 0.0

    def load(self, weights: str, device: str | None = None) -> dict:
        import torch
        from ultralytics import YOLO

        cfg_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".yolo_config")
        os.makedirs(cfg_dir, exist_ok=True)
        os.environ["YOLO_CONFIG_DIR"] = cfg_dir

        if device is None:
            device = "cuda:0" if torch.cuda.is_available() else "cpu"

        t0 = time.time()
        self.model = YOLO(weights)
        self.model.to(device)
        self.weights = weights
        self.device = device
        raw = self.model.names
        self.names = {int(k): str(v) for k, v in raw.items()}

        try:
            self.params_m = sum(p.numel() for p in self.model.model.parameters()) / 1e6
        except Exception:
            self.params_m = 0.0

        # 预热一次：把后端初始化 / 内存分配的一次性开销挪到加载阶段，
        # 否则用户看到的「第一帧」会比稳态慢一个数量级。
        warm_s = 0.0
        try:
            tw = time.time()
            self.model.predict(
                np.zeros((640, 640, 3), dtype=np.uint8),
                imgsz=640, conf=0.25, verbose=False, device=self.device,
            )
            warm_s = time.time() - tw
        except Exception:
            pass

        return {
            "weights": weights,
            "device": device,
            "classes": [self.names[i] for i in sorted(self.names)],
            "params_m": self.params_m,
            "load_s": time.time() - t0,
            "warm_s": warm_s,
        }

    def infer(self, bgr: np.ndarray, job: Job) -> tuple[np.ndarray, list[dict], float]:
        """跑一帧，返回 (画好框的图, 检测结果列表, 耗时毫秒)。"""
        t0 = time.time()
        res = self.model.predict(
            bgr, conf=job.conf, iou=job.iou, imgsz=job.imgsz, verbose=False, device=self.device
        )[0]
        ms = (time.time() - t0) * 1000.0

        dets: list[dict] = []
        boxes = getattr(res, "boxes", None)
        if boxes is not None and len(boxes) > 0:
            xyxy = boxes.xyxy.cpu().numpy()
            confs = boxes.conf.cpu().numpy()
            clss = boxes.cls.cpu().numpy().astype(int)
            for (x1, y1, x2, y2), cf, ci in zip(xyxy, confs, clss):
                en = self.names.get(int(ci), f"class{ci}")
                if job.enabled and en not in job.enabled:
                    continue
                dets.append(
                    {
                        "en": en,
                        "zh": CLASS_ZH.get(en, en),
                        "conf": float(cf),
                        "xyxy": (float(x1), float(y1), float(x2), float(y2)),
                    }
                )
        dets.sort(key=lambda d: -d["conf"])
        annotated = draw_detections(bgr, dets, line_width=job.line_width)
        return annotated, dets, ms
