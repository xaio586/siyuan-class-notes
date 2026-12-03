# 从零安装：给 AI 的入口，也是新用户操作指南

## 1. 直接把这句话发给你的桌面 AI

```text
https://github.com/xaio586/siyuan-class-notes
帮我安装这个 skill，我要用。请先阅读仓库 INSTALL.md，识别当前客户端，
安装完整技能、检查运行依赖并引导我配置视频更新扩展，随后打开思源学堂让我登录。
不要只下载 SKILL.md，也不要在缺少工具时声称已经安装成功。
```

适用于具备本地文件、命令执行和授权浏览器能力的 Agent/Work 模式。第一次安装依赖、加载扩展和学校登录可能需要你确认；技能不会绕过这些确认。支持路径见 [平台表](references/platforms.md)。普通聊天模式需要切换到有工具的工作模式。

## 2. AI 应执行的安装步骤

1. 将完整仓库下载/克隆到用户指定的本地目录。GitHub 的 `Code → Download ZIP` 也可；解压后根目录应包含 SKILL.md、scripts、assets、references、extension。
2. 读取 references/platforms.md，识别真实宿主名称和工具。找到 Python 3.10+，没有则引导安装 Python；Windows 可用 `py -3.11 --version` 检查已安装的版本。不要调用旧 Python 3.7。
3. 使用下面的安装器，平台名可为 codex、cursor、kimi、deepseek-harness、qwenwork。先预览目标，再执行。豆包和其他平台使用其自定义 Skill 导入入口或经客户端确认的 `--skills-dir`；不伪造路径。

```bash
python scripts/platform_setup.py install --platform deepseek-harness
python scripts/platform_setup.py install --platform deepseek-harness --apply
python scripts/platform_setup.py doctor --platform deepseek-harness
```

重复安装添加 `--update`，旧版本会备份。成功复制后，让客户端在新会话中确认能发现 `siyuan-class-notes`。Kimi Code 可用 `/skill:siyuan-class-notes`。Kimi Work/豆包的 ZIP 导入可使用下面生成的标准技能包；如果没有导入入口，报告当前版本限制，而不是自动当作已支持。

```bash
python scripts/platform_setup.py pack --platform doubao --out siyuan-class-notes-skill.zip
```

4. 在实际执行脚本的同一 Python 环境检查并安装依赖。ffmpeg 和 ffprobe 必须可执行；仅安装 Python 包 `ffmpeg` 不等于安装了这两个程序。转录模型单独下载/指定目录，不包含在技能包内，初次准备可能需要较长时间。

```bash
python -m pip install python-pptx Pillow faster-whisper opencv-python numpy
ffmpeg -version
ffprobe -version
```

需要 ASR 的 Agent 应从官方模型来源准备兼容 faster-whisper 的模型，确认可用后再转录。不要把“依赖装好了”当作“模型已下载”。若宿主自带可靠的带时间转录能力，可按文件契约复用，不强制重复下载模型。

## 3. 安装视频更新扩展（一次性）

这是让生成的课堂页能自行“更新视频”的连接层，支持 **Edge 或 Chrome**。AI 使用自己的浏览器获取课堂素材可以不依赖此扩展；但现有网页更新按钮依赖它。

1. 保留解压后的完整技能目录，不要装完就删掉。扩展路径是其中的 `extension` 文件夹，里面有 manifest.json。
2. Edge 地址栏打开 `edge://extensions`；Chrome 打开 `chrome://extensions`。
3. 打开“开发人员模式”，选择“加载解压缩的扩展程序”，选中 **extension 文件夹**（不是 ZIP，也不是技能根目录）。
4. 确认“思源课堂回放连接”扩展启用，并允许访问思源学堂和本机课堂页。若浏览器显示错误，先解决错误再继续。
5. 用**这个装了扩展的同一个浏览器**打开 https://lms.xjtu.edu.cn/user/index#/ ，完成学校登录。账号密码仅输入学校登录页。

