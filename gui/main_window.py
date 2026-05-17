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

    # Signals for cross-thread communication (Qt thread-safety)
    _progress_update = Signal(int, str)
    _status_update = Signal(str)
    _download_progress = Signal(int, str)
    _analysis_complete = Signal(dict)
    _processing_complete = Signal(bool, str)

    def __init__(self):
        super().__init__()
        self.setWindowTitle("视频提取 - 监控视频处理工具")

        # Connect signals to slots for thread-safe updates
        self._progress_update.connect(self._on_progress_update)
        self._status_update.connect(self._on_status_update)
        self._download_progress.connect(self._on_download_progress)
        self._analysis_complete.connect(self._on_analysis_complete)
        self._processing_complete.connect(self._on_processing_complete)
        self.setMinimumSize(800, 600)

        self.ffmpeg_manager = FfmpegManager()
        self.analyzer = Analyzer(self.ffmpeg_manager)
        self.processor = Processor(self.ffmpeg_manager)

        self.video_info = None
        self.thumbnail_paths = []
        self.selected_streams = []
        self.processing = False
        self._selected_single_stream = 0

        self._init_ui()
        self.side_by_side_radio.toggled.connect(self._on_mode_changed)
        self.single_radio.toggled.connect(self._on_mode_changed)
        self.split_radio.toggled.connect(self._on_mode_changed)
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

        mode_row = QHBoxLayout()
        mode_label = QLabel("输出模式:")
        mode_row.addWidget(mode_label)
        self.mode_group = QButtonGroup(self)
        self.side_by_side_radio = QRadioButton("左右并排")
        self.side_by_side_radio.setChecked(True)
        self.stacked_radio = QRadioButton("上下并排")
        self.single_radio = QRadioButton("单独画面")
        self.split_radio = QRadioButton("分拆输出")
        self.mode_group.addButton(self.side_by_side_radio)
        self.mode_group.addButton(self.stacked_radio)
        self.mode_group.addButton(self.single_radio)
        self.mode_group.addButton(self.split_radio)
        mode_row.addWidget(self.side_by_side_radio)
        mode_row.addWidget(self.stacked_radio)
        mode_row.addWidget(self.single_radio)
        mode_row.addWidget(self.split_radio)
        mode_row.addStretch()
        options_layout.addLayout(mode_row)

        # Single stream selection indicator
        self.single_select_label = QLabel("请点击选择要输出的画面")
        self.single_select_label.setStyleSheet("color: #4a9eff; font-weight: bold;")
        self.single_select_label.setVisible(False)
        options_layout.addWidget(self.single_select_label)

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
                    progress_callback=lambda pct, msg: self._download_progress.emit(
                        pct, msg)
                )
                self._download_progress.emit(100, "完成")
                if self.ffmpeg_manager.is_available():
                    self._status_update.emit("ffmpeg 下载完成！")
                    self._update_process_button()
            except Exception as e:
                self._status_update.emit(f"下载 ffmpeg 失败: {e}")

        threading.Thread(target=download_thread, daemon=True).start()

    def _get_mode(self):
        if self.single_radio.isChecked():
            return "single"
        elif self.split_radio.isChecked():
            return "split"
        elif self.stacked_radio.isChecked():
            return "stacked"
        else:
            return "side_by_side"

    def _on_mode_changed(self):
        """Update preview selectability and output path when mode changes."""
        mode = self._get_mode()
        is_single = (mode == "single")

        self.preview1.set_selectable(is_single)
        self.preview2.set_selectable(is_single)
        self.single_select_label.setVisible(is_single)

        # Reset selection highlights
        self.preview1.set_selected(False)
        self.preview2.set_selected(False)
        self._selected_single_stream = 0

        # Update output path
        if self.video_info:
            self._update_output_path()

    def _update_output_path(self):
        """Update output path based on current mode."""
        input_path = self.file_path_edit.text()
        if not input_path:
            return
        mode = self._get_mode()
        output_path = Processor.get_default_output_path(
            input_path, mode, self._selected_single_stream)
        self.output_path_edit.setText(output_path)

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
        self.browse_btn.setEnabled(False)

        default_output = Processor.get_default_output_path(file_path)
        self.output_path_edit.setText(default_output)

        self.progress_widget.set_status("正在分析视频文件...")

        def analyze_thread():
            try:
                result = {"file_path": file_path}
                self.video_info = self.analyzer.analyze_file(file_path)

                content_streams = [s for s in self.video_info.video_streams if s.has_frames]
                if len(content_streams) >= 2:
                    self.selected_streams = [content_streams[0].index, content_streams[1].index]
                elif len(content_streams) == 1:
                    self.selected_streams = [content_streams[0].index]
                    result["warning"] = "只检测到 1 个有效视频流。此工具主要用于合并 2 个画面。"
                else:
                    result["error"] = "未检测到有效的视频流。"
                    self._analysis_complete.emit(result)
                    return

                if self.selected_streams:
                    self.thumbnail_paths = self.analyzer.extract_thumbnails(
                        file_path,
                        self.selected_streams[:2],
                        os.path.join(os.path.dirname(file_path), ".video_extract_thumbs"),
                    )

                result["success"] = True
                self._analysis_complete.emit(result)
            except Exception as e:
                self._analysis_complete.emit({"error": str(e)})

        threading.Thread(target=analyze_thread, daemon=True).start()

    def _on_analysis_complete(self, result):
        """Slot: handle analysis result on the main thread."""
        if "error" in result:
            self.progress_widget.set_status(f"分析失败: {result['error']}")
            QMessageBox.critical(self, "错误", f"分析视频文件失败:\n{result['error']}")
            self.browse_btn.setEnabled(True)
            return

        if "warning" in result:
            QMessageBox.warning(self, "警告", result["warning"])

        if result.get("success"):
            if len(self.selected_streams) >= 2:
                s1 = next(s for s in self.video_info.video_streams if s.index == self.selected_streams[0])
                s2 = next(s for s in self.video_info.video_streams if s.index == self.selected_streams[1])
                self.preview1.set_info(s1, self.thumbnail_paths[0] if len(self.thumbnail_paths) > 0 else "")
                self.preview2.set_info(s2, self.thumbnail_paths[1] if len(self.thumbnail_paths) > 1 else "")

                def on_preview1_click():
                    self.preview1.set_selected(True)
                    self.preview2.set_selected(False)
                    self._selected_single_stream = 0
                    self._update_output_path()

                def on_preview2_click():
                    self.preview1.set_selected(False)
                    self.preview2.set_selected(True)
                    self._selected_single_stream = 1
                    self._update_output_path()

                self.preview1.set_click_callback(on_preview1_click)
                self.preview2.set_click_callback(on_preview2_click)

            self.stream_group.setEnabled(True)
            self._update_process_button()

            fmt = self.video_info.container_format
            n_video = len(self.video_info.video_streams)
            n_audio = len(self.video_info.audio_streams)

            # Build audio duration info
            audio_info = ""
            for a in self.video_info.audio_streams:
                if a.duration > 0:
                    from gui.preview_widget import PreviewWidget
                    audio_info += f" 音频{a.index}({a.codec} {PreviewWidget._format_duration(a.duration)})"

            self.progress_widget.set_status(
                f"分析完成 - 格式: {fmt}, 视频流: {n_video}, 音频流: {n_audio}{audio_info}"
            )

        self.browse_btn.setEnabled(True)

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
        mode = self._get_mode()
        if mode == "single":
            can_process = (
                self.ffmpeg_manager.is_available()
                and self.video_info is not None
                and len(self.selected_streams) >= 1
                and not self.processing
            )
        else:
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

        mode = self._get_mode()
        config = ProcessConfig(
            mode=mode,
            single_stream_idx=self._selected_single_stream,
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
                    progress_callback=lambda pct, msg: self._progress_update.emit(
                        pct, msg),
                )
                self._processing_complete.emit(success, output_path)
            except Exception as e:
                self._processing_complete.emit(False, str(e))

        threading.Thread(target=process_thread, daemon=True).start()

    def _on_processing_complete(self, success, output_path):
        if success:
            self.progress_widget.finish_progress()
            mode = self._get_mode()
            if mode == "split":
                base = Processor.get_default_output_path(
                    self.file_path_edit.text(), "split")
                msg = f"视频已分拆为两个文件！\n\n画面1: {base}_1.mp4\n画面2: {base}_2.mp4\n\n是否打开输出文件夹？"
            else:
                msg = f"视频已成功处理！\n输出: {output_path}\n\n是否打开输出文件夹？"
            reply = QMessageBox.question(
                self,
                "处理完成",
                msg,
                QMessageBox.Yes | QMessageBox.No,
            )
            if reply == QMessageBox.Yes:
                os.startfile(os.path.dirname(os.path.abspath(output_path)))
        else:
            if output_path:
                QMessageBox.critical(self, "错误", output_path)
            self.progress_widget.set_status("处理失败")
        self.processing = False
        self._update_process_button()

    def _on_progress_update(self, pct, msg):
        self.progress_widget.update_progress(pct, msg)

    def _on_status_update(self, msg):
        if "ffmpeg 下载完成" in msg:
            QMessageBox.information(self, "成功", msg)
        elif "下载 ffmpeg 失败" in msg:
            QMessageBox.critical(self, "错误", msg)

    def _on_download_progress(self, pct, msg):
        pass  # Progress dialog updates handled by download thread polling

    def _on_cancel(self):
        self.processor.cancel()
        self.progress_widget.set_status("已取消")
        self.processing = False
        self._update_process_button()
