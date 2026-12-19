from __future__ import annotations

import json
import re
import sqlite3
import sys
import time
from pathlib import Path

from dictionary_service import DictionaryService

try:
    from PySide6.QtCore import QAbstractNativeEventFilter, QEvent, QObject, QTimer, Qt, Signal
    from PySide6.QtGui import QAction, QColor, QGuiApplication, QKeySequence, QPalette
    from PySide6.QtWidgets import (
        QApplication, QFrame, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
        QMainWindow, QPushButton, QScrollArea, QSizePolicy, QSystemTrayIcon,
        QTextEdit, QVBoxLayout, QWidget,
    )
except ImportError as exc:  # pragma: no cover - gives a useful message on first launch
    raise SystemExit("��Ҫ�Ȱ�װ PySide6�������� python -m pip install -r requirements.txt") from exc


ROOT = Path(__file__).resolve().parent
HISTORY_DB = ROOT / "data" / "history.db"
HOTKEY_ID = 0x5A31
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
WM_HOTKEY = 0x0312


class NativeHotkeyFilter(QObject, QAbstractNativeEventFilter):
    triggered = Signal()

    def __init__(self):
        QObject.__init__(self)
        QAbstractNativeEventFilter.__init__(self)

    def nativeEventFilter(self, event_type, message):
        if sys.platform == "win32":
            import ctypes

            class MSG(ctypes.Structure):
                _fields_ = [
                    ("hwnd", ctypes.c_void_p),
                    ("message", ctypes.c_uint),
                    ("wParam", ctypes.c_size_t),
                    ("lParam", ctypes.c_ssize_t),
                    ("time", ctypes.c_uint),
                    ("pt_x", ctypes.c_long),
                    ("pt_y", ctypes.c_long),
                ]

            msg = MSG.from_address(int(message))

            if msg.message == WM_HOTKEY and msg.wParam == HOTKEY_ID:
                self.triggered.emit()
                return True, 0

        return False, 0


def register_hotkey() -> bool:
    if sys.platform != "win32":
        return False
    import ctypes
    return bool(ctypes.windll.user32.RegisterHotKey(None, HOTKEY_ID, MOD_CONTROL | MOD_SHIFT, ord("T")))


def unregister_hotkey() -> None:
    if sys.platform == "win32":
        import ctypes
        ctypes.windll.user32.UnregisterHotKey(None, HOTKEY_ID)


def copy_selected_text() -> str:
    """�ӵ�ǰ���㴰�ڸ���ѡ�������ָ��û�ԭ���ļ������ı���"""
    clipboard = QGuiApplication.clipboard()
    previous = clipboard.text()
    if sys.platform == "win32":
        import ctypes
        user32 = ctypes.windll.user32
        user32.keybd_event(0x11, 0, 0, 0)
        user32.keybd_event(0x43, 0, 0, 0)
        user32.keybd_event(0x43, 0, 2, 0)
        user32.keybd_event(0x11, 0, 2, 0)
    time.sleep(0.08)
    selected = clipboard.text().strip()
    if previous != selected:
        QTimer.singleShot(250, lambda: clipboard.setText(previous))
    return selected


class HistoryStore:
    def __init__(self, path: Path = HISTORY_DB):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path)
        self.db.execute("CREATE TABLE IF NOT EXISTS history (id INTEGER PRIMARY KEY, query TEXT, snapshot TEXT, created REAL)")
        self.db.commit()

    def add(self, query: str, result: list[dict]) -> None:
        self.db.execute("INSERT INTO history(query,snapshot,created) VALUES(?,?,?)", (query, json.dumps(result, ensure_ascii=False), time.time()))
        self.db.commit()

    def all(self):
        return self.db.execute("SELECT id,query,snapshot FROM history ORDER BY id DESC LIMIT 100").fetchall()


class SenseCard(QFrame):
    def __init__(self, sense: dict, parent=None):
        super().__init__(parent)
        self.setObjectName("SenseCard")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        heading = sense.get("pos") or "������Ϣ"
        title = QLabel(heading)
        title.setObjectName("PosLabel")
        layout.addWidget(title)
        for text in sense.get("translations", []):
            label = QLabel("? " + text)
            label.setWordWrap(True)
            label.setObjectName("MeaningLabel")
            layout.addWidget(label)
        if sense.get("domains"):
            domain = QLabel("����  " + " �� ".join(sense["domains"]))
            domain.setObjectName("DomainLabel")
            layout.addWidget(domain)


