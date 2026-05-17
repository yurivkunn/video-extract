# gui/preview_widget.py
import os
from PySide6.QtWidgets import QVBoxLayout, QLabel, QGroupBox
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap, QFont


class PreviewWidget(QGroupBox):
    """Widget to display a video stream preview thumbnail and metadata."""

    clicked = Signal()

    def __init__(self, title="画面", parent=None):
        super().__init__(title, parent)
        self._is_selectable = False
        self._is_selected = False
        self._click_callback = None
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
        if thumbnail_path and os.path.isfile(thumbnail_path):
            pixmap = QPixmap(thumbnail_path)
            if not pixmap.isNull():
                scaled = pixmap.scaled(
                    320, 180,
                    Qt.KeepAspectRatio,
                    Qt.SmoothTransformation,
                )
                self.thumbnail_label.setPixmap(scaled)
            else:
                self.thumbnail_label.setText("无法加载预览")
        else:
            self.thumbnail_label.setText("无预览")

        parts = []
        if stream_info.width and stream_info.height:
            parts.append(f"{stream_info.codec.upper()} | {stream_info.width}x{stream_info.height}")
        else:
            parts.append(f"流 #{stream_info.index} | {stream_info.codec.upper()}")

        if stream_info.duration > 0:
            parts.append(f"时长: {self._format_duration(stream_info.duration)}")

        self.info_label.setText(" | ".join(parts))

    def clear_info(self):
        self.thumbnail_label.setText("等待分析...")
        self.thumbnail_label.setPixmap(QPixmap())
        self.info_label.setText("")

    def set_selectable(self, selectable):
        self._is_selectable = selectable
        cursor = Qt.PointingHandCursor if selectable else Qt.ArrowCursor
        self.thumbnail_label.setCursor(cursor)
        if not selectable:
            self._is_selected = False
            self._update_style()

    def set_selected(self, selected):
        self._is_selected = selected
        self._update_style()

    def _update_style(self):
        if self._is_selected:
            self.thumbnail_label.setStyleSheet(
                "QLabel { background-color: #1a1a1a; color: #4a9eff; "
                "border: 3px solid #4a9eff; border-radius: 8px; font-size: 14px; }"
            )
        elif self._is_selectable:
            self.thumbnail_label.setStyleSheet(
                "QLabel { background-color: #1a1a1a; color: #aaa; "
                "border: 3px dashed #666; border-radius: 8px; font-size: 14px; }"
            )
        else:
            self.thumbnail_label.setStyleSheet(
                "QLabel { background-color: #1a1a1a; color: #666; "
                "border: 2px dashed #444; border-radius: 8px; font-size: 14px; }"
            )

    def set_click_callback(self, callback):
        self._click_callback = callback
        self.thumbnail_label.mousePressEvent = self._on_click

    @staticmethod
    def _format_duration(seconds):
        if seconds < 60:
            return f"{int(seconds)}秒"
        elif seconds < 3600:
            m, s = divmod(int(seconds), 60)
            return f"{m}分{s}秒"
        else:
            h, r = divmod(int(seconds), 3600)
            m, s = divmod(r, 60)
            return f"{h}时{m}分{s}秒"

    def _on_click(self, event):
        if self._is_selectable and self._click_callback:
            self._click_callback()
