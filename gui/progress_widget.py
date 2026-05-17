# gui/progress_widget.py
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout,
    QProgressBar, QLabel, QPushButton,
)
from PySide6.QtCore import Signal, Qt


class ProgressWidget(QWidget):
    """Widget to display processing progress with cancel button."""

    cancel_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)

        self.status_label = QLabel("就绪")
        self.status_label.setAlignment(Qt.AlignLeft)
        layout.addWidget(self.status_label)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(True)
        layout.addWidget(self.progress_bar)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        self.cancel_btn = QPushButton("取消")
        self.cancel_btn.clicked.connect(self._on_cancel)
        self.cancel_btn.setEnabled(False)
        btn_row.addWidget(self.cancel_btn)
        layout.addLayout(btn_row)

    def start_progress(self):
        """Enable cancel button and reset progress."""
        self.cancel_btn.setEnabled(True)
        self.progress_bar.setValue(0)
        self.status_label.setText("正在处理...")

    def update_progress(self, percent, message=""):
        """Update progress bar and status."""
        self.progress_bar.setValue(percent)
        if message:
            self.status_label.setText(message)

    def finish_progress(self):
        """Mark progress as complete."""
        self.progress_bar.setValue(100)
        self.status_label.setText("处理完成！")
        self.cancel_btn.setEnabled(False)

    def set_status(self, text):
        """Set the status label text."""
        self.status_label.setText(text)

    def _on_cancel(self):
        """Handle cancel button click."""
        self.cancel_requested.emit()
        self.cancel_btn.setEnabled(False)
