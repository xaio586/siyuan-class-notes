# 桌面宿主适配

核实日期：2026-12-03。安装路径/包结构依据下列官方资料；本仓库的安装器和产物已做本地测试，不代表在这些客户端完成了真实学校登录及整节处理。

## 同一个链接安装

用户把仓库 URL 发给你并请求安装时，先读仓库根目录 INSTALL.md。不要只下载 SKILL.md；scripts、assets、references、extension 必须一起保留。默认用当前宿主模型整理，不引入厂商 API Key，不另起 Codex CLI。

| 宿主 | 入口与安装方式 | 首次运行注意事项 |
| --- | --- | --- |
| Codex | `platform_setup.py install --platform codex --apply` | 复用授权浏览器；登录由用户完成 |
| Cursor Agent | `--platform cursor`，安装到 `~/.cursor/skills/siyuan-class-notes` | 需要 Agent 文件/终端工具；检查浏览器工具是否已连接 |
| Kimi Code Desktop | `--platform kimi`，安装到 KIMI_CODE_HOME/skills 或 `~/.kimi-code/skills` | 新会话用 `/skill:siyuan-class-notes`；不是普通聊天模式 |
| Kimi Work | 使用其 Skill 导入/从 GitHub 安装入口，或让本地 Agent 读取完整仓库 | Work 与 Code 不强行视为同一安装路径；以当前客户端识别结果为准 |
| DeepSeek Harness | `--platform deepseek-harness`，安装到 DSH_HOME/skills 或 `~/.dsh/skills` | 使用官方本地 Skill 发现机制；无需额外造一个执行插件，宿主需启用 skill/filesystem 与浏览器能力 |
| 千问办公 QwenWork | `--platform qwenwork`，安装到 `~/.qwenworkcn/skills` | 是千问办公桌面端，不能等同普通千问聊天；使用本地执行环境 |
| 豆包桌面工作环境 | 优先当前客户端的自定义 Skill ZIP 导入；若 Agent 能确认技能目录，用 `--platform doubao --skills-dir 已确认的目录 --apply` | 不猜隐藏路径；标准 Skill 包不等同商店插件，不自动提审/上架 |
| ChatGPT 桌面 | 当前会话若提供本地技能安装/文件/终端/浏览器工具，使用其确认的技能目录 | 没有这些工具时不声称已安装，使用已有材料交接；不要把 Codex 路径当成 ChatGPT 路径 |

命令中的 `--platform ...` 省略部分与第一行相同。安装器默认只报告计划，加 `--apply` 才安装；更新加 `--update`，自动将旧目录备份到技能目录外。

## 执行前能力协商

1. 读取安装包根目录 platform.json（如有），识别宿主。运行 `python scripts/platform_setup.py doctor --platform 对应名称`。检查包括本机 18768 端口的课堂服务状态。学校登录、客户端工具权限、浏览器扩展握手仍需分别验证。
2. 由宿主实际检查文件读写、命令执行、图片查看、授权浏览器和用户选择的输出目录。安装缺失依赖时遵守宿主权限规则。使用检测到的 Python 3.10+，不能假定 PATH 中的 `python` 是新版。
3. 若完整能力齐全，按用户选择进入思源学堂 https://lms.xjtu.edu.cn/user/index#/ 或在线学习平台 https://class.xjtu.edu.cn/ ，使用宿主的登录接管流程，随后定位用户指定回放。不要要求用户复制学校网页不存在的“视频地址”。
4. 浏览器与终端可能位于不同机器/容器。用同一执行环境读取媒体；本机 Edge 扩展无法连接云端 `127.0.0.1`。无法连通时报告具体限制，不开放公网服务绕过。
5. 如缺浏览器，只能处理已有授权音频/截图/转录；如缺命令执行，只交付基于已有材料的内容草稿，不能假称已转录/生成播放器。图片不可查看时，公式/PPT 审核状态须保留“未核查”。
6. 一次完整成功应确认：具体回放、语音覆盖、电脑路判定、选图/公式证据、页面实际存在、非零时间跳转。更新视频另验扩展握手、过期地址替换与播放位置恢复。把本地测试与客户端实测分开报告。

## 浏览器连接

抓取素材使用宿主授权浏览器，不限 Edge。网页的“更新视频”目前由本地 18768 服务与本包 Edge/Chrome 扩展完成。安装器不自动控制浏览器、不静默安装扩展；宿主应引导用户一次性在 `edge://extensions` 或 `chrome://extensions` 加载 extension 文件夹。宿主内置浏览器未必能加载扩展。只打开离线 HTML 或纯聊天模式不会获得自动更新能力。

## 官方依据

- [Kimi Work 与技能](https://www.kimi.com/en/help/kimi-work/overview)、[Kimi Code 技能目录](https://www.kimi.com/code/docs/en/kimi-code-cli/customization/skills.html)
- [Cursor Skills](https://cursor.com/docs/skills)
- [DeepSeek Harness 技能发现目录](https://deepseek-harness.github.io/deepseek-harness/en/reference/subsystems/skills)
- [千问办公技能](https://docs.qwenwork.cn/features/skills)
- [豆包 Skill 接入](https://open.doubao.com/document/doubao-developer-guide/skill-integration-guide)、[豆包插件与 Skill 的区别](https://open.doubao.com/document)

版本/企业权限可能改变安装入口；以当前应用实际提供的入口为准。没有完成平台商店审核，也没有给普通聊天客户端添加系统工具的能力。
