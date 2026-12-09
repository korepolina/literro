from html import escape
from pathlib import Path

import pymupdf
from PySide6.QtGui import QIcon, QAction, QImage, QPixmap, QDesktopServices
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget,
    QVBoxLayout, QHBoxLayout,
    QPushButton, QTableWidget, QTableWidgetItem,
    QDialog, QFormLayout, QLineEdit,
    QLabel, QTextEdit, QMessageBox,
    QFileDialog, QComboBox, QSplitter,
    QListWidget, QListWidgetItem,
    QToolBar,
    QTabWidget,
    QMenu,
    QCheckBox,
    QTextBrowser, QScrollArea, QDialogButtonBox
)

from db import Database
from models import Reference, RefType, Author
from exporter import export_txt
from pdf_import import extract_metadata

from PySide6.QtGui import QIcon, QAction, QImage, QPixmap
from PySide6.QtCore import Qt, QUrl

from firebase_sync import (
    upload_to_cloud,
    download_from_cloud
)


TYPE_NAMES = {
    RefType.ARTICLE: "Статья",
    RefType.BOOK: "Книга",
    RefType.WEBSITE: "Веб-сайт",
    RefType.CONFERENCE: "Конференция",
    RefType.THESIS: "Диссертация",
    RefType.OTHER: "Другое"
}


class AddReferenceDialog(QDialog):
    def __init__(self, ref=None, parent=None):
        super().__init__(parent)

        self.ref = ref

        self.setWindowTitle("Источник")
        self.resize(400, 300)

        layout = QFormLayout(self)

        self.type_box = QComboBox()

        for ref_type, name in TYPE_NAMES.items():
            self.type_box.addItem(name, ref_type)

        self.title_edit = QLineEdit()
        self.year_edit = QLineEdit()
        self.authors_edit = QLineEdit()
        self.url_edit = QLineEdit()
        self.file_edit = QLineEdit()
        self.tags_edit = QLineEdit()
        self.note_edit = QTextEdit()

        layout.addRow("Тип", self.type_box)
        layout.addRow("Название", self.title_edit)
        layout.addRow("Авторы", self.authors_edit)
        layout.addRow("Год", self.year_edit)
        layout.addRow("Ссылка", self.url_edit)
        layout.addRow("PDF", self.file_edit)
        layout.addRow("Теги", self.tags_edit)
        layout.addRow("Заметка", self.note_edit)

        file_btn = QPushButton("Выбрать PDF")
        file_btn.clicked.connect(self.choose_file)

        layout.addRow(file_btn)

        save_btn = QPushButton("Сохранить")
        save_btn.clicked.connect(self.save)

        layout.addRow(save_btn)

        if ref:
            index = self.type_box.findData(ref.ref_type)
            if index >= 0:
                self.type_box.setCurrentIndex(index)

            self.title_edit.setText(ref.title)
            self.authors_edit.setText(", ".join(a.full_name("full") for a in ref.authors))
            self.year_edit.setText(str(ref.year or ""))
            self.url_edit.setText(ref.url)
            self.file_edit.setText(ref.file_path)
            self.tags_edit.setText(", ".join(ref.tags))
            self.note_edit.setPlainText(ref.note)

    def choose_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Выбрать PDF",
            "",
            "PDF Files (*.pdf)"
        )

        if path:
            self.file_edit.setText(path)

    def save(self):
        if not self.title_edit.text().strip():
            QMessageBox.warning(self, "Ошибка", "Введите название")
            return

        self.accept()

    def get_reference(self):
        year = None

        if self.year_edit.text().strip():
            try:
                year = int(self.year_edit.text())
            except ValueError:
                year = None

        authors = []

        for item in self.authors_edit.text().split(","):
            item = item.strip()
            if item:
                authors.append(Author.from_string(item))

        tags = [
            t.strip()
            for t in self.tags_edit.text().split(",")
            if t.strip()
        ]

        if self.ref:
            ref = self.ref
        else:
            ref = Reference()

        ref.ref_type = RefType(self.type_box.currentData())

        ref.title = self.title_edit.text().strip()
        ref.authors = authors
        ref.year = year
        ref.url = self.url_edit.text().strip()
        ref.file_path = self.file_edit.text().strip()
        ref.tags = tags
        ref.note = self.note_edit.toPlainText().strip()

        return ref


class SettingsDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)

        self.setWindowTitle("Настройки")
        self.resize(300, 150)

        layout = QVBoxLayout(self)

        self.dark_theme = QCheckBox("Тёмная тема")
        layout.addWidget(self.dark_theme)

        save_btn = QPushButton("Сохранить")
        save_btn.clicked.connect(self.accept)
        layout.addWidget(save_btn)

class QuoteDialog(QDialog):
    def __init__(self, text="", page="", comment="", parent=None):
        super().__init__(parent)
        self.setWindowTitle("Цитата")
        self.resize(450, 320)

        layout = QFormLayout(self)
        self.text_edit = QTextEdit()
        self.text_edit.setPlainText(text)
        self.page_edit = QLineEdit(page)
        self.comment_edit = QLineEdit(comment)

        layout.addRow("Текст", self.text_edit)
        layout.addRow("Страница", self.page_edit)
        layout.addRow("Комментарий", self.comment_edit)

        box = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        box.accepted.connect(self.validate)
        box.rejected.connect(self.reject)
        layout.addRow(box)

    def validate(self):
        if not self.text_edit.toPlainText().strip():
            QMessageBox.warning(self, "Ошибка", "Введите текст цитаты")
            return
        self.accept()

    def values(self):
        return (self.text_edit.toPlainText().strip(),
                self.page_edit.text().strip(),
                self.comment_edit.text().strip())

