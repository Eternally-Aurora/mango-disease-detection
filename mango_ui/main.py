# -*- coding: utf-8 -*-
r"""启动入口。

平时直接双击 run_mango_ui.bat 就行，那个 bat 会用项目自带的 venv 来跑本文件。
手动起的话：

    python main.py
"""

import os
import sys

APP_DIR = os.path.dirname(os.path.abspath(__file__))
if APP_DIR not in sys.path:
    sys.path.insert(0, APP_DIR)

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication

from app.theme import DARK, qss
from app.window import MainWindow


def main() -> int:
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(sys.argv)
    app.setApplicationName("芒果果皮病害检测系统")
    app.setApplicationDisplayName("芒果果皮病害检测系统")
    app.setFont(QFont("Microsoft YaHei UI", 9))
    app.setStyleSheet(qss(DARK))

    win = MainWindow()
    win.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
