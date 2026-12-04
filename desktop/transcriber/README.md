# 思源学堂课堂转录助手

独立的 Windows / Tkinter 桌面工具。读取本人有权访问的回放，按队列提取音频并用本地模型转录，不需要启动 Agent，也不调用大语言模型 API。原 Skill 的学习页面、课件提取与笔记流程不变。

界面采用 MessageHub 最新统一融合主题的暖纸色、棕红强调色、衬线标题和分区卡片，使用原生 ttk 实现，无新增界面依赖。主题参考：[MessageHub workbench.css](https://github.com/Eagle-Xu0213/MessageHub/blob/35147aa3f0667e44d24b8f35d3562137bbbb86e2/src/messagehub/static/workbench.css)。

## 使用

这是源码运行版，尚不是独立安装包。需要 Windows、Python 3.12（含 Tk）、FFmpeg/ffprobe 和已安装的 Google Chrome。默认使用 Chrome，Playwright 固定程序控制，不要求 Ego、浏览器扩展或另外下载 Chromium；不使用 Agent 或模型服务。Ego 可在设置中作为兼容选项切换。

推荐通过 Skill 一次性部署：让 Agent 阅读 `references/local-assistant.md`，运行 `scripts/setup_desktop.py` 预检，补齐缺少资源后加 `--apply`。它会将应用复制到 Skill 目录之外并建立桌面入口；以后不用再次调用 Agent。已有依赖目录可通过 `--deps` 直接复用，不需要复制或重复安装。

```powershell
python -m pip install -r requirements.txt
pythonw app.pyw
```

也可双击 `启动助手.vbs`，它默认查找当前用户目录下的 Python 3.12。其他安装位置可自行建立指向 `pythonw.exe app.pyw` 的快捷方式。FFmpeg/ffprobe 应在 PATH 中；Chocolatey 安装会自动解析到真实程序，拒绝使用会弹窗的包装器。

在“设置”中指定已有的 SenseVoice 中文 int8 模型目录（含 `model.int8.onnx`、`tokens.txt`）。也会查找 `SIYUAN_MODEL_HOME`、用户主目录的 `models/` 和本目录的 `models/`。模型不会自动下载。可复用 Skill 已有依赖到 `vendor/`，不会修改原环境。

可选 Whisper：安装 `faster-whisper`，在设置中选择已有模型目录和 Whisper 模式；CUDA 可用时使用 float16，不兼容时保留断点转 CPU int8。默认优先现有 SenseVoice CPU 模型，最多 6 线程。

1. 打开助手，在助手打开的 Chrome 学校页面自行登录，再刷新课程。
2. 选择课程，勾选回放，点击“开始 / 继续”；也可粘贴学校回放入口链接。
3. 完成后点“打开成果”。每节生成纯文字 TXT、时间戳 TXT、SRT、JSON。

默认保存到 `文档/思源课堂文字稿/课程/日期/时间_回放编号/`。暂停保留音频分片和识别断点，重开后继续。失败任务选中后重试；移除队列不删除缓存或成果。SRT 使用音频分段起止时间，不是逐字强制对齐。

Chrome 会话保存在助手的 `data/chrome-profile/`，首次需登录，过期后重新登录；不读取你平时使用的 Chrome 配置或 Cookie。暂停和关闭仅清理助手专属 Chrome 进程，不关闭其他 Chrome 窗口。关闭或重试后可重新打开专属窗口。

## 复用经验与边界

- 从实际学校课程列表、分页和播放器读取信息，不猜回放编号；临时媒体链接只在管道内传递，不写队列或成果。
- 校验音频实际时长，提前中断不标完成；自动模式可尝试另一音轨，各自缓存，不混拼不同时间基准。
- FFmpeg 解码到 PCM，避免 PyAV 版本兼容问题。连续分段识别，不按 VAD 丢弃整段声音，不做摘要或 AI 修订。
- 所有后台进程无窗口。每项任务独立 Windows Job，暂停、关闭或 GUI 退出时清理自己的进程树，不按全局进程名终止其他项目。
- 学校登录、验证码和疑难词听校仍需本人完成；机器稿有错词，不能当作人工听校定稿。学校页面变动可能需要适配。

`data/` 保存队列、浏览器会话引用、音频和断点，`vendor/`、模型、课堂成果均不随源码分发。升级时保留这些本机资源。媒体工作进程不继承代理变量，不修改系统代理。

## 验证

Skill 配置链路另行验证了标准 ZIP 包包含桌面源码，从解压后的包执行配置器，复用本机已有模型和依赖部署到独立目录，生成的桌面入口实际启动 GUI 并读取真实课程。配置与升级测试验证预检不写文件、保留队列与设置、缺少资源不半安装、拒绝覆盖其他目录或桌面入口。安装成功不自动等于新电脑完成真实课程端到端验收。

```powershell
python -m unittest discover -s tests
```

真实验收：2026-12-04 Chrome 后端由本人登录后，实际读取 10 门课程、指定课程 28 条回放和两路媒体。以一节约 60 分钟完整回放重新完成音频提取、本地 SenseVoice CPU 识别及四种导出，音频 3599.98 秒、143 段、13310 个识别字符，本机耗时约 223 秒。另验证专属会话重开、浏览器取消与重连；不是仅换界面标签或复用 Ego 的验收结论。

原 Ego 兼容后端此前用两节完整回放合计约 2 小时生成 8 个文件，验证提取从约 1978 秒续跑、识别从约 2420 秒续跑、音轨提前结束后的切换及已完成任务缓存复用。课堂媒体、逐字稿和账号信息不提交仓库。

GPU 仅用已有 Whisper small 在真实 30 秒片段验证；没有宣称整节 GPU 验收。学校登录复用已有本人会话，未测试退出账号后的验证码流程。新融合界面的勾选、筛选、设置、缓存重导出及小窗口布局另行做针对性验证，不重复下载课堂。