class PdfPreview(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.doc = None
        self.page_no = 0

        layout = QVBoxLayout(self)

        nav = QHBoxLayout()
        self.prev_btn = QPushButton("◀")
        self.next_btn = QPushButton("▶")
        self.page_label = QLabel("")
        self.prev_btn.clicked.connect(lambda: self.go(-1))
        self.next_btn.clicked.connect(lambda: self.go(1))
        nav.addWidget(self.prev_btn)
        nav.addWidget(self.page_label)
        nav.addWidget(self.next_btn)
        nav.addStretch()
        layout.addLayout(nav)

        self.image = QLabel(alignment=Qt.AlignCenter)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(self.image)
        layout.addWidget(scroll)

    def load(self, path):
        if self.doc:
            self.doc.close()
            self.doc = None
        self.page_no = 0

        if not path:
            self._message("PDF не прикреплён")
        elif not Path(path).exists():
            self._message("Файл не найден")
        else:
            try:
                self.doc = pymupdf.open(path)
                self.render()
            except Exception as e:
                self._message(f"Не удалось открыть PDF:\n{e}")

    def _message(self, text):
        self.image.setPixmap(QPixmap())
        self.image.setText(text)
        self.page_label.setText("")
        self.prev_btn.setEnabled(False)
        self.next_btn.setEnabled(False)

    def go(self, delta):
        if self.doc and 0 <= self.page_no + delta < len(self.doc):
            self.page_no += delta
            self.render()

    def render(self):
        page = self.doc[self.page_no]
        pix = page.get_pixmap(matrix=pymupdf.Matrix(1.4, 1.4), alpha=False)
        img = QImage(pix.samples, pix.width, pix.height, pix.stride,
                     QImage.Format_RGB888).copy()
        self.image.setPixmap(QPixmap.fromImage(img))
        self.page_label.setText(f"Стр. {self.page_no + 1} / {len(self.doc)}")
        self.prev_btn.setEnabled(self.page_no > 0)
        self.next_btn.setEnabled(self.page_no < len(self.doc) - 1)

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Literro")
        self.resize(1200, 700)

        self.db = Database("refs.db")
        self.db.connect()

        central = QWidget()
        self.setCentralWidget(central)

        layout = QVBoxLayout(central)

        self.toolbar = QToolBar()
        self.toolbar.setMovable(False)
        self.toolbar.setFloatable(False)

        self.addToolBar(self.toolbar)

        settings_action = QAction("⚙ Настройки", self)
        settings_action.triggered.connect(self.open_settings)

        self.toolbar.addAction(settings_action)

        self.apply_toolbar_style(dark=False)

        self.sidebar = QListWidget()
        self.sidebar.addItems([
            "📚 Все записи",
            "📝 Статьи",
            "📘 Книги",
            "🌐 Сайты"
        ])

        splitter = QSplitter()
        layout.addWidget(splitter)

        left_widget = QWidget()
        right_widget = QWidget()

        splitter.addWidget(self.sidebar)
        splitter.addWidget(left_widget)
        splitter.addWidget(right_widget)

        left_layout = QVBoxLayout(left_widget)
        right_layout = QVBoxLayout(right_widget)

        buttons = QHBoxLayout()

        self.add_btn = QPushButton("➕ Добавить")
        self.delete_btn = QPushButton("🗑 Удалить")
        self.import_btn = QPushButton("📥 Из PDF")
        self.import_btn.clicked.connect(self.import_pdf)
        buttons.addWidget(self.import_btn)
        self.export_btn = QPushButton("📄 Экспорт")
        self.upload_btn = QPushButton("☁ Upload")
        self.download_btn = QPushButton("☁ Download")

        self.upload_btn.clicked.connect(self.upload_cloud)
        self.download_btn.clicked.connect(self.download_cloud)

        title = QLabel("📚 Literro — Менеджер литературы")
        title.setStyleSheet("font-size: 24px; font-weight: bold; padding: 8px;")

        left_layout.addWidget(title)

        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Поиск...")

        buttons.addWidget(self.add_btn)
        buttons.addWidget(self.delete_btn)
        buttons.addWidget(self.export_btn)

        buttons.addSpacing(15)

        buttons.addWidget(self.upload_btn)
        buttons.addWidget(self.download_btn)

        buttons.addStretch()

        buttons.addWidget(QLabel("Поиск:"))
        buttons.addWidget(self.search_edit)

        left_layout.addLayout(buttons)

        self.table = QTableWidget()
        self.table.setShowGrid(False)
        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(True)
        self.table.setStyleSheet("alternate-background-color: #f8fafc;")
        self.table.setColumnCount(5)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.horizontalHeader().setDefaultSectionSize(180)
        self.table.horizontalHeader().setMinimumSectionSize(120)
        self.table.horizontalHeader().setHighlightSections(False)

        self.table.setHorizontalHeaderLabels([
            "ID", "Название", "Год", "Теги", "Ссылка"
        ])

        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)

        left_layout.addWidget(self.table)

        self.tabs = QTabWidget()

        self.details = QTextBrowser()
        self.details = QTextBrowser()
        self.details.setOpenLinks(False)
        self.details.anchorClicked.connect(self.open_link)
        self.details.setStyleSheet("""
            QTextBrowser {
                background: white;
                border: 1px solid #d0d7de;
                border-radius: 10px;
                padding: 8px;
            }
        """)

        right_layout.addWidget(QLabel("Информация о записи"))

        quotes_tab = QWidget()
        q_layout = QVBoxLayout(quotes_tab)

        self.quotes_list = QListWidget()
        self.quotes_list.setWordWrap(True)
        self.quotes_list.setSpacing(4)
        q_layout.addWidget(self.quotes_list)

        q_buttons = QHBoxLayout()
        add_q = QPushButton("➕ Цитата")
        edit_q = QPushButton("✏ Изменить")
        del_q = QPushButton("🗑 Удалить")
        add_q.clicked.connect(self.add_quote)
        edit_q.clicked.connect(self.edit_quote)
        del_q.clicked.connect(self.delete_quote)
        for b in (add_q, edit_q, del_q):
            q_buttons.addWidget(b)
        q_layout.addLayout(q_buttons)

        self.quotes_list.itemDoubleClicked.connect(lambda _: self.edit_quote())

        self.pdf_preview = PdfPreview()
        self.tabs.addTab(self.details, "Информация")
        self.tabs.addTab(self.pdf_preview, "PDF")
        self.tabs.addTab(quotes_tab, "Цитаты")

        right_layout.addWidget(self.tabs)

        self.add_btn.clicked.connect(self.add_reference)
        self.delete_btn.clicked.connect(self.delete_reference)
        self.export_btn.clicked.connect(self.export_references)
        self.search_edit.textChanged.connect(self.search_references)
        self.table.cellDoubleClicked.connect(self.edit_reference)
        self.table.itemSelectionChanged.connect(self.show_details)
        self.table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self.open_context_menu)

        self.sidebar.itemClicked.connect(self.filter_sidebar)

        self.load_data()

    def apply_toolbar_style(self, dark=False):
        if dark:
            self.toolbar.setStyleSheet("""
                QToolBar {
                    spacing: 8px;
                    padding: 6px;
                    background: #252526;
                    border: none;
                    border-bottom: 1px solid #444;
                }

                QToolButton {
                    color: white;
                    border-radius: 8px;
                    padding: 6px 12px;
                    background: transparent;
                }

                QToolButton:hover {
                    background: #323233;
                }

                QLabel {
                    color: white;
                }
            """)
        else:
            self.toolbar.setStyleSheet("""
                QToolBar {
                    spacing: 8px;
                    padding: 6px;
                    background: white;
                    border: none;
                    border-bottom: 1px solid #dcdcdc;
                }

                QToolButton {
                    color: black;
                    border-radius: 8px;
                    padding: 6px 12px;
                    background: transparent;
                }

                QToolButton:hover {
                    background: #f2f4f7;
                }

                QLabel {
                    color: black;
                }
            """)

    def filter_sidebar(self, item):
        text = item.text()

        if "Статьи" in text:
            refs = self.db.by_type(RefType.ARTICLE)
        elif "Книги" in text:
            refs = self.db.by_type(RefType.BOOK)
        elif "Сайты" in text:
            refs = self.db.by_type(RefType.WEBSITE)
        else:
            refs = self.db.all()

        self.load_data(refs)

    def load_data(self, refs=None):
        if refs is None:
            refs = self.db.all()
        self.table.setRowCount(len(refs))

        for row, ref in enumerate(refs):
            self.table.setItem(row, 0, QTableWidgetItem(str(ref.id)))
            self.table.setItem(row, 1, QTableWidgetItem(ref.title))
            self.table.setItem(row, 2, QTableWidgetItem(str(ref.year or "")))
            self.table.setItem(row, 3, QTableWidgetItem(", ".join(ref.tags)))
            self.table.setItem(row, 4, QTableWidgetItem(ref.url))

        self.table.setColumnWidth(0, 70)
        self.table.setColumnWidth(1, 320)
        self.table.setColumnWidth(2, 100)
        self.table.setColumnWidth(3, 220)

        self.table.horizontalHeader().setStretchLastSection(True)

    def show_details(self):
        self.details.clear()
        self.pdf_preview.load("")
        self.quotes_list.clear()

        row = self.table.currentRow()
        if row < 0:
            return

        ref = self.db.get(int(self.table.item(row, 0).text()))
        if not ref:
            return

        def line(label, value):
            return f"<tr><td><b>{label}:</b>&nbsp;</td><td>{value}</td></tr>"

        authors = ", ".join(a.full_name("full") for a in ref.authors)
        rows = [
            line("Тип", escape(TYPE_NAMES.get(ref.ref_type, ref.ref_type.value))),
            line("Название", escape(ref.title)),
            line("Авторы", escape(authors)),
            line("Год", escape(str(ref.year or ""))),
            line("Теги", escape(", ".join(ref.tags))),
        ]

        if ref.url:
            u = escape(ref.url, quote=True)
            rows.append(line("Ссылка", f'<a href="{u}">{u}</a>'))

        if ref.file_path:
            p = Path(ref.file_path)
            if p.exists():
                href = QUrl.fromLocalFile(str(p)).toString()
                rows.append(line("PDF", f'<a href="{href}">📄 Открыть {escape(p.name)}</a>'))
            else:
                rows.append(line("PDF", f"файл не найден: {escape(ref.file_path)}"))

        if ref.note:
            rows.append(line("Заметка", escape(ref.note).replace("\n", "<br>")))

        self.details.setHtml(f"<table cellpadding='4'>{''.join(rows)}</table>")

        self.pdf_preview.load(ref.file_path)
        self.load_quotes()

    def add_reference(self):
        dialog = AddReferenceDialog(parent=self)
        if dialog.exec():
            ref = dialog.get_reference()
            self.db.save(ref)
            self.load_data()

    def delete_reference(self):
        row = self.table.currentRow()
        if row < 0:
            return

        ref_id = int(self.table.item(row, 0).text())
        self.db.delete(ref_id)
        self.load_data()

    def edit_reference(self, row, column):
        ref_id = int(self.table.item(row, 0).text())
        ref = self.db.get(ref_id)

        dialog = AddReferenceDialog(ref=ref, parent=self)

        if dialog.exec():
            updated = dialog.get_reference()
            self.db.save(updated)
            self.load_data()

    def search_references(self):
        text = self.search_edit.text().strip()

        if not text:
            refs = self.db.all()
        else:
            refs = self.db.search(text)

        self.load_data(refs)

    def open_context_menu(self, pos):
        row = self.table.currentRow()

        if row < 0:
            return

        menu = QMenu(self)

        edit_action = menu.addAction("Редактировать")
        delete_action = menu.addAction("Удалить")

        action = menu.exec(self.table.mapToGlobal(pos))

        if action == edit_action:
            self.edit_reference(row, 0)
        elif action == delete_action:
            self.delete_reference()

    def open_settings(self):
        dialog = SettingsDialog(self)

        if dialog.exec():
            if dialog.dark_theme.isChecked():
                self.enable_dark_theme()
            else:
                self.disable_dark_theme()

    def enable_dark_theme(self):
        self.setStyleSheet("""
            QWidget {
                background-color: #1e1e1e;
                color: #f5f5f5;
                font-size: 13px;
            }

            QLineEdit,
            QTextEdit,
            QListWidget,
            QComboBox {
                background-color: #2b2b2b;
                color: white;
                border: 1px solid #444;
                border-radius: 8px;
                padding: 6px;
            }

            QTableWidget {
                background-color: #252526;
                color: white;
                border: none;
                gridline-color: transparent;
                alternate-background-color: #2d2d30;
                selection-background-color: #3d6df2;
                selection-color: white;
            }

            QTableWidget::item {
                padding: 8px;
            }

            QHeaderView::section {
                background-color: #323233;
                color: white;
                padding: 8px;
                border: none;
                border-bottom: 1px solid #444;
                font-weight: bold;
            }

            QTableCornerButton::section {
                background-color: #323233;
                border: none;
            }

            QListWidget {
                background-color: #2b2b2b;
                color: white;
                border-radius: 10px;
                padding: 8px;
            }

            QListWidget::item {
                padding: 6px;
                border-radius: 6px;
            }

            QListWidget::item:hover {
                background: #323233;
            }

            QListWidget::item:selected {
                background-color: #3d6df2;
                color: white;
            }

            QPushButton {
                background-color: #2d2d30;
                color: white;
                border: 1px solid #444;
                border-radius: 10px;
                padding: 8px 14px;
            }

            QPushButton:hover {
                background-color: #3a3a3d;
            }

            QPushButton:pressed {
                background-color: #46464a;
            }

            QTabWidget::pane {
                border: none;
            }

            QTabBar::tab {
                background: #2b2b2b;
                color: #cccccc;
                padding: 8px 14px;
                border-top-left-radius: 8px;
                border-top-right-radius: 8px;
                margin-right: 2px;
            }

            QTabBar::tab:selected {
                background: #3d6df2;
                color: white;
            }

            QLabel {
                color: white;
            }
        """)

        self.apply_toolbar_style(dark=True)

    def disable_dark_theme(self):
        self.setStyleSheet("")

        self.apply_toolbar_style(dark=False)

        app = QApplication.instance()

        app.setStyleSheet("""
            QWidget {
                font-size: 14px;
            }

            QMainWindow {
                background-color: #f4f6f8;
            }

            QPushButton {
                min-height: 36px;
                background-color: #4f7cff;
                color: white;
                border: none;
                border-radius: 8px;
                padding: 8px 14px;
                font-weight: bold;
            }

            QPushButton:hover {
                background-color: #3f6df0;
            }

            QPushButton:pressed {
                background-color: #345ed1;
            }

            QLineEdit, QTextEdit, QComboBox {
                min-height: 32px;
                background: white;
                border: 1px solid #d0d7de;
                border-radius: 8px;
                padding: 6px;
            }

            QTableWidget {
                selection-background-color: #dbeafe;
                selection-color: black;
                background: white;
                border: 1px solid #d0d7de;
                border-radius: 10px;
                gridline-color: transparent;
            }

            QHeaderView::section {
                background-color: #e9eef5;
                color: black;
                padding: 8px;
                border: none;
                font-weight: bold;
            }

            QListWidget {
                background: white;
                border: 1px solid #d0d7de;
                border-radius: 10px;
                padding: 6px;
            }

            QLabel {
                color: black;
                font-weight: bold;
            }

            QSplitter::handle {
                background: #d0d7de;
                width: 2px;
            }
        """)

    def open_settings(self):
        menu = QMenu(self)

        dark_action = menu.addAction("🌙 Тёмная тема")
        light_action = menu.addAction("☀ Светлая тема")

        button = self.toolbar.widgetForAction(
            self.toolbar.actions()[0]
        )

        pos = button.mapToGlobal(button.rect().bottomLeft())

        action = menu.exec(pos)

        if action == dark_action:
            self.enable_dark_theme()

        elif action == light_action:
            self.disable_dark_theme()

    def export_references(self):
        refs = self.db.all()
        export_txt(refs, "literature.txt")

        QMessageBox.information(
            self,
            "Экспорт",
            "Список литературы сохранён в literature.txt"
        )

    def closeEvent(self, event):
        self.db.close()
        self.pdf_preview.load("")
        event.accept()

    def upload_cloud(self):
        try:
            count = upload_to_cloud(self.db)

            QMessageBox.information(
                self,
                "Cloud",
                f"Загружено {count} записей в Firebase"
            )

        except Exception as e:
            QMessageBox.critical(
                self,
                "Ошибка",
                str(e)
            )

    def download_cloud(self):
        try:
            count = download_from_cloud(self.db)

            self.load_data()

            QMessageBox.information(
                self,
                "Cloud",
                f"Получено {count} записей из Firebase"
            )

        except Exception as e:
            QMessageBox.critical(
                self,
                "Ошибка",
                str(e)
            )

    def import_pdf(self):
        path, _ = QFileDialog.getOpenFileName(self, "Выбрать PDF", "", "PDF (*.pdf)")
        if not path:
            return
        try:
            ref = extract_metadata(path)
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", str(e))
            return

        dialog = AddReferenceDialog(ref=ref, parent=self)  # предзаполненная форма
        if dialog.exec():
            self.db.save(dialog.get_reference())
            self.load_data()

    def current_ref_id(self):
        row = self.table.currentRow()
        return int(self.table.item(row, 0).text()) if row >= 0 else None

    def load_quotes(self):
        self.quotes_list.clear()
        ref_id = self.current_ref_id()
        if ref_id is None:
            return
        for q in self.db.quotes(ref_id):
            label = f"«{q.text}»"
            if q.page:
                label += f"  (с. {q.page})"
            if q.comment:
                label += f"\n💬 {q.comment}"
            item = QListWidgetItem(label)
            item.setData(Qt.UserRole, (q.id, q.text, q.page, q.comment))
            self.quotes_list.addItem(item)

    def add_quote(self):
        ref_id = self.current_ref_id()
        if ref_id is None:
            QMessageBox.information(self, "Цитаты", "Сначала выберите запись в таблице")
            return
        dlg = QuoteDialog(parent=self)
        if dlg.exec():
            self.db.add_quote(ref_id, *dlg.values())
            self.load_quotes()

    def edit_quote(self):
        item = self.quotes_list.currentItem()
        if not item:
            return
        qid, text, page, comment = item.data(Qt.UserRole)
        dlg = QuoteDialog(text, page, comment, parent=self)
        if dlg.exec():
            self.db.update_quote(qid, *dlg.values())
            self.load_quotes()

    def delete_quote(self):
        item = self.quotes_list.currentItem()
        if item:
            self.db.delete_quote(item.data(Qt.UserRole)[0])
            self.load_quotes()

    def open_link(self, url):
        if not QDesktopServices.openUrl(url):
            QMessageBox.warning(self, "Ошибка", f"Не удалось открыть:\n{url.toString()}")


