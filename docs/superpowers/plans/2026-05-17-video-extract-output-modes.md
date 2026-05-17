# Output Modes Enhancement Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add 2 new output modes (single stream, split files) alongside existing merge modes, with selectable preview for single-stream selection.

**Architecture:** Extend `ProcessConfig` with `mode` and `single_stream_idx` fields. Branch `build_command` by mode. Update GUI to replace 2 layout radio buttons with 4 mode radio buttons. Preview widgets become clickable in single mode for stream selection.

**Tech Stack:** Python 3.12, PySide6, ffmpeg

---

## File Structure

```
Modify: processor.py          — ProcessConfig + mode, build_command branches, process_video split mode, get_default_output_path by mode
Modify: gui/main_window.py    — 4 mode radio buttons, mode-aware processing, output path logic
Modify: gui/preview_widget.py — clickable selection state for single stream mode
Modify: tests/test_processor.py — new mode tests
```

---

### Task 1: Extend ProcessConfig and build_command for new modes

**Files:**
- Modify: `processor.py:7-13` (ProcessConfig), `processor.py:33-77` (build_command)
- Modify: `tests/test_processor.py` (add new tests, update existing)

- [ ] **Step 1: Add failing tests for new modes**

Add to `tests/test_processor.py` after existing tests (keep all existing tests, add new ones):

```python
def test_build_command_single_stream():
    """build_command creates correct ffmpeg args for single stream output."""
    processor = Processor(ffmpeg_manager=MagicMock())
    processor.ffmpeg_manager.check_ffmpeg.return_value = "/usr/bin/ffmpeg"

    config = ProcessConfig(mode="single", single_stream_idx=0, output_codec="h264",
                           quality=18, include_audio=True)
    cmd = processor.build_command(
        input_path="/input/video.mp4",
        stream1_idx=0,
        stream2_idx=1,
        output_path="/output/result.mp4",
        config=config,
    )

    assert "-filter_complex" not in " ".join(cmd)
    assert "-map" in cmd
    # Should map video stream 0 and audio
    assert any(a == "0:v:0" for a in cmd)


def test_build_command_split():
    """build_command with split mode builds two commands."""
    processor = Processor(ffmpeg_manager=MagicMock())
    processor.ffmpeg_manager.check_ffmpeg.return_value = "/usr/bin/ffmpeg"

    config = ProcessConfig(mode="split", output_codec="h264", quality=18, include_audio=True)
    commands = processor.build_command(
        input_path="/input/video.mp4",
        stream1_idx=0,
        stream2_idx=1,
        output_path="/output/result.mp4",
        config=config,
    )

    assert isinstance(commands, list)
    assert len(commands) == 2
    # First command maps stream 0
    assert any(a == "0:v:0" for a in commands[0])
    # Second command maps stream 1
    assert any(a == "0:v:1" for a in commands[1])
    # Output paths should have _1 and _2 suffixes
    assert any("_1.mp4" in a for a in commands[0])
    assert any("_2.mp4" in a for a in commands[1])


def test_process_config_new_defaults():
    """ProcessConfig has new mode and single_stream_idx fields."""
    config = ProcessConfig()
    assert config.mode == "side_by_side"
    assert config.single_stream_idx == 0


def test_get_default_output_path_by_mode():
    """get_default_output_path respects mode parameter."""
    input_path = r"C:\Videos\joa00088.mp4"
    assert Processor.get_default_output_path(input_path, "side_by_side") == r"C:\Videos\joa00088_合并.mp4"
    assert Processor.get_default_output_path(input_path, "stacked") == r"C:\Videos\joa00088_合并.mp4"
    assert Processor.get_default_output_path(input_path, "single", 0) == r"C:\Videos\joa00088_画面1.mp4"
    assert Processor.get_default_output_path(input_path, "single", 1) == r"C:\Videos\joa00088_画面2.mp4"
    assert Processor.get_default_output_path(input_path, "split") == r"C:\Videos\joa00088"
```

