# 移植与安装

新用户先读 [从零安装](../INSTALL.md)；桌面端具体目录、能力检查与浏览器连接见 [平台适配](platforms.md)。

将 ZIP 解压，保留 `siyuan-class-notes/SKILL.md` 及同级 scripts、assets、references、extension。
- Codex：放入其技能目录中的 siyuan-class-notes 文件夹。
- 支持 SKILL.md 的其他 agent：按该平台的技能目录/导入方式安装整文件夹。
- 仅支持提示词上传的平台：可读取 SKILL.md 作为工作说明，但如果没有浏览器、文件读写和命令执行能力，不能独立完成回放获取及媒体处理。这不等同于已安装可执行技能。

示例请求：
- “把人工智能原理 2026-11-25 10:10 的回放做成课堂纪要。”
- “把这张截图对应的回放整理成学习页面，提取电脑路 PPT。”
- “更新这节课的回放连接，保留纪要。”
- “把已抓取的课件导出成 PPT。”

依赖按需安装：`python -m pip install python-pptx Pillow` 用于 PPT；`python -m pip install faster-whisper opencv-python numpy` 用于语音/图像。ffmpeg 需在 PATH；ASR 模型另行提供。使用宿主当前模型完成笔记与视觉核查，不依赖 Codex CLI、用户特定缓存目录或某个模型厂商的密钥。

请按 [Google Chrome](../INSTALL.md#google-chrome) 或 [Microsoft Edge](../INSTALL.md#microsoft-edge) 教程加载扩展。支持更新指定回放和收取已打开的思源学堂录播列表和在线学习平台课程、回放。按宿主的安装授权规则由用户确认/操作。服务退出后网页中的在线回放无法通过代理继续加载，重启服务后需更新临时地址。

PPT 导出使用截图原图构成页面，不恢复源 PPT 的可编辑文字、动画和母版；若需要可编辑重建，应作为单独请求。
