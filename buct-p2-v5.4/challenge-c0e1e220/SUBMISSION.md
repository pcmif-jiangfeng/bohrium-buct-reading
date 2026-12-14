# 好任务
多组实验常要同时回答分布有无差异、哪组更高和差异有多大。重复测量或挑选最小 p 值会误导结论。

# 好作品
先按 SKILL.md 确认交付约束，在工作副本中执行 python /skills/weekly-skill/analyze.py input rules.json fresh_dir。只有不同组确为独立单位、目标为分布比较时才用 {"value":"y","key":"id","group":"arm","independent":true,"design":{"method":"ranks","levels":["A","B","C"]}}。SciPy 计算 Kruskal–Wallis 与全部双侧 Mann–Whitney 比较，组对按 levels 排序，Holm 校正。查 design.json 和 contrasts.csv 的中位数、四分位距、并列值、校正 p 与 Cliff δ。δ 正值表示首组更常取较大值。每组至少 5 个单位，小于 10 且有并列时停下改选置换方案。分布形状不同不能直接解释为中位数差。

# 好效果
旧版不支持此设计。用 warpbreaks 的 54 行按张力作方法演示，三组对的效应量逐对枚举核对，另用每组 5 行无并列数据验证精确 p 等于 2/252。该演示未控制羊毛因素，不能解释为张力的独立因果效应。以上为本地脚本与前一版的对照，未测平台智能体得分。
