# 运行与输出契约

批处理使用 `/api/batch` 返回的字符串 `id` 作为课次目录、媒体路径和笔记编号。在线学习平台的本机编号与学校活动号不同。单独解析链接时使用 `scripts/school_catalog.py` 的 `identify(source)`，保留原始学校回放入口。

## 环境
Python 3.10+、ffmpeg/ffprobe；导出 PPT 需要 python-pptx 与 Pillow；稳定帧需要 opencv-python、numpy；本地 ASR 需要 faster-whisper 和模型。依赖按需安装，模型路径由用户环境提供。`process_replay.py --deps DIR --model DIR` 可使用隔离依赖目录。不要假定 GPU 存在。

## 流式取材
临时环境变量 `SIYUAN_TEACHER`、`SIYUAN_COMPUTER` 来自当前真实播放器。原站媒体已知可能需要 Referer `https://rms-v5.xjtu.edu.cn/`，脚本已带该头；权限失效则重新登录获取，不猜认证参数。

```text
python scripts/process_replay.py audio --out OUTPUT
python scripts/process_replay.py frames --out OUTPUT
python scripts/process_replay.py transcribe --out OUTPUT --deps DEPS --model MODEL
```
frames 仅在确有电脑路时运行。默认 --sample-fps 2，生成各稳定动画阶段、slides.json 和 slide-states.html。必须按 [动画审核流程](animation-review.md) 比较同页所有阶段，再生成明确的选图清单；不能仅取最早稳定帧，也不能无条件只取最后一帧。旧版 refresh_slides.py --delay 固定延迟已取消，改用 --selection。

## 文件契约
每节一个数字活动 ID 文件夹。`lesson.json` 示例（字段值须替换为实际证据）：

```json
{"course":"课程名","title":"课程名 · 本节主题","date":"YYYY-MM-DD HH:mm","source":"无认证参数的真实学校活动入口","offset":0,"offset_verified":false,"has_computer":true,"media_prefix":"/media/活动ID","slides":[{"id":"slide-1","t":100,"computer_t":100,"image":"frames/00100.png","title":"该页标题"}],"events":[{"t":120,"title":"知识点","kind":"重点"}]}
```

`offset` 为老师路时间减电脑路时间，只有核对后才设 offset_verified 为 true。`t` 为统一课堂秒数，未对齐时不要生成假跳转。

`notes.html`：可信的 HTML 结构，转录文本必须转义；顶部为摘要、重点公式和例题，然后 `<div id="spoken-notes">` 讲解正文、`<div id="slide-index">` 课件索引。时间按钮格式 `<button data-time="120">02:00 回听</button>`。重点导出以 spoken-notes 分隔，正文不应误入重点 PDF。

`transcript.json` / `transcript-reviewed.json`：数组，每项 start、end、text，可加 timing_note 标识听不清。不能把未校对稿命名成已核对结论，页面需注明机器稿状态。

```text
python scripts/export_slides.py --out OUTPUT [--deps PPT_DEPS]
python scripts/build_lesson.py --out OUTPUT
```

平板导出另需 `audio-clear.ogg`（压缩音轨，不是完整视频），`transcript-reviewed.json`（注明实际审核状态）。

```text
python scripts/export_tablet.py --out OUTPUT
python scripts/serve_lesson.py --root OUTPUT_PARENT --lesson LESSON_ID
```

输出 index.html、highlights.html、slides.pptx（有图时）、tablet.html。单节服务用 127.0.0.1:18768，根地址直接进入所选课堂页；API 只接受同源带会话令牌的更新请求。

## 统一阅读页

同一用户的活动目录放在同一个 OUTPUT_PARENT 下。桌面构建会写入每节的 `reader-entry.json`，汇总为 `0/library.json` 和 `0/library.html`。0 是本机目录保留号。服务直接从阅读页模板和各节已登记的条目提供最新目录，启动时无需改写已打开的目录文件。目录只含课名、课次、时间、编号、页数及标题，所有课堂文件仍在各自的活动目录。分享项目时不要上传 OUTPUT_PARENT。

使用 `http://127.0.0.1:18768/0/library.html#活动编号` 直达某一节，省略片段默认打开最新一节。暂时没有视频也可以阅读笔记。仅当有证据证明电脑路音轨提前结束、老师路时间已对齐且已生成完整 `audio-tablet.mp3` 时，才设置 `computer_audio_end` 为电脑路音频结束秒数。已知音质问题可用 `audio_quality` 设为 `limited`。

## 更新视频
保留 assets/video-refresh.js。页面点“更新视频”，通过可选 Edge/Chrome 扩展打开原回放、等待登录与加载、收集已识别媒体源、提交本机服务并恢复位置。只能在扩展已安装、学校播放器结构被识别且本机服务运行时工作。时间超时或无法判路应报告失败，而不是更新成功。

扩展仅为桌面浏览器连接方式；其他宿主可由其授权浏览器读取新媒体、更新当前服务。不要承诺某个 AI 平台能够永久免登录播放。
