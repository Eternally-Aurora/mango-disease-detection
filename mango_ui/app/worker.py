# -*- coding: utf-8 -*-
"""推理线程。

四种输入都丢进来跑，串行处理。放线程里主要是为了让界面不卡，
顺带支持中途按停止。
"""

import os
import time

import cv2
import numpy as np
from PySide6.QtCore import QThread, Signal

from .engine import Job, imread_u, imwrite_u, list_images


class InferWorker(QThread):
    """照 Job 里的参数逐帧跑，结果用信号发回主线程。"""

    frame = Signal(dict)          # 单帧结果
    progressed = Signal(int, int)  # 已完成, 总数（总数 0 表示未知/流式）
    failed = Signal(str)
    done = Signal(dict)           # 汇总

    def __init__(self, engine, job: Job, parent=None) -> None:
        super().__init__(parent)
        self.engine = engine
        self.job = job
        self._stop = False

    def stop(self) -> None:
        self._stop = True

    # ---- 内部小工具 ----
    def _enabled_ok(self, _name: str) -> bool:
        return True

    def _save(self, idx: int, annotated: np.ndarray) -> None:
        if not self.job.save_dir:
            return
        stem = os.path.splitext(os.path.basename(self.job.path or "frame"))[0]
        out = os.path.join(self.job.save_dir, f"{idx:05d}_{stem}.jpg")
        try:
            imwrite_u(out, annotated)
        except Exception:
            pass

    # ---- run 主体 ----
    def run(self) -> None:  # noqa: C901
        job = self.job
        summary = {"frames": 0, "detections": 0, "elapsed": 0.0, "saved": 0, "kind": job.kind}
        t_start = time.time()

        try:
            if job.kind == "image":
                self._run_images([job.path], summary)
            elif job.kind == "folder":
                files = list_images(job.path)
                if not files:
                    self.failed.emit("该文件夹内没有找到图片文件。")
                    return
                self._run_images(files, summary)
            elif job.kind == "video":
                self._run_stream(job.path, summary)
            elif job.kind == "camera":
                src = int(job.path) if str(job.path).isdigit() else job.path
                self._run_stream(src, summary)
            else:
                self.failed.emit(f"未知任务类型：{job.kind}")
                return
        except Exception as exc:  # noqa: BLE001
            self.failed.emit(f"{type(exc).__name__}: {exc}")
            return

        summary["elapsed"] = time.time() - t_start
        self.done.emit(summary)

    # ---- 图片 / 文件夹模式 ----
    def _run_images(self, files: list[str], summary: dict) -> None:
        total = len(files)
        self.progressed.emit(0, total)
        for i, path in enumerate(files, 1):
            if self._stop:
                break
            bgr = imread_u(path)
            if bgr is None:
                self.frame.emit(
                    {
                        "index": i, "total": total, "name": os.path.basename(path),
                        "path": path, "original": None, "annotated": None,
                        "dets": [], "ms": 0.0, "error": "无法读取图片",
                    }
                )
                self.progressed.emit(i, total)
                continue

            annotated, dets, ms = self.engine.infer(bgr, self.job)
            summary["frames"] += 1
            summary["detections"] += len(dets)
            if self.job.save_dir:
                self._save(i, annotated)
                summary["saved"] += 1

            self.frame.emit(
                {
                    "index": i, "total": total, "name": os.path.basename(path),
                    "path": path, "original": bgr, "annotated": annotated,
                    "dets": dets, "ms": ms, "error": "",
                }
            )
            self.progressed.emit(i, total)
            if self.job.delay_ms:
                self.msleep(self.job.delay_ms)
            if self.job.max_frames and summary["frames"] >= self.job.max_frames:
                break

    # ---- 视频 / 摄像头模式 ----
    def _run_stream(self, src, summary: dict) -> None:
        cap = cv2.VideoCapture(src)
        if not cap.isOpened():
            self.failed.emit("无法打开视频源，请检查路径或摄像头是否被占用。")
            return

        try:
            total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) if isinstance(src, str) else 0
            idx = 0
            while not self._stop:
                ok, bgr = cap.read()
                if not ok:
                    break
                idx += 1

                annotated, dets, ms = self.engine.infer(bgr, self.job)
                summary["frames"] += 1
                summary["detections"] += len(dets)
                if self.job.save_dir:
                    self._save(idx, annotated)
                    summary["saved"] += 1

                self.frame.emit(
                    {
                        "index": idx, "total": total, "name": f"frame {idx}",
                        "path": "", "original": bgr, "annotated": annotated,
                        "dets": dets, "ms": ms, "error": "",
                    }
                )
                if total:
                    self.progressed.emit(idx, total)
                if self.job.delay_ms:
                    self.msleep(self.job.delay_ms)
                if self.job.max_frames and summary["frames"] >= self.job.max_frames:
                    break
        finally:
            cap.release()