Run: `cd "C:/Develop/视频提取" && "/c/Users/36068/AppData/Local/Programs/Python/Python312/python.exe" -m pytest tests/test_processor.py::test_build_command_single_stream tests/test_processor.py::test_build_command_split tests/test_processor.py::test_process_config_new_defaults tests/test_processor.py::test_get_default_output_path_by_mode -v`
Expected: 4 FAIL (new assertion failures)

- [ ] **Step 2: Update ProcessConfig dataclass**

Replace `processor.py:7-13`:

```python
@dataclass
class ProcessConfig:
    """Configuration for video processing."""
    mode: str = "side_by_side"       # "side_by_side" | "stacked" | "single" | "split"
    single_stream_idx: int = 0       # which stream to export in single mode
    output_codec: str = "h264"
    quality: int = 18
    include_audio: bool = True
```

- [ ] **Step 3: Update build_command to branch by mode**

Replace `processor.py:33-77` (the entire `build_command` method):

```python
    def build_command(self, input_path, stream1_idx, stream2_idx, output_path, config):
        ffmpeg_path = self.ffmpeg_manager.check_ffmpeg()
        if not ffmpeg_path:
            raise RuntimeError("ffmpeg not available. Please install ffmpeg.")

        if config.output_codec == "h265":
            video_codec = "libx265"
        else:
            video_codec = "libx264"

        if config.mode == "single":
            return self._build_single_cmd(ffmpeg_path, input_path, config.single_stream_idx,
                                          output_path, config, video_codec)
        elif config.mode == "split":
            base, ext = os.path.splitext(output_path)
            out1 = f"{base}_1{ext}"
            out2 = f"{base}_2{ext}"
            cmd1 = self._build_single_cmd(ffmpeg_path, input_path, stream1_idx,
                                          out1, config, video_codec)
            cmd2 = self._build_single_cmd(ffmpeg_path, input_path, stream2_idx,
                                          out2, config, video_codec)
            return [cmd1, cmd2]

        # side_by_side or stacked (merge modes)
        if config.mode == "stacked":
            stack_filter = "vstack=inputs=2"
        else:
            stack_filter = "hstack=inputs=2"

        filter_complex = (
            f"[0:v:{stream1_idx}]scale=iw:ih[left];"
            f"[0:v:{stream2_idx}]scale=iw:ih[right];"
            f"[left][right]{stack_filter}[v]"
        )

        cmd = [
            ffmpeg_path,
            "-v", "error",
            "-progress", "pipe:1",
            "-fflags", "+genpts+igndts",
            "-err_detect", "ignore_err",
            "-i", input_path,
            "-filter_complex", filter_complex,
            "-map", "[v]",
        ]

        if config.include_audio:
            cmd.extend(["-map", "0:a:0?", "-c:a", "aac"])

        cmd.extend([
            "-c:v", video_codec,
            "-crf", str(config.quality),
            "-pix_fmt", "yuv420p",
            "-movflags", "+faststart",
            "-y",
            output_path,
        ])

        return cmd

    def _build_single_cmd(self, ffmpeg_path, input_path, stream_idx, output_path, config, video_codec):
        """Build a ffmpeg command to extract a single video stream."""
        cmd = [
            ffmpeg_path,
            "-v", "error",
            "-progress", "pipe:1",
            "-fflags", "+genpts+igndts",
            "-err_detect", "ignore_err",
            "-i", input_path,
            "-map", f"0:v:{stream_idx}",
        ]

        if config.include_audio:
            cmd.extend(["-map", "0:a:0?", "-c:a", "aac"])

        cmd.extend([
            "-c:v", video_codec,
            "-crf", str(config.quality),
            "-pix_fmt", "yuv420p",
            "-movflags", "+faststart",
            "-y",
            output_path,
        ])

        return cmd
```

- [ ] **Step 4: Update existing test that checks config.layout**

The existing test `test_process_config_defaults` checks `config.layout`, but we've changed the field to `mode`. Update the test:

```python
def test_process_config_defaults():
    """ProcessConfig has correct default values."""
    config = ProcessConfig()
    assert config.mode == "side_by_side"
    assert config.single_stream_idx == 0
    assert config.output_codec == "h264"
    assert config.quality == 18
    assert config.include_audio is True
```

