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

    with patch("os.path.isfile", return_value=True), \
         patch("subprocess.run") as mock_run:
        mock_run.return_value = MagicMock(stdout=ffprobe_output, returncode=0)
        info = analyzer.analyze_file("/fake/video.mp4")

    assert len(info.video_streams) == 2
    assert info.container_format == "mpeg"


def test_analyzer_analyze_file_handles_mpeg_ps():
    """For MPEG-PS files, analyzer validates streams by extracting frames."""
    analyzer = Analyzer(ffmpeg_manager=MagicMock())
    analyzer.ffmpeg_manager.check_ffprobe.return_value = "/usr/bin/ffprobe"
    analyzer.ffmpeg_manager.check_ffmpeg.return_value = "/usr/bin/ffmpeg"

    streams = []
    for i in range(16):
        streams.append({"index": i, "codec_name": "hevc", "codec_type": "video", "width": 1920, "height": 1080})
    streams.append({"index": 16, "codec_name": "aac", "codec_type": "audio"})

    ffprobe_output = json.dumps({
        "format": {"format_name": "mpeg", "duration": "120.0", "size": "268435456"},
        "streams": streams
    })

    with patch("os.path.isfile", return_value=True), \
         patch("subprocess.run") as mock_run:
        mock_run.return_value = MagicMock(stdout=ffprobe_output, returncode=0)
        info = analyzer.analyze_file("/fake/video.ps")

    assert len(info.video_streams) >= 2


def test_analyzer_extract_thumbnails_success():
    """extract_thumbnails runs ffmpeg to extract first frame from each stream."""
    analyzer = Analyzer(ffmpeg_manager=MagicMock())
    analyzer.ffmpeg_manager.check_ffmpeg.return_value = "/usr/bin/ffmpeg"

    with tempfile.TemporaryDirectory() as tmpdir:
        with patch("os.path.isfile", return_value=True), \
             patch("subprocess.run") as mock_run:
            mock_run.return_value = MagicMock(returncode=0)
            result = analyzer.extract_thumbnails(
                "/fake/video.mp4",
                [0, 1],
                tmpdir
            )
        assert mock_run.called
        assert len(result) == 2
        for path in result:
            assert path.endswith(".png")
            assert "stream_" in path
