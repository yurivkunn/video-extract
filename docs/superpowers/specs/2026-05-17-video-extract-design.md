# VideoExtract - Monitor Video Processing Tool

## Problem

Monitor camera recordings come as MPEG-PS (Program Stream) files with `.mp4` extension, containing HEVC/H.265 encoded video with multiple (up to 16) video PES streams. Standard players only render one stream, causing stuttering, single-view-only playback, and mobile incompatibility.

## Solution

A Python desktop application that:
1. Analyzes the multi-stream video file
2. Extracts the two meaningful video streams
3. Composites them side-by-side into a standard H.264/MP4 file

## Architecture

```
video_extract/
├── main.py              # Entry point
├── analyzer.py           # ffprobe-based video analysis
├── processor.py          # ffmpeg command builder & runner
├── ffmpeg_manager.py     # ffmpeg binary detection/download
├── gui/
│   ├── main_window.py    # Main window layout
│   ├── preview_widget.py # Video stream preview thumbnails
│   └── progress_widget.py # Processing progress display
└── resources/
    └── icon.png          # App icon
```

### Tech Stack

- **Python 3.12** runtime
- **PySide6** for GUI (Qt for Python)
- **ffmpeg/ffprobe** for video analysis and processing

### Dependencies

- PySide6
- No other Python video libraries needed (ffmpeg handles everything)

## Module Design

### ffmpeg_manager.py

Responsibility: Ensure ffmpeg/ffprobe binaries are available.

- `check_ffmpeg()` → returns path to ffmpeg executable or None
- `download_ffmpeg(target_dir)` → downloads ffmpeg Windows build to application directory
- `get_ffmpeg_path()` → checks system PATH, then local app directory; triggers download if missing
- Download source: official ffmpeg Windows builds (gyan.dev or BtbN)

### analyzer.py

Responsibility: Extract video file metadata and stream information.

- `analyze_file(file_path)` → returns `VideoInfo` with:
  - Container format (MP4, MPEG-PS, etc.)
  - List of `StreamInfo` objects, each with: stream_id, codec, resolution, duration, thumbnail
- `extract_thumbnails(file_path, stream_indices, output_dir)` → generates preview frame images for selected streams using ffmpeg
- For MPEG-PS files: ffprobe may report all PES streams or may fail to parse; the analyzer must try ffprobe first, then fall back to raw stream scanning if results are incomplete
- Stream validation: extract a few frames from each detected stream using ffmpeg (`-map 0:v:N -frames:v 1`). Streams that produce valid decoded frames are "content streams"; streams that produce no frames or errors are discarded. User selects from content streams only
- Default auto-selection: if exactly 2 content streams are found, both are auto-selected; if more are found, user chooses which two

### processor.py

Responsibility: Build and execute ffmpeg commands for video processing.

- `process_video(input_path, stream1_idx, stream2_idx, output_path, config)` → runs ffmpeg with progress callback
- `ProcessConfig` dataclass:
  - layout: "side_by_side" | "stacked"
  - output_codec: "h264" (default) | "h265"
  - quality: CRF value (18 for high quality default)
  - include_audio: bool (default True)
- Core ffmpeg filter for side-by-side layout:
  ```
  -filter_complex "[0:v:0]scale=W:H[left];[0:v:1]scale=W:H[right];[left][right]hstack=inputs=2"
  ```
- Reports progress via ffmpeg's `-progress pipe:1` output
- Handles stderr output for error reporting

### GUI (gui/)

**main_window.py** — Main application window:
- File selector (browse button + path display)
- Auto-analysis on file selection
- Stream list showing detected video streams with codec/resolution info
- Preview area showing thumbnail for each detected stream
- Layout radio buttons: side-by-side (default) / stacked
- Output codec selector: H.264 (default, best compatibility) / H.265
- Quality checkbox: "保持原始画质" (default checked, CRF 18)
- Audio checkbox: "保留音频" (default checked)
- Output path selector
- Process button with progress bar
- Error display area

**preview_widget.py** — Displays stream preview thumbnails:
- Loads and displays extracted frame in a QLabel with proper scaling
- Shows stream metadata below the thumbnail (codec, resolution)

**progress_widget.py** — Processing progress display:
- Progress bar with percentage
- Current frame / total frames display
- Estimated time remaining
- Cancel button to abort ffmpeg process

## Processing Flow

1. User selects input file
2. `analyzer.analyze_file()` identifies container format and all video streams
3. GUI displays stream list and thumbnails via `analyzer.extract_thumbnails()`
4. User selects two streams (auto-selects if exactly 2 content streams found) and layout
5. User clicks "开始处理"
6. `processor.process_video()` builds ffmpeg command:
   - Maps two selected video streams
   - Applies composite filter (hstack/hstack)
   - Encodes to H.264/AAC MP4 with CRF 18
   - Reports progress via callback
7. GUI updates progress bar in real-time
8. On completion, shows success message and option to open output folder

## Error Handling

- File not found or not readable → error dialog
- ffmpeg not available → prompt to download or set path
- No video streams detected → error with diagnostic info
- Only one content stream found → warning, offer single-stream passthrough
- ffmpeg processing fails → display stderr output, suggest common fixes
- Insufficient disk space → estimate output size, warn before starting
- Processing cancelled by user → clean up partial output file

## Output Specification

- Container: MP4 (ISO base media file format)
- Video codec: H.264 (libx264, CRF 18, High profile)
- Audio codec: AAC (if audio present in source)
- Layout: Side-by-side by default (user can select stacked)
- Resolution: Each stream at original size, composited into double-width frame
- Filename: `{original_name}_合并.mp4`

## ffmpeg Management

On first launch:
1. Check system PATH for ffmpeg/ffprobe
2. Check `{app_dir}/ffmpeg/` for local copy
3. If not found, show dialog: "需要下载 ffmpeg 才能使用此工具。是否下载？"
4. Download ~80MB ffmpeg Windows build to `{app_dir}/ffmpeg/`
5. Store path for subsequent runs

Download sources (ordered):
1. BtbN GitHub releases: `https://github.com/BtbN/FFmpeg-Builds/releases`
2. Gyan.dev: `https://www.gyan.dev/ffmpeg/builds/`

## Packaging (Future)

- PyInstaller for Windows executable
- Bundle ffmpeg alongside or require separate download
- NSIS or Inno Setup for installer with start menu shortcut