- [ ] **Step 5: Run all processor tests**

Run: `cd "C:/Develop/视频提取" && "/c/Users/36068/AppData/Local/Programs/Python/Python312/python.exe" -m pytest tests/test_processor.py -v`

Existing tests `test_build_command_side_by_side` and `test_build_command_stacked` will fail because they still use `layout=` instead of `mode=`. Fix them by changing:
- `ProcessConfig(layout="side_by_side", ...)` → `ProcessConfig(mode="side_by_side", ...)`
- `ProcessConfig(layout="stacked", ...)` → `ProcessConfig(mode="stacked", ...)`

Expected after fixes: All 9 tests PASS

- [ ] **Step 6: Commit**

```bash
cd "C:/Develop/视频提取"
git add processor.py tests/test_processor.py
git commit -m "feat: extend ProcessConfig and build_command for single and split modes"
```

---

### Task 2: Update process_video and get_default_output_path

**Files:**
- Modify: `processor.py:99-165` (process_video), `processor.py:162-165` (get_default_output_path)

- [ ] **Step 1: Update get_default_output_path to support modes**

Replace `processor.py` static method:

```python
    @staticmethod
    def get_default_output_path(input_path, mode="side_by_side", single_idx=0):
        base, ext = os.path.splitext(input_path)
        if mode == "single":
            num = single_idx + 1 if single_idx >= 0 else 1
            return f"{base}_画面{num}{ext}"
        elif mode == "split":
            return base  # Base only, _1/_2 added in build_command
        else:
            return f"{base}_合并{ext}"
```

- [ ] **Step 2: Update process_video for split mode**

Replace `processor.py:99-160` (the `process_video` method):

```python
    def process_video(self, input_path, stream1_idx, stream2_idx, output_path, config,
                      progress_callback=None):
        ffmpeg_path = self.ffmpeg_manager.check_ffmpeg()
        if not ffmpeg_path:
            raise RuntimeError("ffmpeg not available. Please install ffmpeg.")

        cmds = self.build_command(input_path, stream1_idx, stream2_idx, output_path, config)

        if config.mode == "split":
            # Two separate ffmpeg runs
            all_ok = True
            for i, cmd in enumerate(cmds):
                if self._cancel_flag:
                    break
                if progress_callback:
                    progress_callback(0, f"正在处理 画面{stream1_idx + i + 1} ({i+1}/2)...")

                ok = self._run_ffmpeg(cmd, output_path, progress_callback,
                                      base_percent=i*50, percent_range=50)
                if not ok:
                    all_ok = False

            if progress_callback and all_ok:
                progress_callback(100, "处理完成")
            return all_ok
        else:
            return self._run_ffmpeg(cmds, output_path, progress_callback)

    def _run_ffmpeg(self, cmd, output_path, progress_callback,
                    base_percent=0, percent_range=100):
        total_duration = self._get_duration(output_path)  # approximate
        if total_duration <= 0:
            # Use input duration via the cmd; approximate from output path
            total_duration = 1.0

        self._cancel_flag = False
        self._current_process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            bufsize=1,
        )

        last_percent = 0
        try:
            for line in self._current_process.stdout:
                if self._cancel_flag:
                    self._current_process.kill()
                    break
                line = line.decode("utf-8", errors="replace").strip()
                if line.startswith("out_time_ms="):
                    try:
                        time_us = int(line.split("=")[1])
                        time_s = time_us / 1_000_000
                        raw_pct = min(int((time_s / total_duration) * 100), 99)
                        pct = base_percent + int(raw_pct * percent_range / 100)
                        if pct > last_percent and progress_callback:
                            progress_callback(pct, f"处理中... {pct}%")
                            last_percent = pct
                    except (ValueError, IndexError):
                        pass

            self._current_process.wait()

            if self._current_process.returncode != 0:
                if progress_callback:
                    progress_callback(0, "处理失败: ffmpeg 进程异常退出")
                if os.path.isfile(output_path):
                    os.remove(output_path)
                return False

            return True

        except Exception as e:
            self._current_process.kill()
            if os.path.isfile(output_path):
                os.remove(output_path)
            if progress_callback:
                progress_callback(0, f"处理出错: {str(e)}")
            return False
        finally:
            self._current_process = None
```