if __name__ == "__main__":
    app = QApplication([])
    window = MainWindow()

    app.setStyleSheet("""
        QWidget {
            font-size: 14px;
        }

        QMainWindow {
            background-color: #f4f6f8;
        }

        QPushButton {
            min-height: 36px;
            background-color: #4f7cff;
            color: white;
            border: none;
            border-radius: 8px;
            padding: 8px 14px;
            font-weight: bold;
        }

        QPushButton:hover {
            background-color: #3f6df0;
        }

        QPushButton:pressed {
            background-color: #345ed1;
        }

        QLineEdit, QTextEdit, QComboBox {
            min-height: 32px;
            background: white;
            border: 1px solid #d0d7de;
            border-radius: 8px;
            padding: 6px;
        }

        QTableWidget {
            selection-background-color: #dbeafe;
            selection-color: black;
            background: white;
            border: 1px solid #d0d7de;
            border-radius: 10px;
            gridline-color: #e5e7eb;
        }

        QHeaderView::section {
            background-color: #e9eef5;
            padding: 8px;
            border: none;
            font-weight: bold;
        }

        QListWidget {
            background: transparent;
            background: white;
            border: 1px solid #d0d7de;
            border-radius: 10px;
            padding: 6px;
        }

        QLabel {
            font-weight: bold;
        }

        QSplitter::handle {
            background: #d0d7de;
            width: 2px;
        }
    """)

    window.show()
    app.exec()
