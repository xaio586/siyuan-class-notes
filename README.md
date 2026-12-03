# 思源课堂笔记 · Siyuan Class Notes

面向支持技能的 AI agent：根据课程名、日期、回放链接或截图，定位本人有权访问的西安交通大学思源学堂回放，生成单节课堂学习页面。

![课堂纪要、双路视频与时间轴示例](docs/images/classroom-example.png)

> 用户提供的课堂页效果截图。截图含课堂示例；技能包不含该回放、音轨或完整课件。

## 新用户：复制给你的桌面 AI

```text
https://github.com/xaio586/siyuan-class-notes
帮我安装这个 skill，我要用。请先读 INSTALL.md，完成环境检查和视频更新扩展配置，再打开思源学堂让我登录。
```

**[从零安装与使用教程](INSTALL.md)**：包含各平台入口、Python/ffmpeg、学校登录、Edge/Chrome 扩展安装、本机服务启动和加载失败排查。

**[桌面平台适配表](references/platforms.md)**：Codex、Cursor、Kimi Code/Work、DeepSeek Harness、千问办公；豆包使用自定义 Skill 入口。ChatGPT 依当前会话工具能力判断。已完成本地安装器/包结构检查，尚未逐客户端实测整节回放。

仅在学校网页打开视频，不会自动接通课堂页。网页“更新视频”需要同机本地服务与同一 Edge/Chrome 的扩展；详见教程第 3、5 节。

## 使用示例

> 把人工智能原理某月某日的回放整理成纪要，提取电脑路课件，生成学习页面。

> 这张截图对应的课堂，请整理重点公式和例题，并导出课件 PPT。

## 页面能力

- 左侧纪要、逐字稿和课件原图，右上视频，右下时间轴。
- 五种配色：深海蓝、纸白、暖米、墨绿、浅紫；点击色卡切换并记住选择。
- 拖动左右及上下分隔线调整三个卡片尺寸，记住布局并支持重置。
- 根据每节真实回放检测电脑路，不按课程名一律排除。
- 稳定课件截图导出为图片型 PPTX，保留原始图像和时间备注。
- 重点打印页可另存 PDF；平板 HTML 可内嵌音频和图片。
- 可选 Edge/Chrome 扩展用于从原回放重新获取临时媒体地址，保持更新视频入口。

## 安装

把本仓库克隆或下载到 agent 的技能目录，文件夹名为 `siyuan-class-notes`，确保 `SKILL.md` 在该文件夹根目录。Codex 通常使用 `~/.codex/skills/siyuan-class-notes`。其他支持 SKILL.md 的平台按其技能导入方式安装。

宿主需要文件读写、命令执行和授权浏览器访问能力。纯聊天或仅上传提示词的平台不能仅凭安装本文件夹完成媒体处理。详见 [移植说明](references/portability.md)。

Python 3.10+ 和 ffmpeg/ffprobe 为运行基础。依赖按需安装：

```bash
python -m pip install python-pptx Pillow
# 需要本地转录和稳定帧提取时：
python -m pip install faster-whisper opencv-python numpy
```

转录模型路径由使用者环境提供，不打包模型权重；整理内容使用宿主当前 agent，不要求 Codex CLI。完整流程见 [SKILL.md](SKILL.md) 和 [运行说明](references/runtime.md)。

## 视频更新与运行

```bash
python scripts/serve_lesson.py --root /path/to/output-parent --lesson LESSON_ID
```

服务仅监听 `127.0.0.1:18768`，直接进入指定课堂页。可选扩展位于 `extension/`，使用 Edge/Chrome 的“加载解压缩的扩展”安装。学校登录由用户完成，临时地址只保存在会话内存，不写入笔记或导出包。

## 质量边界

这是单节课堂技能，不包含课程列表工作台或作业同步。机器转录可能有错；截图脚本输出候选图，需要 agent 逐页核查公式、动画和重复画面。不能将候选帧数量视为完整 PPT 页数。PPTX 为图片型课件，并非原始可编辑文稿。

双路时间偏移需核对后才能视为同步；听不清的数字和板书不补编。重点与例题必须有来源依据，概念辅助举例不进入重点。

学校网站变化、宿主工具能力和登录状态都会影响媒体获取；未对所有 AI 平台完成端到端验证。后台/脚本测试不等同于真实学校回放验证。

## 仓库范围

包含技能说明、通用模板、脚本、浏览器扩展和用户提供的首页效果截图。不包含课堂视频、完整课件素材、转录文本、账号凭证或模型缓存。
