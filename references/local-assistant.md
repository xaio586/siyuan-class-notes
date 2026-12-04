# 附带功能：一次配置，本地转录

用户下载完整 Skill 后，`desktop/transcriber/` 即包含桌面程序源码。Agent 只负责首次配置和必要排障，不在日常提取与识别链路中。不要现场从头生成另一份应用；固定操作使用 `scripts/setup_desktop.py`。

## 配置与交付

1. 核对当前为本机 Windows，能运行 Python/Tk、Playwright 和已安装的 Google Chrome。默认不需要 Ego，也不要求安装扩展或下载 Playwright Chromium。使用现有 Python、FFmpeg/ffprobe、本地 SenseVoice 或 Whisper 模型及依赖，不重复下载模型。原 Skill 使用的 `--deps` 目录可直接传给配置器。没有模型/依赖时先如实报告缺少项，再按用户授权准备；配置器本身不联网、不自动下载或安装第三方软件。
2. 先运行配置器预检。参数只填实际已存在的路径；省略值会发现 PATH、常见模型目录，更新时保留原设置。

```text
python scripts/setup_desktop.py --sense-model "已有模型目录" --deps "已有依赖目录"
python scripts/setup_desktop.py --sense-model "已有模型目录" --deps "已有依赖目录" --apply
```

可使用 `--whisper-model`，以及 `--python`、`--chrome`、`--ffmpeg`、`--ffprobe`、`--output` 指定实际资源。Ego 用户可显式选择 `--browser ego --ego "工具路径"`，默认 Chrome 不检查 Ego 是否安装。依赖已在 Python 环境中时不需 `--deps`。SenseVoice 模型含 `model.int8.onnx`、`tokens.txt`，Whisper 模型含 `model.bin`。可用 `--reuse-config` 显式复用已有助手的本机配置；不读取学校 Cookie。

3. 默认复制到 `%LOCALAPPDATA%/SiyuanTranscriber`，建立桌面的 `思源学堂课堂转录助手.vbs`。可用 `--app-dir`、`--desktop-dir` 指定位置。应用放在 Skill 目录之外，Skill 更新或 Agent 关闭不影响日常运行。重复执行只更新程序源码，保留队列、音频、识别断点、已有模型和成果；遇到非本工具目录或同名第三方桌面入口拒绝覆盖。
4. 双击生成的入口，默认在助手专属 Chrome 窗口由本人完成学校登录，再刷新课程。登录保存在 `data/chrome-profile/`，与日常 Chrome 用户目录隔离，不复制 Cookie、不要求开放调试端口。用一节本人有权访问的真实回放验证提取、识别及四种导出后再称已端到端可用。预检的 `end_to_end_verified: false` 不代表故障，也不是验收通过。
5. 交付桌面入口及成果目录，并说明日常“打开助手 → 选择课程/粘贴链接 → 开始 → 打开成果”。不需要 Codex 或其他 Agent 常驻，不调用模型 API。暂停/继续、失败重试均在本地界面完成。

## 更新与边界

更新 Skill 后，关闭正在运行的助手，再运行同一配置命令加 `--apply`，更新独立应用。保留模型所在目录，助手引用已有文件而不复制大模型。Python、模型和 `--deps` 最好位于 Skill 目录之外；若引用了技能内部资源，技能更新移动旧目录后需重新指定有效路径，不能承诺内部资源路径永久有效。配置器不迁移旧助手的任务缓存；若已有旧版，保留旧目录，不删除成果，避免将“资源复用”误称为任务记录已经迁移。

当前是 Skill 附带的源码部署功能，不是自包含安装包，也不保证任意系统或浏览器可用。没有本地文件/执行权限的云端聊天无法替用户创建桌面应用。Chrome 通过固定的 Playwright 程序操作，不使用 Agent；学校网页变动时可能需要维护。学校登录、验证码和疑难词校对仍由用户处理；机器稿不等同于人工核准逐字稿。不含摘要、课件或笔记整理功能。
