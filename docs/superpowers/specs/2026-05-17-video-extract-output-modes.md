# VideoExtract - 新增输出模式

## 背景

现有功能仅支持左右并排和上下并排两种合并输出。用户需要额外两种模式：单独保留一个视频流、两个流分别输出为独立视频。

## 新增功能

### 输出模式扩展为4种

| 模式 | mode 值 | 说明 |
|------|---------|------|
| 左右并排 | `side_by_side` | 现有功能，两个画面左右拼接为一个视频 |
| 上下并排 | `stacked` | 现有功能，两个画面上下拼接为一个视频 |
| 单独画面 | `single` | 用户选择一个视频流，直接转码输出该流 |
| 分拆输出 | `split` | 两个视频流分别输出为两个独立的 MP4 视频文件 |

## 界面变更

### 输出模式选择区（gui/main_window.py）
- 将原来2个布局单选按钮改为4个模式的单选列表
- 选中"单独画面"时，两个预览框变成可点击选中状态（CSS 高亮边框），点击哪个就选中哪个
- 选中"分拆输出"时，两个预览框都高亮（灰色边框），表示两者都会导出
- 并排模式时，预览框恢复普通样式

### 预览框（gui/preview_widget.py）
- 添加 `set_selectable(click_callback)` 方法，使预览框可点击
- 添加 `set_selected(True/False)` 方法，切换选中高亮状态
- 并排模式下不启用选择功能

## Processor 变更

### ProcessConfig 新增字段
```python
mode: str = "side_by_side"  # "side_by_side" | "stacked" | "single" | "split"
single_stream_idx: int = 0   # 单流模式下选中的流索引
```

### 各模式 ffmpeg 命令

**单流模式：**
```
ffmpeg -i input -map 0:v:{single_stream_idx} -map 0:a:0? -c:v libx264 -crf 18 output.mp4
```

**拆分模式：**
调用两次 ffmpeg，各映射一个视频流：
```
ffmpeg -i input -map 0:v:0 -map 0:a:0? -c:v libx264 -crf 18 output_1.mp4
ffmpeg -i input -map 0:v:1 -map 0:a:0? -c:v libx264 -crf 18 output_2.mp4
```

**并排模式：** 保持不变，使用 filter_complex。

## 输出路径规则

| 模式 | 输出路径 |
|------|---------|
| 并排 | `{name}_合并.mp4` |
| 单流 | `{name}_画面{1或2}.mp4` |
| 拆分 | `{name}_1.mp4` + `{name}_2.mp4` |

## 错误处理

- 单流模式：未选择流时点击处理，提示用户先点击选择画面
- 拆分模式：与现有流程一致，任一 ffmpeg 调用失败则报告错误并清理部分输出文件
- 进度显示：拆分模式显示"正在处理 画面1 (1/2)..."和"正在处理 画面2 (2/2)..."

## 涉及文件

- `gui/main_window.py` — 输出模式选择 UI，分析结果处理，处理线程
- `gui/preview_widget.py` — 添加可选中/高亮功能
- `processor.py` — ProcessConfig 新增 mode + single_stream_idx，build_command 分模式，process_video 处理拆分模式
- `tests/test_processor.py` — 新增单流和拆分模式的测试