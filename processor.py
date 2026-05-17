# processor.py
import os
import subprocess
import time
from dataclasses import dataclass


@dataclass
class ProcessConfig:
    """Configuration for video processing."""
    mode: str = "side_by_side"       # "side_by_side" | "stacked" | "single" | "split"
    single_stream_idx: int = 0       # which stream to export in single mode
    output_codec: str = "h264"
    quality: int = 18
    include_audio: bool = True


class Processor:
    """Builds and executes ffmpeg commands for video compositing."""

    def __init__(self, ffmpeg_manager):
        self.ffmpeg_manager = ffmpeg_manager
        self._current_process = None
        self._cancel_flag = False

    def cancel(self):
        """Cancel the currently running processing operation."""
        self._cancel_flag = True
        if self._current_process:
            try:
                self._current_process.kill()
            except Exception:
                pass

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

    def _get_duration(self, file_path):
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
        ffmpeg_path = self.ffmpeg_manager.check_ffmpeg()
        if not ffmpeg_path:
            raise RuntimeError("ffmpeg not available. Please install ffmpeg.")

        cmds = self.build_command(input_path, stream1_idx, stream2_idx, output_path, config)

        # Get total duration from the input file (not output — it doesn't exist yet)
        total_duration = self._get_duration(input_path)
        if total_duration <= 0:
            total_duration = 1.0

        if config.mode == "split":
            all_ok = True
            for i, cmd in enumerate(cmds):
                if self._cancel_flag:
                    break
                if progress_callback:
                    progress_callback(0, f"正在处理 画面{stream1_idx + i + 1} ({i+1}/2)...")

                ok = self._run_ffmpeg(cmd, total_duration, progress_callback,
                                      base_percent=i*50, percent_range=50)
                if not ok:
                    all_ok = False

            if progress_callback and all_ok:
                progress_callback(100, "处理完成")
            return all_ok
        else:
            return self._run_ffmpeg(cmds, total_duration, progress_callback)

    @staticmethod
    def _format_time(seconds):
        if seconds < 60:
            return f"{int(seconds)}秒"
        elif seconds < 3600:
            m, s = divmod(int(seconds), 60)
            return f"{m}分{s}秒"
        else:
            h, r = divmod(int(seconds), 3600)
            m, s = divmod(r, 60)
            return f"{h}时{m}分{s}秒"

    def _run_ffmpeg(self, cmd, total_duration, progress_callback,
                    base_percent=0, percent_range=100):

        self._cancel_flag = False
        self._current_process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            bufsize=1,
        )

        start_time = time.time()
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
                            elapsed = time.time() - start_time
                            elapsed_str = self._format_time(elapsed)
                            if raw_pct > 0:
                                eta = (elapsed / raw_pct) * (100 - raw_pct)
                                eta_str = self._format_time(eta)
                                msg = f"处理中... {pct}% | 已用时: {elapsed_str} | 预计剩余: {eta_str}"
                            else:
                                msg = f"处理中... {pct}% | 已用时: {elapsed_str}"
                            progress_callback(pct, msg)
                            last_percent = pct
                    except (ValueError, IndexError):
                        pass

            self._current_process.wait()

            out_file = cmd[-1]  # Output file is always the last argument

            if self._current_process.returncode != 0:
                if progress_callback:
                    progress_callback(0, "处理失败: ffmpeg 进程异常退出")
                if os.path.isfile(out_file):
                    os.remove(out_file)
                return False

            return True

        except Exception as e:
            self._current_process.kill()
            out_file = cmd[-1]
            if os.path.isfile(out_file):
                os.remove(out_file)
            if progress_callback:
                progress_callback(0, f"处理出错: {str(e)}")
            return False
        finally:
            self._current_process = None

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
