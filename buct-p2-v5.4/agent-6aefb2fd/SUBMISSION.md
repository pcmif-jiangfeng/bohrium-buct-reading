# 好任务
从数据库到报告的每一步都可能改变分母。尤其当单位混用时，图表可以彼此一致却一起偏离源数据。

# 好作品
先按 SKILL.md 确认交付约束，在工作副本中执行 python /skills/weekly-skill/analyze.py input rules.json fresh_dir。混合单位须先从数据字典确认比例。示例 {"key":["subject","visit"],"value":"mass","unit_field":"u","unit":"g","unit_factors":{"mg":0.001,"g":1}}。先按原始整行识别冲突，在目标单位上做边界检查。单位未知时隔离，逐行查 units.csv。仅支持正比例，禁止与 scale 叠用。复合键只标识记录，不能证明样本独立，不能用于 Welch。 SQLite 输入增加 table，plot 设为 true 后串联读表、清洗、汇总、绘图、报告。检查 stages.json 中 completed 与 requested_steps，再用 ledger.csv、marks.csv 回查 report.html。

# 好效果
旧版拒绝逐行换算配置。对 578 条纵向记录变换单位并增补 7 条边界记录后，两种输入均完成五步，报告保留 580/585，逐行核对 580 个点和目标单位。未将访视当作独立样本检验。以上为本地脚本与前一版的对照，未测平台智能体得分。
