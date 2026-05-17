# 视频提取 (VideoExtract)

> 🪄 本项目完全由 AI 开发 &nbsp;|&nbsp; Built entirely by AI

监控视频处理工具 — 将多流 MPEG-PS 格式的监控录像转换为标准 MP4，支持画面合并、单独提取和分拆输出。

## 功能

- **左右并排** — 两个监控画面左右拼接为一个视频
- **上下并排** — 两个监控画面上下拼接为一个视频
- **单独画面** — 只保留一个画面流，点击预览框选择
- **分拆输出** — 两个画面分别导出为独立视频文件

## 系统要求

- Windows 10/11
- Python 3.12+
- ffmpeg（首次运行时会自动下载）

## 安装

```bash
git clone https://github.com/yurikvunn/video-extract.git
cd video-extract
pip install -r requirements.txt
```

## 使用

```bash
python main.py
```

1. 点击「浏览...」选择监控视频文件
2. 等待分析完成，查看两个画面预览
3. 选择输出模式（左右并排 / 上下并排 / 单独画面 / 分拆输出）
4. 点击「开始处理」
5. 处理完成后自动提示打开输出文件夹

## 技术栈

- Python 3.12 + PySide6（GUI）
- ffmpeg / ffprobe（视频分析、处理）
- 输出格式：H.264 + AAC / MP4

## 开发

```bash
pip install -r requirements.txt
pytest tests/ -v
```
