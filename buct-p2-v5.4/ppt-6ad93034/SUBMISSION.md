# 好任务
同页重复文案、表格和备注可能各有不同用途。全局替换容易误动需要保留的上下文。

# 好作品
先按 SKILL.md 确认交付约束，在工作副本中执行 python /skills/weekly-skill/slides.py input.pptx plan.json output.pptx。在 edits 项用 page、id 和 before 明确对象，必要时加从 1 开始的 paragraph 消除重复。after 对应原有文字段，cell 按零起算。先检查旧值，再看 proof.json 的 diff、objects_checked 和 review_values。回读后只允许目标文字段的文字及获准字号变化。检查范围是页内顶层对象 XML 与现有备注，另查母版、媒体和播放效果。

# 好效果
同一六页稿中人为放入两段相同文案，旧版报歧义，新版只更改第二段并核对第一段保留。指定不存在的段落会停止。表格、备注和跨格式替换另有对照。以上为本地脚本与前一版的对照，未测平台智能体得分。
