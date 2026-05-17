# VideoExtract Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:executing-plans` to implement this plan task-by-task. It will decide whether each batch should run in parallel or serial subagent mode and will pass only task-local context to each subagent. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a PySide6 GUI desktop app that extracts two video streams from a multi-stream MPEG-PS file and composites them side-by-side into a standard H.264/MP4.

**Architecture:** PySide6 GUI calls ffmpeg/ffprobe via subprocess for analysis and processing. The app manages ffmpeg binary availability (system PATH or local download). Four modules: ffmpeg_manager (binary management), analyzer (ffprobe-based stream detection), processor (ffmpeg command execution), and gui (PySide6 main window with preview, config, progress).

**Tech Stack:** Python 3.12, PySide6, ffmpeg/ffprobe (external binary)

---

## File Structure

```
C:\Develop\视频提取\
├── main.py                    # App entry point
├── ffmpeg_manager.py          # ffmpeg binary detection & download
├── analyzer.py                # Video file analysis via ffprobe
├── processor.py               # ffmpeg command building & execution
├── gui/
│   ├── __init__.py
│   ├── main_window.py         # Main application window
│   ├── preview_widget.py      # Stream preview thumbnail display
│   └── progress_widget.py     # Processing progress with cancel
├── requirements.txt           # Dependencies
├── tests/
│   ├── __init__.py
│   ├── test_ffmpeg_manager.py
│   ├── test_analyzer.py
│   └── test_processor.py
└── docs/
    └── superpowers/
        ├── specs/2026-05-17-video-extract-design.md
        └── plans/2026-05-17-video-extract.md
```

---

## Task 1: Project Setup

**Files:**
- Create: `requirements.txt`
- Create: `tests/__init__.py`
- Create: `gui/__init__.py`

- [ ] **Step 1: Create requirements.txt**

```
PySide6>=6.6.0
```

- [ ] **Step 2: Install dependencies**

Run: `"/c/Users/36068/AppData/Local/Programs/Python/Python312/python.exe" -m pip install PySide6`
Expected: Successfully installed

- [ ] **Step 3: Create package init files**

Create `tests/__init__.py` (empty) and `gui/__init__.py` (empty).

- [ ] **Step 4: Commit**

```bash
cd "C:/Develop/视频提取"
git add requirements.txt tests/__init__.py gui/__init__.py
git commit -m "chore: project setup with PySide6 dependency"
```

---

## Task 2: ffmpeg_manager Module

**Files:**
- Create: `ffmpeg_manager.py`
- Create: `tests/test_ffmpeg_manager.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_ffmpeg_manager.py
import os
import tempfile
from unittest.mock import patch, MagicMock
from ffmpeg_manager import FfmpegManager


def test_check_ffmpeg_found_in_path():
    """When ffmpeg is on PATH, check_ffmpeg returns its path."""
    manager = FfmpegManager()
    with patch("shutil.which") as mock_which:
        mock_which.return_value = "/usr/bin/ffmpeg"
        result = manager.check_ffmpeg()
        assert result == "/usr/bin/ffmpeg"


def test_check_ffprobe_found_in_path():
    """When ffprobe is on PATH, check_ffprobe returns its path."""
    manager = FfmpegManager()
    with patch("shutil.which") as mock_which:
        mock_which.return_value = "/usr/bin/ffprobe"
        result = manager.check_ffprobe()
        assert result == "/usr/bin/ffprobe"


def test_check_ffmpeg_not_found():
    """When ffmpeg is not available, check_ffmpeg returns None."""
    manager = FfmpegManager()
    with patch("shutil.which") as mock_which:
        mock_which.return_value = None
        result = manager.check_ffmpeg()
        assert result is None


def test_get_ffmpeg_paths_checks_local_first():
    """get_ffmpeg_paths checks local dir before system PATH."""
    manager = FfmpegManager()
    with tempfile.TemporaryDirectory() as tmpdir:
        manager.app_dir = tmpdir
        # Create local ffmpeg directory with a fake ffmpeg
        ffmpeg_dir = os.path.join(tmpdir, "ffmpeg")
        os.makedirs(ffmpeg_dir)
        fake_ffmpeg = os.path.join(ffmpeg_dir, "ffmpeg.exe")
        with open(fake_ffmpeg, "w") as f:
            f.write("fake")
        paths = manager.get_ffmpeg_paths()
        assert paths["ffmpeg"] == fake_ffmpeg


def test_download_ffmpeg_creates_file():
    """download_ffmpeg downloads and extracts ffmpeg to app_dir."""
    manager = FfmpegManager()
    # We'll test this with mocking since we don't want real downloads
    with tempfile.TemporaryDirectory() as tmpdir:
        manager.app_dir = tmpdir
        with patch("ffmpeg_manager.FfmpegManager._download_and_extract") as mock_dl:
            mock_dl.return_value = True
            result = manager.download_ffmpeg()
            assert result is True
            mock_dl.assert_called_once()


def test_is_available_returns_true_when_found():
    """is_available returns True when ffmpeg and ffprobe are found."""
    manager = FfmpegManager()
    with patch.object(manager, "check_ffmpeg", return_value="/usr/bin/ffmpeg"), \
         patch.object(manager, "check_ffprobe", return_value="/usr/bin/ffprobe"):
        assert manager.is_available() is True


def test_is_available_returns_false_when_missing():
    """is_available returns False when ffmpeg is not found."""
    manager = FfmpegManager()
    with patch.object(manager, "check_ffmpeg", return_value=None):
        assert manager.is_available() is False
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd "C:/Develop/视频提取" && "/c/Users/36068/AppData/Local/Programs/Python/Python312/python.exe" -m pytest tests/test_ffmpeg_manager.py -v`
Expected: FAIL with ModuleNotFoundError for ffmpeg_manager