扩展更新后：在扩展管理页点“重新加载”，再刷新课堂页和学校回放页。Edge 中装扩展、却在 Chrome 或 AI 内置浏览器中看回放，不构成同一个连接会话。

## 4. 指定回放并生成课堂页

安装完成后直接告诉 AI：

```text
把人工智能原理 11 月 25 日 10:10 的回放做成纪要。
逐节检测电脑路，有就抓取并审核 PPT，没有就整理老师讲解。
```

也可以附录播列表截图或实际回放链接。课程重名/日期不明确时，AI 会让你选择具体候选；截图只用于定位，不能凭截图编造整节纪要。

AI 按 SKILL.md 流式处理音轨和截图，核对重点、公式和例题，生成 OUTPUT_PARENT/LESSON_ID/index.html。**不要下载完整回放视频**。单节回放可能需要较长处理时间；转录完成不代表公式/PPT 已审核。

## 5. 启动本机服务并真正接通视频

AI 生成页面后，应在**你正在使用浏览器的同一台电脑**启动服务（把路径和 ID 替换成实际值）：

```bash
python scripts/serve_lesson.py --root "/path/to/output-parent" --lesson LESSON_ID
```

1. 保持服务运行，在装了扩展的 Edge/Chrome 打开 `http://127.0.0.1:18768/LESSON_ID/index.html`。不要双击 index.html 用 `file://` 打开后期待在线更新。
2. 点击课堂页“更新视频”。它会打开对应的学校原回放。
3. 在新开的学校页面完成登录，等待播放器加载；必要时手动点播放。不要立即关闭该页。
4. 回到课堂页，等待提示更新结果，再点击播放。确认实际画面出现，尝试一个非零时间戳；双路分别检查。
5. 成功后临时媒体地址只保存在服务会话中。关闭服务或学校链接过期后，需要再次启动服务并点击“更新视频”。

**验收以实际能播放为准**：安装器检查通过、能打开学校首页、看到回放封面都不等于接通。如果扩展无法识别该校播放器，会超时并提示失败，不应报告更新成功。

## 6. 常见卡点

| 现象 | 检查/处理 |
| --- | --- |
| 本机地址打不开 | 确认服务终端无报错；18768 端口未被另一节旧服务占用；服务在本机而非云端沙箱 |
| 提示没有扩展/无法连接 | 扩展启用；课堂页和学校页在同一浏览器；安装/重载扩展后刷新两个页面 |
| 学校能播放，课堂页仍失败 | 从课堂页点“更新视频”重新打开对应回放；留着新开的回放页等播放器加载，避免仅打开一个无关旧标签 |
| 需要重新登录 | 在更新按钮打开的学校页登录，然后等待媒体加载；不要把登录信息发给 AI |
| 更新后只有老师路 | 等电脑路加载；由 AI 核实“没有”和“暂未识别”两种状态，不能按课程名判断 |
| 仍然超时/链接读不到 | 保留错误提示和播放器截图交给 AI排查；不要找学校页面不存在的“复制视频地址”菜单 |
| AI 在云端，浏览器在本机 | 两边的 127.0.0.1 不是同一台机器；需改为本地执行，不要将课堂服务开放到公网 |
| 平板离线 HTML 无法更新原视频 | 这是离线音频/文字/课件版；原视频须登录学校，桌面扩展不会随 HTML 一起安装 |

## 7. 页面使用

- 左侧切换课堂纪要、逐字稿和课件原图；点击时间回听。
- 拖动中间竖分隔条调宽度，拖动右侧横分隔条调视频/时间轴高度；“重置布局”恢复。
- 顶部色卡切换深海蓝、纸白、暖米、墨绿、浅紫，浏览器记住选择。
- “导出重点 PDF”打开打印页，选择另存为 PDF；“导出课件 PPT”为截图型 PPTX，不是源 PPT。
- “导出平板网页”需要先生成离线版；包含压缩音频和图片，不包含整段视频或认证地址。

AI 交付时说明哪些步骤实际验过、哪些仍待用户验证。不要把结构检查结果描述成所有客户端实测通过。