- [ ] **Step 3: Run all tests**

Run: `cd "C:/Develop/视频提取" && "/c/Users/36068/AppData/Local/Programs/Python/Python312/python.exe" -m pytest tests/test_processor.py -v`

Expected: All tests PASS

- [ ] **Step 4: Commit**

```bash
cd "C:/Develop/视频提取"
git add processor.py tests/test_processor.py
git commit -m "feat: add split mode processing and mode-aware output paths"
```

---

### Task 3: Update GUI for 4 mode selection

**Files:**
- Modify: `gui/main_window.py`

- [ ] **Step 1: Replace layout radio buttons with 4 mode radio buttons**

Find the section at `gui/main_window.py:86-98` (layout_row with side_by_side_radio and stacked_radio) and replace with:

```python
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
```

- [ ] **Step 2: Connect mode radio change to update preview and output path**

Add after `_init_ui` call in `__init__`:

```python
        self.side_by_side_radio.toggled.connect(self._on_mode_changed)
        self.single_radio.toggled.connect(self._on_mode_changed)
        self.split_radio.toggled.connect(self._on_mode_changed)
```

- [ ] **Step 3: Add mode-change handler and preview click connections**

Add these methods to `MainWindow`:

```python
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

    def _get_mode(self):
        if self.single_radio.isChecked():
            return "single"
        elif self.split_radio.isChecked():
            return "split"
        elif self.stacked_radio.isChecked():
            return "stacked"
        else:
            return "side_by_side"

    def _update_output_path(self):
        """Update output path based on current mode."""
        input_path = self.file_path_edit.text()
        if not input_path:
            return
        mode = self._get_mode()
        output_path = Processor.get_default_output_path(
            input_path, mode, self._selected_single_stream)
        self.output_path_edit.setText(output_path)
```

- [ ] **Step 4: Connect preview click callbacks in `_on_analysis_complete`**

Add after existing `self.preview1.set_info(...)` and `self.preview2.set_info(...)` lines at the end of `_on_analysis_complete`:

```python
                self.preview1.set_info(s1, self.thumbnail_paths[0] if len(self.thumbnail_paths) > 0 else "")
                self.preview2.set_info(s2, self.thumbnail_paths[1] if len(self.thumbnail_paths) > 1 else "")

                # Set up click callbacks for single mode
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
```

Add `self._selected_single_stream = 0` to `__init__`.

- [ ] **Step 5: Update `_on_process` for new modes**

Replace the config creation line (`gui/main_window.py:305-310`):

```python
        mode = self._get_mode()
        config = ProcessConfig(
            mode=mode,
            single_stream_idx=self._selected_single_stream,
            output_codec="h264" if self.h264_radio.isChecked() else "h265",
            quality=18 if self.quality_check.isChecked() else 28,
            include_audio=self.audio_check.isChecked(),
        )
```

- [ ] **Step 6: Update `_update_process_button` for all modes**

Replace the condition at `gui/main_window.py:281-288`:

```python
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
```

- [ ] **Step 7: Update `_on_processing_complete` for split mode**

In `_on_processing_complete`, when `success` is True and mode is "split", show both output paths:

```python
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
```

- [ ] **Step 8: Verify syntax**

Run: `cd "C:/Develop/视频提取" && "/c/Users/36068/AppData/Local/Programs/Python/Python312/python.exe" -c "import ast; ast.parse(open('gui/main_window.py', encoding='utf-8').read()); ast.parse(open('gui/preview_widget.py', encoding='utf-8').read()); print('Syntax OK')"`

Expected: Syntax OK

- [ ] **Step 9: Commit**

```bash
cd "C:/Develop/视频提取"
git add gui/main_window.py
git commit -m "feat: add 4 mode radio buttons and single-stream selection UI"
```

---

### Task 4: Make PreviewWidget clickable with selection state

**Files:**
- Modify: `gui/preview_widget.py`

- [ ] **Step 1: Add selection state and click support to PreviewWidget**

