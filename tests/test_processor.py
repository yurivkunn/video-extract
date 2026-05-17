# tests/test_processor.py
import os
from unittest.mock import patch, MagicMock
from processor import Processor, ProcessConfig


def test_process_config_defaults():
    """ProcessConfig has correct default values."""
    config = ProcessConfig()
    assert config.mode == "side_by_side"
    assert config.single_stream_idx == 0
    assert config.output_codec == "h264"
    assert config.quality == 18
    assert config.include_audio is True


def test_build_command_side_by_side():
    """build_command creates correct ffmpeg args for side_by_side layout."""
    processor = Processor(ffmpeg_manager=MagicMock())
    processor.ffmpeg_manager.check_ffmpeg.return_value = "/usr/bin/ffmpeg"

    config = ProcessConfig(mode="side_by_side", output_codec="h264", quality=18, include_audio=True)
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
    assert "hstack=inputs=2" in " ".join(cmd)
    assert "/output/result.mp4" in cmd


def test_build_command_stacked():
    """build_command creates correct ffmpeg args for stacked layout."""
    processor = Processor(ffmpeg_manager=MagicMock())
    processor.ffmpeg_manager.check_ffmpeg.return_value = "/usr/bin/ffmpeg"

    config = ProcessConfig(mode="stacked", output_codec="h264", quality=18, include_audio=False)
    cmd = processor.build_command(
        input_path="/input/video.mp4",
        stream1_idx=0,
        stream2_idx=1,
        output_path="/output/result.mp4",
        config=config,
    )

    assert "vstack=inputs=2" in " ".join(cmd)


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


def test_get_default_output_path():
    """get_default_output_path adds _合并 suffix before extension."""
    result = Processor.get_default_output_path(r"C:\Videos\joa00088.mp4")
    assert result == r"C:\Videos\joa00088_合并.mp4"

    result = Processor.get_default_output_path("/home/user/video.mp4")
    assert result == "/home/user/video_合并.mp4"


def test_process_config_new_defaults():
    """ProcessConfig has new mode and single_stream_idx fields."""
    config = ProcessConfig()
    assert config.mode == "side_by_side"
    assert config.single_stream_idx == 0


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
    assert any(a == "0:v:0" for a in commands[0])
    assert any(a == "0:v:1" for a in commands[1])
    assert any("_1.mp4" in a for a in commands[0])
    assert any("_2.mp4" in a for a in commands[1])


def test_get_default_output_path_by_mode():
    """get_default_output_path respects mode parameter."""
    input_path = r"C:\Videos\joa00088.mp4"
    assert Processor.get_default_output_path(input_path, "side_by_side") == r"C:\Videos\joa00088_合并.mp4"
    assert Processor.get_default_output_path(input_path, "stacked") == r"C:\Videos\joa00088_合并.mp4"
    assert Processor.get_default_output_path(input_path, "single", 0) == r"C:\Videos\joa00088_画面1.mp4"
    assert Processor.get_default_output_path(input_path, "single", 1) == r"C:\Videos\joa00088_画面2.mp4"
    assert Processor.get_default_output_path(input_path, "split") == r"C:\Videos\joa00088"
