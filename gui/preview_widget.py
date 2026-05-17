# gui/preview_widget.py
import os
from PySide6.QtWidgets import QVBoxLayout, QLabel, QGroupBox
from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap, QFont


class PreviewWidget(QGroupBox):
    """Widget to display a video stream preview thumbnail and metadata."""

    def __init__(self, title="画面", parent=None):
        super().__init__(title, parent)
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)

        self.thumbnail_label = QLabel("等待分析...")
        self.thumbnail_label.setAlignment(Qt.AlignCenter)
        self.thumbnail_label.setMinimumSize(320, 180)
        self.thumbnail_label.setStyleSheet(
            "QLabel { background-color: #1a1a1a; color: #666; "
            "border: 2px dashed #444; border-radius: 8px; font-size: 14px; }"
        )
        layout.addWidget(self.thumbnail_label)

        self.info_label = QLabel("")
        self.info_label.setAlignment(Qt.AlignCenter)
        font = QFont()
        font.setPointSize(10)
        self.info_label.setFont(font)
        self.info_label.setStyleSheet("color: #aaa;")
        layout.addWidget(self.info_label)

    def set_info(self, stream_info, thumbnail_path=""):
        """Update the preview with stream info and thumbnail.

        Args:
            stream_info: StreamInfo object with codec, resolution info.
            thumbnail_path: Path to thumbnail image file.
        """
        if thumbnail_path and os.path.isfile(thumbnail_path):
            pixmap = QPixmap(thumbnail_path)
            if not pixmap.isNull():
                scaled = pixmap.scaled(
                    self.thumbnail_label.size(),
                    Qt.KeepAspectRatio,
                    Qt.SmoothTransformation,
                )
                self.thumbnail_label.setPixmap(scaled)
            else:
                self.thumbnail_label.setText("无法加载预览")
        else:
            self.thumbnail_label.setText("无预览")

        if stream_info.width and stream_info.height:
            info_text = f"{stream_info.codec.upper()} | {stream_info.width}x{stream_info.height}"
        else:
            info_text = f"流 #{stream_info.index} | {stream_info.codec.upper()}"
        self.info_label.setText(info_text)

    def clear_info(self):
        """Reset the preview to empty state."""
        self.thumbnail_label.setText("等待分析...")
        self.thumbnail_label.setPixmap(QPixmap())
        self.info_label.setText("")