- [ ] **Step 3: Write implementation**

```python
# ffmpeg_manager.py
import os
import shutil
import zipfile
import tempfile
import urllib.request
import json

FFMPEG_RELEASES_URL = "https://api.github.com/repos/BtbN/FFmpeg-Builds/releases/latest"
GYAN_BUILDS_URL = "https://www.gyan.dev/ffmpeg/builds/"


class FfmpegManager:
    """Manages ffmpeg/ffprobe binary availability: detection, download, path resolution."""

    def __init__(self, app_dir=None):
        self.app_dir = app_dir or self._default_app_dir()

    def _default_app_dir(self):
        """Return the directory where this script lives."""
        return os.path.dirname(os.path.abspath(__file__))

    def check_ffmpeg(self):
        """Check if ffmpeg is available. Returns path or None."""
        # Check local app_dir/ffmpeg/ first
        local = os.path.join(self.app_dir, "ffmpeg", "ffmpeg.exe")
        if os.path.isfile(local):
            return local
        # Check system PATH
        return shutil.which("ffmpeg")

    def check_ffprobe(self):
        """Check if ffprobe is available. Returns path or None."""
        # Check local app_dir/ffmpeg/ first
        local = os.path.join(self.app_dir, "ffmpeg", "ffprobe.exe")
        if os.path.isfile(local):
            return local
        # Check system PATH
        return shutil.which("ffprobe")

    def get_ffmpeg_paths(self):
        """Return dict with ffmpeg and ffprobe paths (or None if not found)."""
        return {
            "ffmpeg": self.check_ffmpeg(),
            "ffprobe": self.check_ffprobe(),
        }

    def is_available(self):
        """Return True if both ffmpeg and ffprobe are found."""
        return self.check_ffmpeg() is not None and self.check_ffprobe() is not None

    def download_ffmpeg(self, progress_callback=None):
        """Download ffmpeg Windows build to app_dir/ffmpeg/.
        
        Args:
            progress_callback: Optional callable(progress_percent, status_text)
        
        Returns:
            True if download and extraction succeeded, False otherwise.
        """
        ffmpeg_dir = os.path.join(self.app_dir, "ffmpeg")
        os.makedirs(ffmpeg_dir, exist_ok=True)

        try:
            return self._download_and_extract(ffmpeg_dir, progress_callback)
        except Exception as e:
            # Clean up partial files
            if os.path.exists(ffmpeg_dir):
                for f in os.listdir(ffmpeg_dir):
                    os.remove(os.path.join(ffmpeg_dir, f))
            raise

    def _download_and_extract(self, target_dir, progress_callback=None):
        """Download ffmpeg from BtbN releases and extract to target_dir.
        
        Downloads the ffmpeg-master-latest-win64-gpl_shared zip from
        BtbN/FFmpeg-Builds GitHub releases, then extracts ffmpeg.exe and
        ffprobe.exe to the target directory.
        """
        if progress_callback:
            progress_callback(0, "正在获取下载链接...")

        # Get latest release info from BtbN
        req = urllib.request.Request(
            FFMPEG_RELEASES_URL,
            headers={"User-Agent": "VideoExtract/1.0"}
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            release = json.loads(resp.read().decode())

        # Find the shared build zip asset
        zip_url = None
        for asset in release.get("assets", []):
            name = asset["name"]
            if "win64" in name and "gpl" in name and "shared" in name and name.endswith(".zip"):
                zip_url = asset["browser_download_url"]
                break

        if not zip_url:
            # Fallback: try gpl-shared
            for asset in release.get("assets", []):
                name = asset["name"]
                if "win64" in name and "gpl-shared" in name and name.endswith(".zip"):
                    zip_url = asset["browser_download_url"]
                    break

        if not zip_url:
            raise RuntimeError("Could not find suitable ffmpeg Windows build for download")

        if progress_callback:
            progress_callback(5, "正在下载 ffmpeg...")

        # Download zip
        zip_path = os.path.join(target_dir, "ffmpeg.zip")
        urllib.request.urlretrieve(zip_url, zip_path)

        if progress_callback:
            progress_callback(70, "正在解压...")

        # Extract only ffmpeg.exe and ffprobe.exe from the zip
        with zipfile.ZipFile(zip_path, 'r') as zf:
            for member in zf.namelist():
                basename = os.path.basename(member)
                if basename in ("ffmpeg.exe", "ffprobe.exe"):
                    # Extract to target_dir root
                    source = zf.open(member)
                    target = os.path.join(target_dir, basename)
                    with open(target, "wb") as out:
                        out.write(source.read())
                    source.close()

        # Clean up zip
        os.remove(zip_path)

        if progress_callback:
            progress_callback(100, "完成")

        return True
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd "C:/Develop/视频提取" && "/c/Users/36068/AppData/Local/Programs/Python/Python312/python.exe" -m pytest tests/test_ffmpeg_manager.py -v`
Expected: All 6 tests PASS

