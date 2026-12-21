# 课堂音频提取

适用于本人有权访问的课堂回放。保留原有浏览器扩展入口。音频步骤只用 Python 标准库和支持 libopus 的 FFmpeg、ffprobe，无需配置语言模型。

## 如何选择音源

| 播放器可用轨道 | 音源 | 时间基准 |
| --- | --- | --- |
| 老师路和电脑路 | 老师路 | 按原流程校准两路偏移 |
| 仅老师路 | 老师路 | 老师路起点，电脑路仍待确认 |
| 仅电脑路 | 先检查是否同时含视频和音频，再提取电脑路原声 | 同一录播起点，偏移为 0 |
| 没有可识别的轨道 | 提示检查登录和播放器 | 不生成音频 |

浏览器批处理取得第一路后继续等候另一路，最多再等 45 秒，总计不超过 3 分钟。若只有电脑路且检测不到音视频流，任务会给出具体提示。存在音频流也可能录到了静音，建议抽听开头、中间和结尾。未识别的标签不按列表顺序猜测。

## 只需要音频

使用已有本机服务中已同步的课次。下面的 42 是示例编号。请使用独立输出目录，避免覆盖已转录课次的音频。仅电脑路时不要设置 SIYUAN_TEACHER。

```sh
unset SIYUAN_TEACHER
export SIYUAN_COMPUTER=http://127.0.0.1:18768/media/42/computer
python scripts/process_replay.py audio --out output/42
```

成功时生成单声道 Opus 文件 audio.ogg，音频送入编码器前重采样为 16 kHz。audio-status.json 记录 complete 和 source（teacher 或 computer）。失败时以 complete=false 为准，旧音频保留。整理单路课件时保留该状态文件，生成的课堂页会使用同一时间轴。

## 可选的 XJTUToolBox 接口

如果宿主已有获授权的 [XJTUToolBox](https://github.com/yan-xiaoo/XJTUToolBox) LMS 客户端，可以直接复用其回放列表。适配器只接收已有的 replay_videos 字段，不接管登录。先启动本项目批处理服务并将目标课次加入队列，确认状态为等待连接。以下代码在仓库根目录由宿主调用。

```python
from scripts.replay_api import submit_replay

def connect(lms, activity_id):
    detail = lms.get_activity_detail(int(activity_id))
    return submit_replay(activity_id, detail.get('replay_videos') or [])
```

适配器识别 INSTRUCTOR 和 ENCODER，优先使用 play_url，缺失或格式不符合要求时检查 download_url。仅接受学校子域的 HTTPS 地址。单独的 ENCODER 若被标为静音则拒绝提交。返回值为已提交的轨道名，实际提取结果请查看队列。此入口会启动现有队列配置的后续步骤。若只需音频，请使用上面的 audio 命令。

遇到授权过期请在原客户端重新登录。接口未给出可用轨道时，可切回扩展手动同步。请勿打印回放响应、临时地址或登录信息。本项目没有复制第三方客户端代码。
