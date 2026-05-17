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
        return os.path.dirname(os.path.abspath(__file__))

    def check_ffmpeg(self):
        local = os.path.join(self.app_dir, "ffmpeg", "ffmpeg.exe")
        if os.path.isfile(local):
            return local
        return shutil.which("ffmpeg")

    def check_ffprobe(self):
        local = os.path.join(self.app_dir, "ffmpeg", "ffprobe.exe")
        if os.path.isfile(local):
            return local
        return shutil.which("ffprobe")

    def get_ffmpeg_paths(self):
        return {
            "ffmpeg": self.check_ffmpeg(),
            "ffprobe": self.check_ffprobe(),
        }

    def is_available(self):
        return self.check_ffmpeg() is not None and self.check_ffprobe() is not None

    def download_ffmpeg(self, progress_callback=None):
        ffmpeg_dir = os.path.join(self.app_dir, "ffmpeg")
        os.makedirs(ffmpeg_dir, exist_ok=True)
        extracted_files = []
        try:
            return self._download_and_extract(ffmpeg_dir, progress_callback, extracted_files)
        except Exception as e:
            # Only remove files created during this download attempt
            for f in extracted_files:
                fpath = os.path.join(ffmpeg_dir, f)
                if os.path.isfile(fpath):
                    os.remove(fpath)
            zip_path = os.path.join(ffmpeg_dir, "ffmpeg.zip")
            if os.path.isfile(zip_path):
                os.remove(zip_path)
            raise

    def _download_and_extract(self, target_dir, progress_callback=None, extracted_files=None):
        if progress_callback:
            progress_callback(0, "正在获取下载链接...")

        req = urllib.request.Request(
            FFMPEG_RELEASES_URL,
            headers={"User-Agent": "VideoExtract/1.0"}
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            release = json.loads(resp.read().decode())

        zip_url = None
        for asset in release.get("assets", []):
            name = asset["name"]
            if "win64" in name and "gpl" in name and "shared" in name and name.endswith(".zip"):
                zip_url = asset["browser_download_url"]
                break

        if not zip_url:
            for asset in release.get("assets", []):
                name = asset["name"]
                if "win64" in name and "gpl-shared" in name and name.endswith(".zip"):
                    zip_url = asset["browser_download_url"]
                    break

        if not zip_url:
            raise RuntimeError("Could not find suitable ffmpeg Windows build for download")

        if progress_callback:
            progress_callback(5, "正在下载 ffmpeg...")

        zip_path = os.path.join(target_dir, "ffmpeg.zip")
        urllib.request.urlretrieve(zip_url, zip_path)

        if progress_callback:
            progress_callback(70, "正在解压...")

        try:
            with zipfile.ZipFile(zip_path, 'r') as zf:
                for member in zf.namelist():
                    basename = os.path.basename(member)
                    if basename in ("ffmpeg.exe", "ffprobe.exe"):
                        source = zf.open(member)
                        target = os.path.join(target_dir, basename)
                        with open(target, "wb") as out:
                            out.write(source.read())
                        source.close()
                        if extracted_files is not None:
                            extracted_files.append(basename)
        finally:
            if os.path.isfile(zip_path):
                os.remove(zip_path)

        if progress_callback:
            progress_callback(100, "完成")

        return True
