from string import Template

PALETTES = {
    "light": dict(
        bg="#f4f6f8", surface="#ffffff", surface_alt="#f8fafc",
        text="#1f2937", muted="#6b7280", border="#d0d7de",
        accent="#4f7cff", accent_hover="#3f6df0", accent_text="#ffffff",
        selection="#dbeafe", selection_text="#111827", header="#e9eef5",
    ),
    "dark": dict(
        bg="#1e1e1e", surface="#252526", surface_alt="#2d2d30",
        text="#f5f5f5", muted="#9ca3af", border="#444444",
        accent="#4f7cff", accent_hover="#6b92ff", accent_text="#ffffff",
        selection="#3d6df2", selection_text="#ffffff", header="#323233",
    ),
}

TEMPLATE = Template("""
* { font-family: "Segoe UI"; font-size: 14px; }
QLabel#title { font-size: 24px; font-weight: 700; padding: 4px 0 8px 0; }
QMainWindow, QDialog { background: $bg; }
QWidget { color: $text; }
QLabel { background: transparent; }

QPushButton {
    background: $accent; color: $accent_text;
    border: none; border-radius: 8px;
    padding: 8px 16px; font-weight: 600;
}
QPushButton:hover { background: $accent_hover; }
QPushButton:disabled { background: $border; color: $muted; }

QLineEdit, QTextEdit, QComboBox {
    background: $surface; border: 1px solid $border;
    border-radius: 8px; padding: 6px 10px;
}
QLineEdit:focus, QTextEdit:focus, QComboBox:focus { border: 1px solid $accent; }

QTableWidget {
    background: $surface; alternate-background-color: $surface_alt;
    border: 1px solid $border; border-radius: 10px;
    selection-background-color: $selection; selection-color: $selection_text;
    gridline-color: transparent;
}
QTableWidget::item { padding: 6px 8px; }
QHeaderView::section {
    background: $header; color: $text; padding: 8px;
    border: none; font-weight: 600;
}

QListWidget, QTextBrowser {
    background: $surface; border: 1px solid $border;
    border-radius: 10px; padding: 6px;
}
QListWidget::item { padding: 8px 10px; border-radius: 6px; }
QListWidget::item:hover { background: $surface_alt; }
QListWidget::item:selected { background: $selection; color: $selection_text; }

QTabWidget::pane { border: none; }
QTabBar::tab {
    background: transparent; color: $muted;
    padding: 8px 16px; margin-right: 4px;
    border-bottom: 2px solid transparent;
}
QTabBar::tab:selected { color: $accent; border-bottom: 2px solid $accent; }

QToolBar { background: $surface; border: none; border-bottom: 1px solid $border; padding: 6px; }
QToolButton { background: transparent; border-radius: 8px; padding: 6px 12px; }
QToolButton:hover { background: $surface_alt; }

QSplitter::handle { background: $border; width: 1px; }
QMenu { background: $surface; border: 1px solid $border; padding: 4px; }
QMenu::item { padding: 6px 20px; border-radius: 6px; }
QMenu::item:selected { background: $selection; color: $selection_text; }
QScrollBar:vertical {
    background: transparent; width: 12px; margin: 2px;
}
QScrollBar::handle:vertical {
    background: $border; border-radius: 4px; min-height: 30px;
}
QScrollBar::handle:vertical:hover { background: $muted; }

QScrollBar:horizontal {
    background: transparent; height: 12px; margin: 2px;
}
QScrollBar::handle:horizontal {
    background: $border; border-radius: 4px; min-width: 30px;
}
QScrollBar::handle:horizontal:hover { background: $muted; }

QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }

QScrollArea { background: transparent; border: none; }
QComboBox QAbstractItemView {
    background: $surface;
    color: $text;
    border: 1px solid $border;
    border-radius: 8px;
    padding: 4px;
    outline: none;
    selection-background-color: $selection;
    selection-color: $selection_text;
}
QComboBox QAbstractItemView::item {
    min-height: 28px;
    padding: 4px 8px;
    border-radius: 6px;
}
QComboBox::drop-down { border: none; width: 24px; }
""")


def build_stylesheet(theme: str = "light") -> str:
    return TEMPLATE.substitute(PALETTES[theme])