Replace `gui/preview_widget.py`:

```python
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

        if stream_info.width and stream_info.height:
            info_text = f"{stream_info.codec.upper()} | {stream_info.width}x{stream_info.height}"
        else:
            info_text = f"流 #{stream_info.index} | {stream_info.codec.upper()}"
        self.info_label.setText(info_text)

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

    def _on_click(self, event):
        if self._is_selectable and self._click_callback:
            self._click_callback()
```

- [ ] **Step 2: Verify syntax**

Run: `cd "C:/Develop/视频提取" && "/c/Users/36068/AppData/Local/Programs/Python/Python312/python.exe" -c "import ast; ast.parse(open('gui/preview_widget.py', encoding='utf-8').read()); print('Syntax OK')"`

Expected: Syntax OK

- [ ] **Step 3: Run all tests**

Run: `cd "C:/Develop/视频提取" && "/c/Users/36068/AppData/Local/Programs/Python/Python312/python.exe" -m pytest tests/ -v`

Expected: All tests PASS

- [ ] **Step 4: Commit**

```bash
cd "C:/Develop/视频提取"
git add gui/preview_widget.py
git commit -m "feat: add clickable selection state to PreviewWidget"
```

---

### Task 5: Integration test

**Files:**
- No new files

- [ ] **Step 1: Run full test suite**

Run: `cd "C:/Develop/视频提取" && "/c/Users/36068/AppData/Local/Programs/Python/Python312/python.exe" -m pytest tests/ -v`

Expected: All tests pass

- [ ] **Step 2: Test build_command for all 4 modes**

Run: `cd "C:/Develop/视频提取" && "/c/Users/36068/AppData/Local/Programs/Python/Python312/python.exe" -c "
from ffmpeg_manager import FfmpegManager
from processor import Processor, ProcessConfig
from unittest.mock import MagicMock

m = MagicMock()
m.check_ffmpeg.return_value = '/usr/bin/ffmpeg'
p = Processor(m)

# Test all 4 modes
for mode in ['side_by_side', 'stacked', 'single', 'split']:
    cfg = ProcessConfig(mode=mode, single_stream_idx=0)
    try:
        result = p.build_command('/in.mp4', 0, 1, '/out.mp4', cfg)
        if mode == 'split':
            print(f'{mode}: {len(result)} commands')
        else:
            has_filter = '-filter_complex' in ' '.join(result)
            print(f'{mode}: filter_complex={has_filter}')
    except Exception as e:
        print(f'{mode}: ERROR {e}')
"`

Expected: No errors, split returns 2 commands, merge modes have filter_complex, single doesn't

- [ ] **Step 3: Test with real video (single stream mode)**

Run a 30-second test:
```bash
cd "C:/Develop/视频提取" && ./ffmpeg/ffmpeg.exe -v error -fflags +genpts+igndts -err_detect ignore_err -t 30 -i "C:/Users/36068/Videos/record/joa00088.mp4" -map 0:v:0 -c:v libx264 -crf 18 -pix_fmt yuv420p -movflags +faststart -y "C:/Users/36068/Videos/record/joa00088_画面1_测试.mp4" 2>&1
```

Expected: File created, verify with ffprobe that it has 1 video stream at 640x360

- [ ] **Step 4: Commit any fixes**

```bash
cd "C:/Develop/视频提取"
git add -A
git commit -m "fix: integration test fixes for new output modes"
```

---

## Self-Review

- [x] **Spec coverage:** All spec requirements mapped:
  - 4 output modes → Tasks 1, 2, 3
  - User click-to-select stream → Tasks 3, 4
  - Single mode ffmpeg command → Task 1
  - Split mode ffmpeg commands → Tasks 1, 2
  - Output path per mode → Task 2
  - Preview selectability → Task 4
  - Progress for split mode → Task 2
- [x] **Placeholder scan:** No TBD/TODO found
- [x] **Type consistency:** mode field names match across all tasks (mode, single_stream_idx)
- [x] **Old tests updated:** test_process_config_defaults, test_build_command_side_by_side, test_build_command_stacked all updated from layout→mode
