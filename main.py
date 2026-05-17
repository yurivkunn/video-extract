# main.py
import sys
import os

# Add project root to Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt
from gui.main_window import MainWindow


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("视频提取")

    # Dark theme stylesheet
    app.setStyleSheet("""
        QMainWindow {
            background-color: #2b2b2b;
        }
        QGroupBox {
            color: #ddd;
            border: 1px solid #555;
            border-radius: 6px;
            margin-top: 12px;
            padding-top: 16px;
            font-weight: bold;
        }
        QGroupBox::title {
            subcontrol-origin: margin;
            left: 12px;
            padding: 0 6px;
        }
        QLabel {
            color: #ccc;
        }
        QLineEdit {
            background-color: #3c3c3c;
            color: #eee;
            border: 1px solid #555;
            border-radius: 4px;
            padding: 6px;
        }
        QLineEdit:read-only {
            background-color: #333;
        }
        QPushButton {
            background-color: #4a9eff;
            color: white;
            border: none;
            border-radius: 4px;
            padding: 8px 16px;
            font-weight: bold;
        }
        QPushButton:hover {
            background-color: #5aafff;
        }
        QPushButton:pressed {
            background-color: #3a8eef;
        }
        QPushButton:disabled {
            background-color: #555;
            color: #888;
        }
        QRadioButton, QCheckBox {
            color: #ccc;
        }
        QRadioButton::indicator, QCheckBox::indicator {
            width: 16px;
            height: 16px;
        }
        QProgressBar {
            border: 1px solid #555;
            border-radius: 4px;
            text-align: center;
            color: white;
            background-color: #3c3c3c;
        }
        QProgressBar::chunk {
            background-color: #4a9eff;
            border-radius: 3px;
        }
        QMessageBox {
            background-color: #2b2b2b;
        }
    """)

    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