- [ ] **Step 5: Commit**

```bash
cd "C:/Develop/视频提取"
git add ffmpeg_manager.py tests/test_ffmpeg_manager.py
git commit -m "feat: add ffmpeg_manager module for binary detection and download"
```

---

## Task 3: analyzer Module

**Files:**
- Create: `analyzer.py`
- Create: `tests/test_analyzer.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_analyzer.py
import json
import os
import tempfile
from unittest.mock import patch, MagicMock, call
from analyzer import Analyzer, VideoInfo, StreamInfo


def test_stream_info_defaults():
    """StreamInfo has sensible defaults."""
    si = StreamInfo(index=0, codec="hevc", width=1920, height=1080)
    assert si.index == 0
    assert si.codec == "hevc"
    assert si.has_frames is True


def test_video_info_from_ffprobe_json():
    """VideoInfo can be constructed from ffprobe JSON output."""
    ffprobe_json = {
        "format": {"format_name": "mpeg", "duration": "120.5", "size": "268435456"},
        "streams": [
            {
                "index": 0,
                "codec_name": "hevc",
                "codec_type": "video",
                "width": 1920,
                "height": 1080,
            },
            {
                "index": 1,
                "codec_name": "aac",
                "codec_type": "audio",
            }
        ]
    }
    info = VideoInfo.from_ffprobe_json(ffprobe_json)
    assert info.container_format == "mpeg"
    assert len(info.video_streams) == 1
    assert info.video_streams[0].codec == "hevc"
    assert info.video_streams[0].width == 1920
    assert info.video_streams[0].height == 1080


def test_analyzer_analyze_file_calls_ffprobe():
    """analyze_file runs ffprobe and parses the result."""
    analyzer = Analyzer(ffmpeg_manager=MagicMock())
    analyzer.ffmpeg_manager.check_ffprobe.return_value = "/usr/bin/ffprobe"

    ffprobe_output = json.dumps({
        "format": {"format_name": "mpeg", "duration": "120.0", "size": "268435456"},
        "streams": [
            {"index": 0, "codec_name": "hevc", "codec_type": "video", "width": 1920, "height": 1080},
            {"index": 1, "codec_name": "hevc", "codec_type": "video", "width": 1920, "height": 1080},
            {"index": 2, "codec_name": "aac", "codec_type": "audio"},
        ]
    })

    with patch("subprocess.run") as mock_run:
        mock_run.return_value = MagicMock(stdout=ffprobe_output, returncode=0)
        info = analyzer.analyze_file("/fake/video.mp4")

    assert len(info.video_streams) == 2
    assert info.container_format == "mpeg"


def test_analyzer_analyze_file_handles_mpeg_ps():
    """For MPEG-PS files, analyzer validates streams by extracting frames."""
    analyzer = Analyzer(ffmpeg_manager=MagicMock())
    analyzer.ffmpeg_manager.check_ffprobe.return_value = "/usr/bin/ffprobe"
    analyzer.ffmpeg_manager.check_ffmpeg.return_value = "/usr/bin/ffmpeg"

    # ffprobe returns many streams for MPEG-PS
    streams = []
    for i in range(16):
        streams.append({"index": i, "codec_name": "hevc", "codec_type": "video", "width": 1920, "height": 1080})
    streams.append({"index": 16, "codec_name": "aac", "codec_type": "audio"})

    ffprobe_output = json.dumps({
        "format": {"format_name": "mpeg", "duration": "120.0", "size": "268435456"},
        "streams": streams
    })

    with patch("subprocess.run") as mock_run:
        # ffprobe call
        mock_run.return_value = MagicMock(stdout=ffprobe_output, returncode=0)
        # validate_stream calls - streams 0 and 1 produce frames, others don't
        def side_effect(cmd, **kwargs):
            if "ffprobe" in cmd[0] if cmd else "":
                return MagicMock(stdout=ffprobe_output, returncode=0)
            # ffmpeg frame extraction: streams 0 and 1 succeed
            if "-frames:v" in " ".join(cmd):
                # Check which stream index is being validated
                for arg in cmd:
                    if arg.startswith("0:v:"):
                        idx = int(arg.split(":")[-1])
                        if idx <= 1:
                            return MagicMock(returncode=0)
                return MagicMock(returncode=1)
            return MagicMock(returncode=0)

        mock_run.side_effect = side_effect
        info = analyzer.analyze_file("/fake/video.ps")
        # Should have detected streams; validation filters empty ones

    assert len(info.video_streams) >= 2


def test_analyzer_extract_thumbnails():
    """extract_thumbnails runs ffmpeg to extract first frame from each stream."""
    analyzer = Analyzer(ffmpeg_manager=MagicMock())
    analyzer.ffmpeg_manager.check_ffmpeg.return_value = "/usr/bin/ffmpeg"

    with tempfile.TemporaryDirectory() as tmpdir:
        with patch("subprocess.run") as mock_run:
            mock_run.return_value = MagicMock(returncode=0)
            result = analyzer.extract_thumbnails(
                "/fake/video.mp4",
                [0, 1],
                tmpdir
            )
        assert mock_run.called
        assert len(result) == 2
        # Each result should be a path to a thumbnail image
        for path in result:
            assert path.endswith(".png")
            assert "stream_" in path
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd "C:/Develop/视频提取" && "/c/Users/36068/AppData/Local/Programs/Python/Python312/python.exe" -m pytest tests/test_analyzer.py -v`
Expected: FAIL with ModuleNotFoundError for analyzer

