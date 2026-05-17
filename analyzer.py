# analyzer.py
import json
import os
import subprocess
from dataclasses import dataclass, field


@dataclass
class StreamInfo:
    """Information about a single video/audio stream."""
    index: int
    codec: str
    width: int = 0
    height: int = 0
    duration: float = 0.0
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
            stream_duration = 0.0
            try:
                stream_duration = float(stream.get("duration", 0))
            except (ValueError, TypeError):
                stream_duration = 0.0
            # Fallback: use container duration if stream duration not available
            if stream_duration <= 0:
                stream_duration = info.duration

            si = StreamInfo(
                index=stream.get("index", 0),
                codec=stream.get("codec_name", "unknown"),
                width=stream.get("width", 0),
                height=stream.get("height", 0),
                duration=stream_duration,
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
            # Without ffmpeg we can't validate stream content.
            # Mark all streams beyond the first 2 as potentially invalid
            # to avoid showing 16 phantom PES streams to the user.
            for si in video_streams:
                si.has_frames = (si.index < 2)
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
