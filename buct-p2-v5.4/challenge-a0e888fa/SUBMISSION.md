# 好任务
同一受试者多次访视，合并时容易把正常复测当成冲突。混合质量单位还可能让均值相差千倍。

# 好作品
先按 SKILL.md 确认交付约束，在工作副本中执行 python /skills/weekly-skill/analyze.py input rules.json fresh_dir。混合单位须先从数据字典确认比例。示例 {"key":["subject","visit"],"value":"mass","unit_field":"u","unit":"g","unit_factors":{"mg":0.001,"g":1}}。先按原始整行识别冲突，在目标单位上做边界检查。单位未知时隔离，逐行查 units.csv。仅支持正比例，禁止与 scale 叠用。复合键只标识记录，不能证明样本独立，不能用于 Welch。 开启 dedup 要有依据，stop 设为 clean 可仅清洗。将 lineage.csv、quarantine.csv 与原表按源行核对。

# 好效果
在两行模拟记录中，旧版接受配置却原样保留 1000 mg，新版写成 1.000 g 并保留换算依据。将 578 条纵向记录改成混合单位再增补 7 条压力样本，CSV 和 SQLite 均保留 580 行、合并 1 行、隔离 4 行。以上为本地脚本与前一版的对照，未测平台智能体得分。