- [ ] **Step 3: Write implementation**

```python
# analyzer.py
import json
import os
import subprocess
from dataclasses import dataclass, field


@dataclass
class StreamInfo:
    """Information about a single video stream."""
    index: int
    codec: str
    width: int = 0
    height: int = 0
    has_frames: bool = True
    thumbnail_path: str = ""


@dataclass
class VideoInfo:
    """Information about a video file and its streams."""
    container_format: str = ""
    duration: float = 0.0
    file_size: int = 0
    video_streams: list = field(default_factory=list)
    audio_streams: list = field(default_factory=list)

    @classmethod
    def from_ffprobe_json(cls, data):
        """Construct VideoInfo from ffprobe JSON output."""
        info = cls()
        fmt = data.get("format", {})
        info.container_format = fmt.get("format_name", "unknown")
        try:
            info.duration = float(fmt.get("duration", 0))
        except (ValueError, TypeError):
            info.duration = 0.0
        try:
            info.file_size = int(fmt.get("size", 0))
        except (ValueError, TypeError):
            info.file_size = 0

        for stream in data.get("streams", []):
            codec_type = stream.get("codec_type", "")
            si = StreamInfo(
                index=stream.get("index", 0),
                codec=stream.get("codec_name", "unknown"),
                width=stream.get("width", 0),
                height=stream.get("height", 0),
            )
            if codec_type == "video":
                info.video_streams.append(si)
            elif codec_type == "audio":
                info.audio_streams.append(si)

        return info


class Analyzer:
    """Analyzes video files using ffprobe to extract stream information."""

    def __init__(self, ffmpeg_manager):
        self.ffmpeg_manager = ffmpeg_manager

    def analyze_file(self, file_path):
        """Analyze a video file and return VideoInfo.

        Args:
            file_path: Path to the video file.

        Returns:
            VideoInfo object with stream details.

        Raises:
            FileNotFoundError: If the file doesn't exist.
            RuntimeError: If ffprobe is not available or fails.
        """
        if not os.path.isfile(file_path):
            raise FileNotFoundError(f"Video file not found: {file_path}")

        ffprobe_path = self.ffmpeg_manager.check_ffprobe()
        if not ffprobe_path:
            raise RuntimeError("ffprobe not available. Please install ffmpeg.")

        cmd = [
            ffprobe_path,
            "-v", "error",
            "-show_format",
            "-show_streams",
            "-print_format", "json",
            file_path,
        ]

        result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)

        if result.returncode != 0:
            raise RuntimeError(f"ffprobe failed: {result.stderr}")

        info = VideoInfo.from_ffprobe_json(json.loads(result.stdout))

        # For MPEG-PS files with many video streams, validate which ones have content
        if len(info.video_streams) > 2:
            info.video_streams = self._validate_streams(file_path, info.video_streams)

        return info

    def _validate_streams(self, file_path, video_streams):
        """Validate which video streams actually have decodable frames.

        For MPEG-PS files, ffprobe may report many video PES streams,
        but only some contain valid content. This method tries to extract
        a single frame from each stream to check if it's valid.

        Args:
            file_path: Path to the video file.
            video_streams: List of StreamInfo objects to validate.

        Returns:
            List of StreamInfo objects for streams that have valid frames.
        """
        ffmpeg_path = self.ffmpeg_manager.check_ffmpeg()
        if not ffmpeg_path:
            # Can't validate without ffmpeg, return all streams
            return video_streams

        valid_streams = []
        for si in video_streams:
            try:
                cmd = [
                    ffmpeg_path,
                    "-v", "error",
                    "-i", file_path,
                    "-map", f"0:v:{si.index}",
                    "-frames:v", "1",
                    "-f", "null",
                    "-"
                ]
                result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
                if result.returncode == 0:
                    si.has_frames = True
                    valid_streams.append(si)
            except subprocess.TimeoutExpired:
                pass

        return valid_streams if valid_streams else video_streams

    def extract_thumbnails(self, file_path, stream_indices, output_dir):
        """Extract first-frame thumbnails from specified video streams.

        Args:
            file_path: Path to the video file.
            stream_indices: List of stream indices to extract thumbnails from.
            output_dir: Directory to save thumbnail images.

        Returns:
            List of file paths to the thumbnail images.
        """
        ffmpeg_path = self.ffmpeg_manager.check_ffmpeg()
        if not ffmpeg_path:
            raise RuntimeError("ffmpeg not available. Please install ffmpeg.")

        os.makedirs(output_dir, exist_ok=True)
        thumbnail_paths = []

        for idx in stream_indices:
            output_path = os.path.join(output_dir, f"stream_{idx}.png")
            cmd = [
                ffmpeg_path,
                "-v", "error",
                "-i", file_path,
                "-map", f"0:v:{idx}",
                "-frames:v", "1",
                "-y",
                output_path,
            ]
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
            if result.returncode == 0 and os.path.isfile(output_path):
                thumbnail_paths.append(output_path)
            else:
                thumbnail_paths.append("")

        return thumbnail_paths
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd "C:/Develop/视频提取" && "/c/Users/36068/AppData/Local/Programs/Python/Python312/python.exe" -m pytest tests/test_analyzer.py -v`
Expected: All 5 tests PASS

