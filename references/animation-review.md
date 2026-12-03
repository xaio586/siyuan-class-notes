# PPT 动画状态审核

不能把“画面停住过”当成“这一页已经完整”。旧版本采用全图平均变化阈值，会漏掉局部新增文字/公式；固定延迟 6 秒补抓也不可靠，已移除。

## 候选阶段

`process_replay.py frames --out OUTPUT --sample-fps 2` 保留每个稳定阶段的最后一帧，默认每秒采样 2 次、连续至少 2 个采样点稳定才收录。用局部连通变化检测小块内容，而不是要求整页大幅改变。图片是原始分辨率的原帧；640×360 缩略图仅用于比较。

输出 slides.json（完整候选列表）和 slide-states.html（时间顺序对照页）。每条包含 `t`（阶段开始）、`end_t`、`capture_t`（阶段末尾原图时刻），均是电脑路秒数。候选列表不等于实际 PPT 页数，也不等于已完整展开。每次运行使用独立文件名，保留旧截图并备份旧候选列表。

## 必须逐页对照

1. 结合标题、布局、页码与内容判断同一页的多个动画状态，不能仅凭图片相似度或时间相邻合并。
2. **累加展开**：对照所有阶段，确认最终文字、图示、小字公式都出现，选信息完整且清晰的一帧。注意最后一帧可能已经开始退场。
3. **替换/隐藏**：如果后面会隐藏前面条件、解题步骤或图示，保留多个必要状态，标成“第 X 页 · 步骤 1/2”。不能用“最后一帧”替代所有步骤。
4. 动画短于采样间隔、翻页过快、渐隐、动态背景等仍可能漏检。若对照图看不出完整过程，回到对应电脑路区间查看/提高采样率。未核实的标 partial，不声称完整，也不凭语音重画缺失公式。
5. 比较时暂忽略缩略图左上角 240×14 区域以避开录播时钟；该区域若确实含动画内容，必须单独目视核查。底部公式不屏蔽。鼠标移动可能产生额外候选，审核时去重，不以候选数量代替完整性。

## 确认选图

Agent 写出 `slide-selection.json` 数组。每个保留状态有独立 id、title、image、课堂时间 t、animation_review 和 review_note。例如（替换成实际证据，不复制虚构时间）：

```json
[{"id":"slide-12-final","title":"Q-learning 更新式","image":"frames/state-RUN-00024.png","t":3210,"animation_review":"complete","review_note":"已对照本页三个阶段，最后保留状态包含右下角更新式；下一状态开始换页。"}]
```

animation_review 为 complete / partial / multi-state。课堂时间使用已校准的偏移换算；未校准不能把电脑路秒数当成老师路秒数。对于保留多阶段的页面，每个状态分别填证据。

```text
python scripts/refresh_slides.py --out OUTPUT --selection OUTPUT/slide-selection.json
python scripts/export_slides.py --out OUTPUT
python scripts/build_lesson.py --out OUTPUT
python scripts/export_tablet.py --out OUTPUT
```

选择器验证引用的候选存在、记录审核状态并备份 lesson.json，不覆盖 slides.json 候选历史。它检查记录格式，**不能代替视觉审核或证明 AI 的判断正确**。换图后重新核对纪要中的公式，更新 PPT、网页和已有平板导出文件。没有重新提取/核查的历史课堂不会自动修好。
