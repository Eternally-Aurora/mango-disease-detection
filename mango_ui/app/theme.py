# -*- coding: utf-8 -*-
"""配色、类别表，还有那一大坨 Qt 样式表。

想改界面颜色、或者以后要加一类病害，改这一个文件就够了，别处不用动。
"""

# ---- 类别元数据 ----
# 类别顺序与训练时的 dataset.yaml 一致，索引为 0-4。
# 配色取 Okabe-Ito 色盲友好色板，与论文图件体系保持一致。
CLASSES = [
    {"en": "anthracnose",      "zh": "炭疽病",     "color": "#D55E00", "tip": "炭疽病，准确率最高的一类"},
    {"en": "bacterial_canker", "zh": "细菌性溃疡", "color": "#0072B2", "tip": "细菌性溃疡，检测难点"},
    {"en": "scab",             "zh": "疮痂",       "color": "#E69F00", "tip": "疮痂，召回率偏低"},
    {"en": "stem_end_rot",     "zh": "蒂腐病",     "color": "#CC79A7", "tip": "蒂腐病，果柄端发病"},
    {"en": "healthy",          "zh": "健康果实",   "color": "#009E73", "tip": "健康果实"},
]
CLASS_ZH = {c["en"]: c["zh"] for c in CLASSES}
CLASS_EN = {c["zh"]: c["en"] for c in CLASSES}
CLASS_COLOR = {c["en"]: c["color"] for c in CLASSES}
CLASS_TIP = {c["en"]: c["tip"] for c in CLASSES}

# ---- 调色板 ----
DARK = {
    "name": "dark",
    "bg":        "#0F1319",
    "panel":     "#161C24",
    "elevated":  "#1E262F",
    "hover":     "#252F3A",
    "border":    "#2B3540",
    "text":      "#E7EDF4",
    "muted":     "#8C9AAA",
    "accent":    "#E0A33E",
    "accent_hi": "#F2BC5E",
    "accent_fg": "#20160A",
    "ok":        "#4C9A6A",
    "warn":      "#D9A441",
    "danger":    "#C25B5B",
    "canvas":    "#0A0D12",
}

LIGHT = {
    "name": "light",
    "bg":        "#F2F5F8",
    "panel":     "#FFFFFF",
    "elevated":  "#F7F9FB",
    "hover":     "#EAF0F6",
    "border":    "#DCE3EB",
    "text":      "#1B232C",
    "muted":     "#6B7785",
    "accent":    "#B87A16",
    "accent_hi": "#D19A2A",
    "accent_fg": "#FFFFFF",
    "ok":        "#2F7D50",
    "warn":      "#B4820F",
    "danger":    "#A8433F",
    "canvas":    "#E4E9EF",
}

UI_FONT   = "Microsoft YaHei UI, Microsoft YaHei, Segoe UI, sans-serif"
MONO_FONT = "Cascadia Mono, Consolas, monospace"