- [ ] **Step 5: Commit**

```bash
cd "C:/Develop/视频提取"
git add analyzer.py tests/test_analyzer.py
git commit -m "feat: add analyzer module for video stream detection and thumbnails"
```

---

## Task 4: processor Module

**Files:**
- Create: `processor.py`
- Create: `tests/test_processor.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_processor.py
import os
from unittest.mock import patch, MagicMock, call
from processor import Processor, ProcessConfig


def test_process_config_defaults():
    """ProcessConfig has correct default values."""
    config = ProcessConfig()
    assert config.layout == "side_by_side"
    assert config.output_codec == "h264"
    assert config.quality == 18
    assert config.include_audio is True


def test_build_command_side_by_side():
    """build_command creates correct ffmpeg args for side_by_side layout."""
    processor = Processor(ffmpeg_manager=MagicMock())
    processor.ffmpeg_manager.check_ffmpeg.return_value = "/usr/bin/ffmpeg"

    config = ProcessConfig(layout="side_by_side", output_codec="h264", quality=18, include_audio=True)
    cmd = processor.build_command(
        input_path="/input/video.mp4",
        stream1_idx=0,
        stream2_idx=1,
        output_path="/output/result.mp4",
        config=config,
    )

    assert cmd[0] == "/usr/bin/ffmpeg"
    assert "-i" in cmd
    assert "/input/video.mp4" in cmd
    assert "-filter_complex" in cmd
    assert "hstack=inputs=2" in cmd
    assert "/output/result.mp4" in cmd


def test_build_command_stacked():
    """build_command creates correct ffmpeg args for stacked layout."""
    processor = Processor(ffmpeg_manager=MagicMock())
    processor.ffmpeg_manager.check_ffmpeg.return_value = "/usr/bin/ffmpeg"

    config = ProcessConfig(layout="stacked", output_codec="h264", quality=18, include_audio=False)
    cmd = processor.build_command(
        input_path="/input/video.mp4",
        stream1_idx=0,
        stream2_idx=1,
        output_path="/output/result.mp4",
        config=config,
    )

    assert "vstack=inputs=2" in cmd
    # No audio mapping when include_audio is False
    assert "-map" not in " ".join(cmd) or "0:a" not in " ".join(cmd)


def test_build_command_h265():
    """build_command uses libx265 when output_codec is h265."""
    processor = Processor(ffmpeg_manager=MagicMock())
    processor.ffmpeg_manager.check_ffmpeg.return_value = "/usr/bin/ffmpeg"

    config = ProcessConfig(output_codec="h265")
    cmd = processor.build_command(
        input_path="/input/video.mp4",
        stream1_idx=0,
        stream2_idx=1,
        output_path="/output/result.mp4",
        config=config,
    )

    assert "libx265" in cmd


def test_process_video_calls_subprocess():
    """process_video runs ffmpeg via subprocess and reports progress."""
    processor = Processor(ffmpeg_manager=MagicMock())
    processor.ffmpeg_manager.check_ffmpeg.return_value = "/usr/bin/ffmpeg"

    progress_calls = []

    def progress_callback(pct, msg):
        progress_calls.append((pct, msg))

    config = ProcessConfig()
    with patch("subprocess.Popen") as mock_popen:
        mock_process = MagicMock()
        mock_process.stdout = iter([
            b"out_time_ms=1000000\n",
            b"out_time_ms=2000000\n",
        ])
        mock_process.stderr = iter([])
        mock_process.poll.return_value = 0
        mock_process.wait.return_value = 0
        mock_popen.return_value = mock_process

        # We need to simulate the process finishing
        with patch.object(processor, "_get_duration", return_value=10.0):
            result = processor.process_video(
                input_path="/input/video.mp4",
                stream1_idx=0,
                stream2_idx=1,
                output_path="/output/result.mp4",
                config=config,
                progress_callback=progress_callback,
            )

    assert result is True


def test_get_default_output_path():
    """get_default_output_path adds _合并 suffix before extension."""
    result = Processor.get_default_output_path(r"C:\Videos\joa00088.mp4")
    assert result == r"C:\Videos\joa00088_合并.mp4"

    result = Processor.get_default_output_path("/home/user/video.mp4")
    assert result == "/home/user/video_合并.mp4"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd "C:/Develop/视频提取" && "/c/Users/36068/AppData/Local/Programs/Python/Python312/python.exe" -m pytest tests/test_processor.py -v`
Expected: FAIL with ModuleNotFoundError for processor

- [ ] **Step 3: Write implementation**

