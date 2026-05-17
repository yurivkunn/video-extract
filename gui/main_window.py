# gui/main_window.py
import os
import threading
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QLineEdit, QFileDialog,
    QRadioButton, QButtonGroup, QCheckBox, QGroupBox,
    QMessageBox, QApplication,
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap, QFont

from ffmpeg_manager import FfmpegManager
from analyzer import Analyzer
from processor import Processor, ProcessConfig
from gui.preview_widget import PreviewWidget
from gui.progress_widget import ProgressWidget


class MainWindow(QMainWindow):
    """Main application window for VideoExtract."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("视频提取 - 监控视频处理工具")
        self.setMinimumSize(800, 600)

        self.ffmpeg_manager = FfmpegManager()
        self.analyzer = Analyzer(self.ffmpeg_manager)
        self.processor = Processor(self.ffmpeg_manager)

        self.video_info = None
        self.thumbnail_paths = []
        self.selected_streams = []
        self.processing = False

        self._init_ui()
        self._check_ffmpeg()

    def _init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setSpacing(12)

        # File selection
        file_group = QGroupBox("文件选择")
        file_layout = QHBoxLayout(file_group)
        self.file_path_edit = QLineEdit()
        self.file_path_edit.setPlaceholderText("选择监控视频文件...")
        self.file_path_edit.setReadOnly(True)
        file_layout.addWidget(self.file_path_edit, 1)
        self.browse_btn = QPushButton("浏览...")
        self.browse_btn.clicked.connect(self._on_browse)
        file_layout.addWidget(self.browse_btn)
        layout.addWidget(file_group)

        # Stream info and preview
        self.stream_group = QGroupBox("视频流信息")
        stream_layout = QHBoxLayout(self.stream_group)
        self.preview1 = PreviewWidget("画面 1")
        self.preview2 = PreviewWidget("画面 2")
        stream_layout.addWidget(self.preview1)
        stream_layout.addWidget(self.preview2)
        self.stream_group.setEnabled(False)
        layout.addWidget(self.stream_group)

        # Options
        options_group = QGroupBox("输出选项")
        options_layout = QVBoxLayout(options_group)

        layout_row = QHBoxLayout()
        layout_label = QLabel("画面布局:")
        layout_row.addWidget(layout_label)
        self.layout_group = QButtonGroup(self)
        self.side_by_side_radio = QRadioButton("左右并排")
        self.side_by_side_radio.setChecked(True)
        self.stacked_radio = QRadioButton("上下并排")
        self.layout_group.addButton(self.side_by_side_radio)
        self.layout_group.addButton(self.stacked_radio)
        layout_row.addWidget(self.side_by_side_radio)
        layout_row.addWidget(self.stacked_radio)
        layout_row.addStretch()
        options_layout.addLayout(layout_row)

        codec_row = QHBoxLayout()
        codec_label = QLabel("输出编码:")
        codec_row.addWidget(codec_label)
        self.codec_group = QButtonGroup(self)
        self.h264_radio = QRadioButton("H.264 (兼容性好)")
        self.h264_radio.setChecked(True)
        self.h265_radio = QRadioButton("H.265 (体积小)")
        self.codec_group.addButton(self.h264_radio)
        self.codec_group.addButton(self.h265_radio)
        codec_row.addWidget(self.h264_radio)
        codec_row.addWidget(self.h265_radio)
        codec_row.addStretch()
        options_layout.addLayout(codec_row)

        check_row = QHBoxLayout()
        self.quality_check = QCheckBox("保持原始画质 (CRF 18)")
        self.quality_check.setChecked(True)
        self.audio_check = QCheckBox("保留音频")
        self.audio_check.setChecked(True)
        check_row.addWidget(self.quality_check)
        check_row.addWidget(self.audio_check)
        check_row.addStretch()
        options_layout.addLayout(check_row)

        output_row = QHBoxLayout()
        output_label = QLabel("输出路径:")
        self.output_path_edit = QLineEdit()
        self.output_path_edit.setReadOnly(True)
        output_row.addWidget(output_label)
        output_row.addWidget(self.output_path_edit, 1)
        self.output_browse_btn = QPushButton("浏览...")
        self.output_browse_btn.clicked.connect(self._on_output_browse)
        output_row.addWidget(self.output_browse_btn)
        options_layout.addLayout(output_row)

        layout.addWidget(options_group)

        # Progress
        self.progress_widget = ProgressWidget()
        self.progress_widget.cancel_requested.connect(self._on_cancel)
        layout.addWidget(self.progress_widget)

        # Process button
        self.process_btn = QPushButton("开始处理")
        self.process_btn.setFixedHeight(40)
        font = QFont()
        font.setPointSize(12)
        font.setBold(True)
        self.process_btn.setFont(font)
        self.process_btn.clicked.connect(self._on_process)
        self.process_btn.setEnabled(False)
        layout.addWidget(self.process_btn)

    def _check_ffmpeg(self):
        if not self.ffmpeg_manager.is_available():
            reply = QMessageBox.question(
                self,
                "需要 ffmpeg",
                "此工具需要 ffmpeg 才能运行。\n\n是否下载 ffmpeg？（约 80MB）",
                QMessageBox.Yes | QMessageBox.No,
            )
            if reply == QMessageBox.Yes:
                self._download_ffmpeg()
            else:
                QMessageBox.warning(self, "警告", "没有 ffmpeg，此工具无法处理视频。")
                self.process_btn.setEnabled(False)

    def _download_ffmpeg(self):
        from PySide6.QtWidgets import QProgressDialog
        progress = QProgressDialog("正在下载 ffmpeg...", "取消", 0, 100, self)
        progress.setWindowModality(Qt.WindowModal)
        progress.setMinimumDuration(0)

        def download_thread():
            try:
                self.ffmpeg_manager.download_ffmpeg(
                    progress_callback=lambda pct, msg: (
                        progress.setValue(pct),
                        progress.setLabelText(msg)
                    )
                )
                progress.setValue(100)
                if self.ffmpeg_manager.is_available():
                    QMessageBox.information(self, "成功", "ffmpeg 下载完成！")
                    self._update_process_button()
            except Exception as e:
                QMessageBox.critical(self, "错误", f"下载 ffmpeg 失败: {e}")

        threading.Thread(target=download_thread, daemon=True).start()

    def _on_browse(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "选择监控视频文件",
            "",
            "视频文件 (*.mp4 *.ps *.ts *.mkv *.avi);;所有文件 (*)",
        )
        if file_path:
            self._load_file(file_path)

    def _load_file(self, file_path):
        self.file_path_edit.setText(file_path)
        self.stream_group.setEnabled(False)
        self.process_btn.setEnabled(False)

        default_output = Processor.get_default_output_path(file_path)
        self.output_path_edit.setText(default_output)

        self.progress_widget.set_status("正在分析视频文件...")

        def analyze_thread():
            try:
                self.video_info = self.analyzer.analyze_file(file_path)

                content_streams = [s for s in self.video_info.video_streams if s.has_frames]
                if len(content_streams) >= 2:
                    self.selected_streams = [content_streams[0].index, content_streams[1].index]
                elif len(content_streams) == 1:
                    self.selected_streams = [content_streams[0].index]
                    QMessageBox.warning(
                        self, "警告",
                        "只检测到 1 个有效视频流。此工具主要用于合并 2 个画面。"
                    )
                else:
                    QMessageBox.critical(self, "错误", "未检测到有效的视频流。")
                    return

                if self.selected_streams:
                    self.thumbnail_paths = self.analyzer.extract_thumbnails(
                        file_path,
                        self.selected_streams[:2],
                        os.path.join(os.path.dirname(file_path), ".video_extract_thumbs"),
                    )

                QApplication.processEvents()

                if len(self.selected_streams) >= 2:
                    s1 = next(s for s in self.video_info.video_streams if s.index == self.selected_streams[0])
                    s2 = next(s for s in self.video_info.video_streams if s.index == self.selected_streams[1])
                    self.preview1.set_info(s1, self.thumbnail_paths[0] if len(self.thumbnail_paths) > 0 else "")
                    self.preview2.set_info(s2, self.thumbnail_paths[1] if len(self.thumbnail_paths) > 1 else "")

                self.stream_group.setEnabled(True)
                self._update_process_button()

                fmt = self.video_info.container_format
                n_video = len(self.video_info.video_streams)
                n_audio = len(self.video_info.audio_streams)
                self.progress_widget.set_status(
                    f"分析完成 - 格式: {fmt}, 视频流: {n_video}, 音频流: {n_audio}"
                )

            except Exception as e:
                self.progress_widget.set_status(f"分析失败: {e}")
                QMessageBox.critical(self, "错误", f"分析视频文件失败:\n{e}")

        threading.Thread(target=analyze_thread, daemon=True).start()

    def _on_output_browse(self):
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "选择输出文件路径",
            self.output_path_edit.text(),
            "MP4 文件 (*.mp4);;所有文件 (*)",
        )
        if file_path:
            if not file_path.endswith(".mp4"):
                file_path += ".mp4"
            self.output_path_edit.setText(file_path)

    def _update_process_button(self):
        can_process = (
            self.ffmpeg_manager.is_available()
            and self.video_info is not None
            and len(self.selected_streams) >= 2
            and not self.processing
        )
        self.process_btn.setEnabled(can_process)

    def _on_process(self):
        if self.processing or not self.video_info:
            return

        input_path = self.file_path_edit.text()
        output_path = self.output_path_edit.text()

        if not output_path:
            QMessageBox.warning(self, "警告", "请选择输出路径。")
            return

        output_dir = os.path.dirname(output_path)
        if output_dir and not os.path.isdir(output_dir):
            os.makedirs(output_dir, exist_ok=True)

        config = ProcessConfig(
            layout="side_by_side" if self.side_by_side_radio.isChecked() else "stacked",
            output_codec="h264" if self.h264_radio.isChecked() else "h265",
            quality=18 if self.quality_check.isChecked() else 28,
            include_audio=self.audio_check.isChecked(),
        )

        self.processing = True
        self.process_btn.setEnabled(False)
        self.progress_widget.start_progress()

        def process_thread():
            try:
                success = self.processor.process_video(
                    input_path=input_path,
                    stream1_idx=self.selected_streams[0],
                    stream2_idx=self.selected_streams[1],
                    output_path=output_path,
                    config=config,
                    progress_callback=self.progress_widget.update_progress,
                )

                if success:
                    self.progress_widget.finish_progress()
                    reply = QMessageBox.question(
                        self,
                        "处理完成",
                        f"视频已成功处理！\n输出: {output_path}\n\n是否打开输出文件夹？",
                        QMessageBox.Yes | QMessageBox.No,
                    )
                    if reply == QMessageBox.Yes:
                        os.startfile(os.path.dirname(output_path))
                else:
                    self.progress_widget.set_status("处理失败")

            except Exception as e:
                self.progress_widget.set_status(f"处理出错: {e}")
                QMessageBox.critical(self, "错误", f"处理视频时出错:\n{e}")

            finally:
                self.processing = False
                self._update_process_button()

        threading.Thread(target=process_thread, daemon=True).start()

    def _on_cancel(self):
        self.processing = False
        self.progress_widget.set_status("已取消")
        self._update_process_button()