def qss(t: dict) -> str:
    """把调色板展开成一份全局 QSS。"""
    return f"""
* {{ outline: none; }}

QWidget {{
    background: {t['bg']};
    color: {t['text']};
    font-family: {UI_FONT};
    font-size: 13px;
}}

QMainWindow, QDialog {{ background: {t['bg']}; }}

/* ---------------------------------------------------------- 卡片 / 分组 */
QFrame#Card {{
    background: {t['panel']};
    border: 1px solid {t['border']};
    border-radius: 10px;
}}
QFrame#HeaderBar {{
    background: {t['panel']};
    border: none;
    border-bottom: 1px solid {t['border']};
}}
QLabel#AppTitle {{
    font-size: 17px;
    font-weight: 600;
    color: {t['text']};
}}
QLabel#SectionTitle {{
    font-size: 12px;
    font-weight: 600;
    color: {t['muted']};
    letter-spacing: 1px;
}}
QLabel#Muted {{ color: {t['muted']}; }}
QLabel#Hint  {{ color: {t['muted']}; font-size: 12px; }}

/* ------------------------------------------------------------------ 徽标 */
QLabel#Badge {{
    background: {t['elevated']};
    color: {t['muted']};
    border: 1px solid {t['border']};
    border-radius: 9px;
    padding: 3px 9px;
    font-size: 11px;
}}
QLabel#BadgeAccent {{
    background: {t['accent']};
    color: {t['accent_fg']};
    border: none;
    border-radius: 9px;
    padding: 3px 9px;
    font-size: 11px;
    font-weight: 600;
}}
QLabel#BadgeOk {{
    background: transparent;
    color: {t['ok']};
    border: 1px solid {t['ok']};
    border-radius: 9px;
    padding: 3px 9px;
    font-size: 11px;
}}

/* ------------------------------------------------------------------ 按钮 */
QPushButton {{
    background: {t['elevated']};
    color: {t['text']};
    border: 1px solid {t['border']};
    border-radius: 8px;
    padding: 8px 14px;
    text-align: center;
}}
QPushButton:hover  {{ background: {t['hover']}; border-color: {t['accent']}; }}
QPushButton:pressed {{ background: {t['border']}; }}
QPushButton:disabled {{ color: {t['muted']}; background: {t['panel']}; }}

QPushButton#Primary {{
    background: {t['accent']};
    color: {t['accent_fg']};
    border: none;
    font-weight: 600;
}}
QPushButton#Primary:hover   {{ background: {t['accent_hi']}; }}
QPushButton#Primary:disabled {{ background: {t['border']}; color: {t['muted']}; }}

QPushButton#Danger {{
    background: transparent;
    color: {t['danger']};
    border: 1px solid {t['danger']};
}}
QPushButton#Danger:hover {{ background: {t['danger']}; color: #FFFFFF; }}

QPushButton#Nav {{
    background: transparent;
    border: none;
    border-left: 3px solid transparent;
    border-radius: 0;
    padding: 9px 12px;
    text-align: left;
}}
QPushButton#Nav:hover   {{ background: {t['hover']}; }}
QPushButton#Nav:checked {{
    background: {t['elevated']};
    border-left: 3px solid {t['accent']};
    color: {t['accent']};
    font-weight: 600;
}}

QPushButton#Seg {{
    background: transparent;
    border: none;
    border-radius: 6px;
    padding: 6px 12px;
    color: {t['muted']};
}}
QPushButton#Seg:hover   {{ background: {t['hover']}; color: {t['text']}; }}
QPushButton#Seg:checked {{ background: {t['accent']}; color: {t['accent_fg']}; font-weight: 600; }}

/* ------------------------------------------------------------------ 滑块 */
QSlider::groove:horizontal {{
    height: 4px; background: {t['border']}; border-radius: 2px;
}}
QSlider::sub-page:horizontal {{
    height: 4px; background: {t['accent']}; border-radius: 2px;
}}
QSlider::handle:horizontal {{
    width: 13px; height: 13px; margin: -5px 0;
    background: {t['accent']}; border: 2px solid {t['panel']}; border-radius: 7px;
}}
QSlider::handle:horizontal:hover {{ background: {t['accent_hi']}; }}

/* -------------------------------------------------------------- 表格视图 */
QTableWidget, QTableView {{
    background: {t['panel']};
    alternate-background-color: {t['elevated']};
    border: 1px solid {t['border']};
    border-radius: 8px;
    gridline-color: {t['border']};
    selection-background-color: {t['accent']};
    selection-color: {t['accent_fg']};
}}
QTableWidget::item {{ padding: 5px 7px; border: none; }}
QHeaderView::section {{
    background: {t['elevated']};
    color: {t['muted']};
    border: none;
    border-bottom: 1px solid {t['border']};
    padding: 7px;
    font-size: 12px;
    font-weight: 600;
}}
QTableCornerButton::section {{ background: {t['elevated']}; border: none; }}

/* ---------------------------------------------------------- 复选框 / 下拉 */
QCheckBox {{ spacing: 7px; }}
QCheckBox::indicator {{
    width: 15px; height: 15px;
    border: 1px solid {t['border']};
    border-radius: 4px;
    background: {t['elevated']};
}}
QCheckBox::indicator:hover {{ border-color: {t['accent']}; }}
QCheckBox::indicator:checked {{ background: {t['accent']}; border-color: {t['accent']}; }}

QComboBox {{
    background: {t['elevated']};
    border: 1px solid {t['border']};
    border-radius: 8px;
    padding: 7px 10px;
}}
QComboBox:hover {{ border-color: {t['accent']}; }}
QComboBox::drop-down {{ border: none; width: 22px; }}
QComboBox QAbstractItemView {{
    background: {t['panel']};
    border: 1px solid {t['border']};
    selection-background-color: {t['accent']};
    selection-color: {t['accent_fg']};
}}

/* ------------------------------------------------------------------ 其他 */
QProgressBar {{
    background: {t['elevated']};
    border: none;
    border-radius: 3px;
    height: 5px;
    text-align: center;
    color: transparent;
}}
QProgressBar::chunk {{ background: {t['accent']}; border-radius: 3px; }}

QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{
    background: {t['border']}; border-radius: 5px; min-height: 28px;
}}
QScrollBar::handle:vertical:hover {{ background: {t['muted']}; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{
    background: {t['border']}; border-radius: 5px; min-width: 28px;
}}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}

QStatusBar {{ background: {t['panel']}; border-top: 1px solid {t['border']}; color: {t['muted']}; }}
QStatusBar::item {{ border: none; }}

QToolTip {{
    background: {t['elevated']};
    color: {t['text']};
    border: 1px solid {t['border']};
    border-radius: 6px;
    padding: 5px 8px;
}}

QSplitter::handle {{ background: transparent; }}
QSplitter::handle:hover {{ background: {t['border']}; }}
"""