```python
# processor.py
import os
import subprocess
from dataclasses import dataclass


@dataclass
class ProcessConfig:
    """Configuration for video processing."""
    layout: str = "side_by_side"       # "side_by_side" or "stacked"
    output_codec: str = "h264"          # "h264" or "h265"
    quality: int = 18                   # CRF value (lower = higher quality)
    include_audio: bool = True


class Processor:
    """Builds and executes ffmpeg commands for video compositing."""

    def __init__(self, ffmpeg_manager):
        self.ffmpeg_manager = ffmpeg_manager

    def build_command(self, input_path, stream1_idx, stream2_idx, output_path, config):
        """Build the ffmpeg command for compositing two video streams.

        Args:
            input_path: Path to input video file.
            stream1_idx: Index of the first video stream (0-based).
            stream2_idx: Index of the second video stream (0-based).
            output_path: Path for the output file.
            config: ProcessConfig object.

        Returns:
            List of command arguments for subprocess.
        """
        ffmpeg_path = self.ffmpeg_manager.check_ffmpeg()
        if not ffmpeg_path:
            raise RuntimeError("ffmpeg not available. Please install ffmpeg.")

        # Determine codec and filter
        if config.output_codec == "h265":
            video_codec = "libx265"
        else:
            video_codec = "libx264"

        # Build filter complex
        if config.layout == "stacked":
            stack_filter = "vstack=inputs=2"
        else:
            stack_filter = "hstack=inputs=2"

        filter_complex = (
            f"[0:v:{stream1_idx}]scale=iw:ih[left];"
            f"[0:v:{stream2_idx}]scale=iw:ih[right];"
            f"[left][right]{stack_filter}"
        )

        cmd = [
            ffmpeg_path,
            "-v", "error",
            "-progress", "pipe:1",
            "-i", input_path,
            "-filter_complex", filter_complex,
            "-map", "[v]",
        ]

        if config.include_audio:
            # Map first audio stream from input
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

    def _get_duration(self, file_path):
        """Get video duration in seconds using ffprobe."""
        ffprobe_path = self.ffmpeg_manager.check_ffprobe()
        if not ffprobe_path:
            return 0.0

        cmd = [
            ffprobe_path,
            "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            file_path,
        ]
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
            if result.returncode == 0 and result.stdout.strip():
                return float(result.stdout.strip())
        except (subprocess.TimeoutExpired, ValueError):
            pass
        return 0.0

    def process_video(self, input_path, stream1_idx, stream2_idx, output_path, config,
                      progress_callback=None):
        """Execute the ffmpeg compositing command.

        Args:
            input_path: Path to input video file.
            stream1_idx: Index of the first video stream.
            stream2_idx: Index of the second video stream.
            output_path: Path for the output file.
            config: ProcessConfig object.
            progress_callback: Optional callable(percent, message) for progress updates.

        Returns:
            True if processing succeeded, False otherwise.

        Raises:
            RuntimeError: If ffmpeg is not available.
        """
        ffmpeg_path = self.ffmpeg_manager.check_ffmpeg()
        if not ffmpeg_path:
            raise RuntimeError("ffmpeg not available. Please install ffmpeg.")

        cmd = self.build_command(input_path, stream1_idx, stream2_idx, output_path, config)

        total_duration = self._get_duration(input_path)
        if total_duration <= 0:
            total_duration = 1.0  # Avoid division by zero

        process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            bufsize=1,
        )

        last_percent = 0
        try:
            for line in process.stdout:
                line = line.decode("utf-8", errors="replace").strip()
                if line.startswith("out_time_ms="):
                    try:
                        time_ms = int(line.split("=")[1])
                        time_s = time_ms / 1_000_000
                        percent = min(int((time_s / total_duration) * 100), 99)
                        if percent > last_percent and progress_callback:
                            progress_callback(percent, f"处理中... {percent}%")
                            last_percent = percent
                    except (ValueError, IndexError):
                        pass

            process.wait()

            if process.returncode != 0:
                stderr = process.stderr.read().decode("utf-8", errors="replace")
                if progress_callback:
                    progress_callback(0, f"处理失败: {stderr[:200]}")
                # Clean up partial output
                if os.path.isfile(output_path):
                    os.remove(output_path)
                return False

            if progress_callback:
                progress_callback(100, "处理完成")

            return True

        except Exception as e:
            process.kill()
            if os.path.isfile(output_path):
                os.remove(output_path)
            if progress_callback:
                progress_callback(0, f"处理出错: {str(e)}")
            return False

    @staticmethod
    def get_default_output_path(input_path):
        """Generate default output path by adding _合并 suffix before extension.

        Example: video.mp4 -> video_合并.mp4
        """
        base, ext = os.path.splitext(input_path)
        return f"{base}_合并{ext}"
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd "C:/Develop/视频提取" && "/c/Users/36068/AppData/Local/Programs/Python/Python312/python.exe" -m pytest tests/test_processor.py -v`
Expected: All 5 tests PASS

- [ ] **Step 5: Commit**

```bash
cd "C:/Develop/视频提取"
git add processor.py tests/test_processor.py
git commit -m "feat: add processor module for ffmpeg command building and execution"
```

---

## Task 5: GUI - Main Window

**Files:**
- Create: `gui/main_window.py`

This task creates the main application window. No automated tests for GUI — it will be verified manually.

- [ ] **Step 1: Write the main window implementation**