class ResultPane(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.layout = QVBoxLayout(self)
        self.layout.setAlignment(Qt.AlignTop)

    def clear(self):
        while self.layout.count():
            item = self.layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def show_results(self, query: str, results: list[dict]):
        self.clear()
        if not results:
            label = QLabel("û���ҵ�������������Գ��Դʵ�ԭ�Ρ���������Ĳ�ѯ��")
            label.setObjectName("EmptyLabel")
            self.layout.addWidget(label)
            return
        for entry in results:
            card = QFrame()
            card.setObjectName("EntryCard")
            outer = QVBoxLayout(card)
            outer.setContentsMargins(20, 18, 20, 18)
            word = QLabel(entry["word"])
            word.setObjectName("WordLabel")
            outer.addWidget(word)
            meta = " �� ".join(x for x in [entry.get("phonetic"), entry.get("direction")] if x)
            if entry.get("tags"):
                meta += "  ��  " + " / ".join(entry["tags"][:5])
            meta_label = QLabel(meta)
            meta_label.setObjectName("MetaLabel")
            outer.addWidget(meta_label)
            for sense in entry.get("primary_senses", []):
                outer.addWidget(SenseCard(sense))
            if entry.get("forms"):
                forms = "  ".join(f"{x['relation']}  {x['form']}" for x in entry["forms"])
                outer.addWidget(QLabel("����  " + forms))
            if entry.get("supplementary_senses"):
                more = QLabel("��������  " + "��".join(x["definition"] for x in entry["supplementary_senses"][:8]))
                more.setWordWrap(True)
                more.setObjectName("SupplementLabel")
                outer.addWidget(more)
            for example in entry.get("examples", [])[:3]:
                ex = QLabel(f"����  {example['sentence']}\n{example['translation']}\n��Դ  {example['source_title']}")
                ex.setWordWrap(True)
                ex.setObjectName("ExampleLabel")
                outer.addWidget(ex)
            self.layout.addWidget(card)


class TranslatorWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("WordPeek �� ����ѧϰ�ʵ�")
        self.resize(1120, 760)
        self.service = DictionaryService()
        self.history = HistoryStore()
        self._build_ui()
        self._apply_style()

    def _build_ui(self):
        root = QWidget()
        outer = QVBoxLayout(root)
        outer.setContentsMargins(22, 18, 22, 18)
        top = QHBoxLayout()
        self.query = QTextEdit()
        self.query.setPlaceholderText("���뵥�ʡ����ġ����飬�� Ctrl+Shift+T ���������������ѡ���ı�")
        self.query.setFixedHeight(52)
        self.query.setAcceptRichText(False)
        self.query.installEventFilter(self)
        top.addWidget(self.query, 1)
        button = QPushButton("��ѯ")
        button.clicked.connect(self.translate_input)
        top.addWidget(button)
        outer.addLayout(top)
        content = QHBoxLayout()
        self.results = ResultPane()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(self.results)
        content.addWidget(scroll, 1)
        side = QFrame()
        side.setObjectName("HistoryPanel")
        side_layout = QVBoxLayout(side)
        side_layout.addWidget(QLabel("������ʷ"))
        self.history_list = QListWidget()
        self.history_list.itemClicked.connect(self.restore_history)
        side_layout.addWidget(self.history_list)
        content.addWidget(side)
        outer.addLayout(content, 1)
        self.setCentralWidget(root)
        self.load_history()

    def eventFilter(self, obj, event):
        if obj is self.query and event.type() == QEvent.KeyPress and event.key() in (Qt.Key_Return, Qt.Key_Enter):
            self.translate_input()
            return True
        return super().eventFilter(obj, event)

    def translate_input(self):
        text = self.query.toPlainText().strip()
        if text:
            self.show_query(text)

    def show_query(self, text: str):
        tokens = re.findall(r"[A-Za-z]+(?:'[A-Za-z]+)?|[\u4e00-\u9fff]+", text)
        results = self.service.search(text, limit=6)
        if not results and len(tokens) > 1:
            for token in tokens[:30]:
                results.extend(self.service.search(token.strip(), limit=1))
        self.results.show_results(text, results)
        self.history.add(text, results)
        self.load_history()
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def load_history(self):
        self.history_list.clear()
        for item_id, query, snapshot in self.history.all():
            item = QListWidgetItem(query)
            item.setData(Qt.UserRole, snapshot)
            self.history_list.addItem(item)

    def restore_history(self, item):
        self.query.setPlainText(item.text())
        self.results.show_results(item.text(), json.loads(item.data(Qt.UserRole)))

    def _apply_style(self):
        self.setStyleSheet("""
        QWidget { background:#f6f7fb; color:#20242b; font-size:14px; }
        QTextEdit { background:#ffffff; border:1px solid #d9dde7; border-radius:10px; padding:10px; }
        QPushButton { background:#315efb; color:white; border:0; border-radius:9px; padding:12px 22px; font-weight:600; }
        QPushButton:hover { background:#244bd4; }
        QScrollArea { border:0; background:transparent; }
        #EntryCard { background:#ffffff; border:1px solid #e2e6ef; border-radius:14px; margin:6px; }
        #SenseCard { background:#f8faff; border-left:3px solid #6a82ed; border-radius:8px; }
        #WordLabel { font-size:27px; font-weight:700; color:#18223b; }
        #MetaLabel,#DomainLabel { color:#69738a; }
        #PosLabel { color:#315efb; font-weight:700; }
        #MeaningLabel { font-size:16px; }
        #ExampleLabel { background:#fff8e7; border-radius:8px; padding:8px; }
        #SupplementLabel { color:#687386; }
        #HistoryPanel { background:#ffffff; border:1px solid #e2e6ef; border-radius:12px; min-width:220px; max-width:260px; }
        #EmptyLabel { color:#69738a; padding:30px; }
        QListWidget { border:0; background:transparent; }
        """)


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("WordPeek")
    window = TranslatorWindow()
    tray = QSystemTrayIcon(window)
    tray.setToolTip("WordPeek ����ѧϰ�ʵ�")
    tray.show()
    hotkey_filter = NativeHotkeyFilter()
    app.installNativeEventFilter(hotkey_filter)
    hotkey_filter.triggered.connect(lambda: window.show_query(copy_selected_text()))
    registered = register_hotkey()
    window.show()
    exit_code = app.exec()
    if registered:
        unregister_hotkey()
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())

