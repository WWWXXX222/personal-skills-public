# 运行环境与复核

## 已有环境优先

Python 3.10+，`ffmpeg` / `ffprobe`，`yt-dlp`，`whisper-cli`（whisper.cpp）。Apple Silicon Mac 用原生 Metal 推理和 Apple Vision OCR；Swift 编译器用于编译随技能附带的 `vision.swift`。Linux 可用 Tesseract 的 `chi_sim+eng`，图表仍由 Codex 看原图复核。

本机已验证的可复用模型目录：`~/.cache/hyperframes/whisper/models/`，包含 `ggml-small.bin` 和 `ggml-medium.bin`。只读复用，不改动其他项目模型。也可通过 `VIDEO_INSIGHT_WHISPER_MODEL` 或 `--model` 指定其他多语种模型；不要对中文使用 `.en` 模型。

缺依赖时可按当前用户的安装授权，用 Homebrew 安装 `ffmpeg whisper-cpp yt-dlp`。模型从 [whisper.cpp 官方模型说明](https://github.com/ggml-org/whisper.cpp/tree/master/models)选择；首次下载体积要计入任务成本。默认无需云端 API 密钥。

项目参考：
- [yt-dlp](https://github.com/yt-dlp/yt-dlp)：YouTube 下载和站点解析。
- [douyin-transcriber](https://github.com/vangie/douyin-transcriber)：抖音公开 feed / 分享页的字段及降级思路；本技能不需要安装该项目。
- [whisper.cpp](https://github.com/ggml-org/whisper.cpp)：本地 ASR。
- [Apple Vision](https://developer.apple.com/documentation/vision/recognizing-text-in-images)：本地 OCR。

## 恢复与质量

- `download.log` 是 yt-dlp 的错误；`download_attempts.json` 是公开抖音路径的失败信息。最多一次有根据的登录态重试；不要反复盲试或把任意第三方“解析服务”加入默认流程。
- YouTube 如提示 JS runtime / PO token / sign-in，按最新版 yt-dlp 官方文档修复或使用已有授权浏览器会话；不要承诺所有链接永远能下载。
- `transcribe.log` 显示 ASR 进度。GPU 出错时脚本会保留 `transcribe-gpu.log` 并自动尝试一次 CPU。CPU 下优先 small 模型快速跑通，再根据质量决定是否用 medium；不要强制把中文配音识别成英语。可用 `transcribe --output ... --model ... --cpu` 单独重跑。复跑 analyze 会重新处理音画；不要覆盖人工撰写的 report.md。
- `vision-build.log` 是编译错误，`vision.log` 是逐帧 OCR 数量。OCR 全部为空或有 error 时不可视为“画面没有文字”，应查日志并查看原帧。
- 本机受限执行环境中 Apple Vision 可能逐帧返回 `nilError`，即使 CPU 模式也如此。已验证的恢复路径：保留下载和抽帧结果，按当前环境的授权机制仅让 `python3 scripts/video_insight.py ocr --output ...` 获得调用本机图像识别服务所需的执行权限。无需重新下载或转写；不要把这种权限故障当成模型不支持中文。
- 查看联系表时每次最多打开 1–2 张，避免大图总量超过工具消息限制；重点数字仍查看单帧原图。
- 默认均匀每 3 秒抽帧，超过 120 个均匀帧时扩大间隔；额外增加最多 60 个场景变化帧。实际间隔和帧数在 frames.json。`--interval 1 --max-frames 600` 可加密，但意味着更多计算和复核。
- 音画内容涉及图表时，优先保留原图和明确读数。ASR 的专有名词、数字、百分比和语言切换最值得人工复核。
- `.json` 和 `.srt` 保留自动识别原结果；需要修订时单独写 `transcript-corrected.md` 并说明依据。

## chart-data.json 示例

```json
{
  "coverage": "uniform samples plus scene changes; details in frames.json",
  "charts": [{
    "timestamp": "00:01:23",
    "frame": "frames/frame_0027_00083.500.jpg",
    "type": "bar_chart",
    "title": "画面可见标题",
    "axes": {"x": "年份", "y": "收入", "unit": "万元"},
    "legend": ["A"],
    "data": [{"label": "2025", "value": 100, "estimated": false}],
    "interpretation": "仅根据可见图像描述趋势",
    "uncertainties": []
  }]
}
```

图表点位太密时不强行导出完整数据表。可以只记录可清楚读出的标注点、区间和趋势，并列出不可辨认的部分。