```python
# gui/main_window.py
import os
import threading
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QLineEdit, QFileDialog,
    QRadioButton, QButtonGroup, QCheckBox, QGroupBox,
    QMessageBox, QApplication, QScrollArea,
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
        """Initialize the UI layout."""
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

        # Layout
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

        # Codec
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

        # Checkboxes
        check_row = QHBoxLayout()
        self.quality_check = QCheckBox("保持原始画质 (CRF 18)")
        self.quality_check.setChecked(True)
        self.audio_check = QCheckBox("保留音频")
        self.audio_check.setChecked(True)
        check_row.addWidget(self.quality_check)
        check_row.addWidget(self.audio_check)
        check_row.addStretch()
        options_layout.addLayout(check_row)

        # Output path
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
        """Check if ffmpeg is available and prompt to download if not."""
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
        """Download ffmpeg with progress dialog."""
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
        """Handle file browse button click."""
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "选择监控视频文件",
            "",
            "视频文件 (*.mp4 *.ps *.ts *.mkv *.avi);;所有文件 (*)",
        )
        if file_path:
            self._load_file(file_path)

    def _load_file(self, file_path):
        """Analyze the selected video file and update UI."""
        self.file_path_edit.setText(file_path)
        self.stream_group.setEnabled(False)
        self.process_btn.setEnabled(False)

        # Set default output path
        default_output = Processor.get_default_output_path(file_path)
        self.output_path_edit.setText(default_output)

        # Analyze in background thread
        self.progress_widget.set_status("正在分析视频文件...")

        def analyze_thread():
            try:
                self.video_info = self.analyzer.analyze_file(file_path)

                # Auto-select streams
                content_streams = [s for s in self.video_info.video_streams if s.has_frames]
                if len(content_streams) >= 2:
                    self.selected_streams = [content_streams[0].index, content_streams[1].index]
                elif len(content_streams) == 1:
                    self.selected_streams = [content_streams[0].index]
                    QMessageBox.warning(
                        self, "警告",
                        f"只检测到 1 个有效视频流。此工具主要用于合并 2 个画面。"
                    )
                else:
                    QMessageBox.critical(self, "错误", "未检测到有效的视频流。")
                    return

                # Extract thumbnails
                if self.selected_streams:
                    self.thumbnail_paths = self.analyzer.extract_thumbnails(
                        file_path,
                        self.selected_streams[:2],
                        os.path.join(os.path.dirname(file_path), ".video_extract_thumbs"),
                    )

                # Update UI on main thread
                QApplication.processEvents()

                # Show previews
                if len(self.selected_streams) >= 2:
                    s1 = next(s for s in self.video_info.video_streams if s.index == self.selected_streams[0])
                    s2 = next(s for s in self.video_info.video_streams if s.index == self.selected_streams[1])
                    self.preview1.set_info(s1, self.thumbnail_paths[0] if len(self.thumbnail_paths) > 0 else "")
                    self.preview2.set_info(s2, self.thumbnail_paths[1] if len(self.thumbnail_paths) > 1 else "")

                self.stream_group.setEnabled(True)
                self._update_process_button()

                fmt = self.video_info.container_format
                self.progress_widget.set_status(f"分析完成 - 格式: {fmt}, 视频流: {len(self.video_info.video_streams)}, 音频流: {len(self.video_info.audio_streams)}")

            except Exception as e:
                self.progress_widget.set_status(f"分析失败: {e}")
                QMessageBox.critical(self, "错误", f"分析视频文件失败:\n{e}")

        threading.Thread(target=analyze_thread, daemon=True).start()

    def _on_output_browse(self):
        """Handle output path browse."""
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
        """Update process button state based on current conditions."""
        can_process = (
            self.ffmpeg_manager.is_available()
            and self.video_info is not None
            and len(self.selected_streams) >= 2
            and not self.processing
        )
        self.process_btn.setEnabled(can_process)

    def _on_process(self):
        """Handle process button click."""
        if self.processing or not self.video_info:
            return

        input_path = self.file_path_edit.text()
        output_path = self.output_path_edit.text()

        if not output_path:
            QMessageBox.warning(self, "警告", "请选择输出路径。")
            return

        # Check output directory exists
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
        """Cancel processing."""
        self.processing = False
        self.progress_widget.set_status("已取消")
        self._update_process_button()
```

- [ ] **Step 2: Verify the file was created and has no syntax errors**

Run: `cd "C:/Develop/视频提取" && "/c/Users/36068/AppData/Local/Programs/Python/Python312/python.exe" -c "from gui.main_window import MainWindow; print('OK')"`
Expected: May fail because preview_widget and progress_widget don't exist yet — that's OK, we'll create them next.

- [ ] **Step 3: Commit**

```bash
cd "C:/Develop/视频提取"
git add gui/main_window.py
git commit -m "feat: add main window GUI with file selection, stream preview, and options"
```

---

## Task 6: GUI - Preview and Progress Widgets

**Files:**
- Create: `gui/preview_widget.py`
- Create: `gui/progress_widget.py`

- [ ] **Step 1: Write preview widget**

```python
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
        # Set thumbnail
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

        # Set info text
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
```

- [ ] **Step 2: Write progress widget**

```python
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

        # Status label
        self.status_label = QLabel("就绪")
        self.status_label.setAlignment(Qt.AlignLeft)
        layout.addWidget(self.status_label)

        # Progress bar
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(True)
        layout.addWidget(self.progress_bar)

        # Cancel button row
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
        """Update progress bar and status.

        Args:
            percent: Progress percentage (0-100).
            message: Status message to display.
        """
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
```

- [ ] **Step 3: Verify imports resolve correctly**

Run: `cd "C:/Develop/视频提取" && "/c/Users/36068/AppData/Local/Programs/Python/Python312/python.exe" -c "from gui.preview_widget import PreviewWidget; from gui.progress_widget import ProgressWidget; print('OK')"`
Expected: OK

- [ ] **Step 4: Commit**

