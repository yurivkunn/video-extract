# tests/test_ffmpeg_manager.py
import os
import tempfile
from unittest.mock import patch, MagicMock
from ffmpeg_manager import FfmpegManager


def test_check_ffmpeg_found_in_path():
    """When ffmpeg is on PATH, check_ffmpeg returns its path."""
    manager = FfmpegManager()
    with tempfile.TemporaryDirectory() as tmpdir:
        manager.app_dir = tmpdir
        with patch("shutil.which") as mock_which:
            mock_which.return_value = "/usr/bin/ffmpeg"
            result = manager.check_ffmpeg()
            assert result == "/usr/bin/ffmpeg"


def test_check_ffprobe_found_in_path():
    """When ffprobe is on PATH, check_ffprobe returns its path."""
    manager = FfmpegManager()
    with tempfile.TemporaryDirectory() as tmpdir:
        manager.app_dir = tmpdir
        with patch("shutil.which") as mock_which:
            mock_which.return_value = "/usr/bin/ffprobe"
            result = manager.check_ffprobe()
            assert result == "/usr/bin/ffprobe"


def test_check_ffmpeg_not_found():
    """When ffmpeg is not available, check_ffmpeg returns None."""
    manager = FfmpegManager()
    with tempfile.TemporaryDirectory() as tmpdir:
        manager.app_dir = tmpdir
        with patch("shutil.which") as mock_which:
            mock_which.return_value = None
            result = manager.check_ffmpeg()
            assert result is None


def test_get_ffmpeg_paths_checks_local_first():
    """get_ffmpeg_paths checks local dir before system PATH."""
    manager = FfmpegManager()
    with tempfile.TemporaryDirectory() as tmpdir:
        manager.app_dir = tmpdir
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