```bash
cd "C:/Develop/视频提取"
git add gui/preview_widget.py gui/progress_widget.py
git commit -m "feat: add preview and progress widgets for GUI"
```

---

## Task 7: Entry Point and Integration

**Files:**
- Create: `main.py`

- [ ] **Step 1: Write the application entry point**

```python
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

    # Set dark-themed stylesheet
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
```

- [ ] **Step 2: Verify all imports resolve and app can start (will show window)**

Run: `cd "C:/Develop/视频提取" && "/c/Users/36068/AppData/Local/Programs/Python/Python312/python.exe" -c "import main; print('Imports OK')"`
Expected: Imports OK (window won't appear since we're not calling app.exec())

- [ ] **Step 3: Commit**

```bash
cd "C:/Develop/视频提取"
git add main.py
git commit -m "feat: add application entry point with dark theme"
```

---

## Task 8: Integration Test with Sample Video

**Files:**
- No new files; testing against the real video file.

This task validates the full pipeline against the user's actual video file.

- [ ] **Step 1: Run the full test suite**

Run: `cd "C:/Develop/视频提取" && "/c/Users/36068/AppData/Local/Programs/Python/Python312/python.exe" -m pytest tests/ -v`
Expected: All tests pass

- [ ] **Step 2: Download ffmpeg if not available**

Check if ffmpeg is installed. If not, run:
```bash
cd "C:/Develop/视频提取" && "/c/Users/36068/AppData/Local/Programs/Python/Python312/python.exe" -c "
from ffmpeg_manager import FfmpegManager
m = FfmpegManager()
if not m.is_available():
    print('ffmpeg not found, need to install')
else:
    print(f'ffmpeg found at: {m.check_ffmpeg()}')
    print(f'ffprobe found at: {m.check_ffprobe()}')
"
```

If ffmpeg is not available, use the app's download feature or install manually from https://www.gyan.dev/ffmpeg/builds/ (download "ffmpeg-release-essentials.zip", extract `ffmpeg.exe` and `ffprobe.exe` to `C:\Develop\视频提取\ffmpeg\`).

- [ ] **Step 3: Test analyzer with the real video file**

Run: `cd "C:/Develop/视频提取" && "/c/Users/36068/AppData/Local/Programs/Python/Python312/python.exe" -c "
from ffmpeg_manager import FfmpegManager
from analyzer import Analyzer
import json

m = FfmpegManager()
a = Analyzer(m)
info = a.analyze_file(r'C:\Users\36068\Videos\record\joa00088.mp4')
print(f'Format: {info.container_format}')
print(f'Duration: {info.duration}')
print(f'Video streams: {len(info.video_streams)}')
for i, s in enumerate(info.video_streams):
    print(f'  Stream {i}: idx={s.index}, codec={s.codec}, {s.width}x{s.height}, has_frames={s.has_frames}')
print(f'Audio streams: {len(info.audio_streams)}')
"
Expected: Shows format, stream count, and stream details for the video file

- [ ] **Step 4: Test processor with the real video file**

Run: `cd "C:/Develop/视频提取" && "/c/Users/36068/AppData/Local/Programs/Python/Python312/python.exe" -c "
from ffmpeg_manager import FfmpegManager
from processor import Processor

m = FfmpegManager()
p = Processor(m)
cfg = ProcessConfig(layout='side_by_side', output_codec='h264', quality=18, include_audio=True)
cmd = p.build_command(
    r'C:\Users\36068\Videos\record\joa00088.mp4',
    0, 1,
    r'C:\Users\36068\Videos\record\joa00088_合并.mp4',
    cfg,
)
print(' '.join(cmd))
"
Expected: Prints the full ffmpeg command that would be used

- [ ] **Step 5: Test the GUI application launches**

Run: `cd "C:/Develop/视频提取" && "/c/Users/36068/AppData/Local/Programs/Python/Python312/python.exe" main.py`
Expected: Application window appears with dark theme, file selection widget visible

- [ ] **Step 6: End-to-end test - load the real video and process it**

In the GUI:
1. Click "浏览..." and select `C:\Users\36068\Videos\record\joa00088.mp4`
2. Wait for analysis to complete
3. Verify two preview thumbnails appear
4. Verify stream info is displayed
5. Click "开始处理"
6. Wait for progress to reach 100%
7. Verify output file exists and plays correctly

Expected: A new file `joa00088_合并.mp4` is created that shows two camera views side by side

- [ ] **Step 7: Commit any fixes discovered during integration testing**

```bash
cd "C:/Develop/视频提取"
git add -A
git commit -m "fix: integration testing fixes"
```

---

## Self-Review Checklist

- [x] **Spec coverage:** Each spec requirement maps to a task:
  - ffmpeg management → Task 2
  - file analysis → Task 3
  - stream validation for MPEG-PS → Task 3
  - processing/command building → Task 4
  - progress reporting → Tasks 4, 6
  - GUI layout and widgets → Tasks 5, 6
  - thumbnail extraction → Task 3
  - ffmpeg download → Task 2
  - error handling → Tasks 2, 3, 4, 5
  - output path generation → Task 4
- [x] **Placeholder scan:** No TBD, TODO, or "implement later" patterns found
- [x] **Type consistency:** ProcessConfig fields match between test and implementation; Analyzer and Processor constructor signatures consistent; StreamInfo/VideoInfo fields used consistently across modules