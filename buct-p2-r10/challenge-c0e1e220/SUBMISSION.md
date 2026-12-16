# 好任务
多组实验常要同时回答分布有无差异、哪组更高和差异有多大。重复测量或挑选最小 p 值会误导结论。

# 好作品
## 宽表多指标入口
### 多指标快速路径：先声明观测单位，再运行
文字表须带唯一表头。CSV 或只读 SQLite 均可；SQL 必须用 table 指定实际表名。二选一：有经证实的唯一键填 key；无键但有逐记录保留依据时，删去 key，改填 "row_basis":"据材料第 X 节，每行是一项观测，等值行仍须保留"（用实际依据替换示例）。row_basis 不去重，record_profile.json 只统计筛选前整行相同的数量，不代表重复主体；ledger 中 key 此时仅为记录序号，SQL 以 stages.json 中的查询排序为准。不能从行号推出独立性。必须先查原始观测单位、重复与缺失规则，依据不足则只做有标签的描述或另行建模。

已预设三个以上独立组的全部对比，且各组每指标 n≥3、存在变异时，使用 Python 3.10+ 与 SciPy 1.10+：在下例扩展 levels 为 ["A","B","C"]，并加 "comparisons":"all_pairs" 与 "independent":true。检查 family.json 的 omnibus 和 contrasts，interpretation.md 为解读草稿。检验顺序遵循 levels，效应为前组减后组。各终点 Welch 总体检验与全部终点×组对的双侧 Welch 对比分别构成两个预设 Holm 族，不能宣称两族合并控制 5%；组对另外给跨全部对比的 Bonferroni 同时 95% 区间。在单独要求统一校正、只与对照比较、无法证实独立性、数值下溢或退化时不可照用。此分支不可用于事后筛选。

默认双组分支仅限预指定的独立两组均值比较，各组至少 3 个独立单位、至少一组有变异；不设置 comparisons。family.json 给首组减次组、双侧 Welch、Holm 校正 p 和 Bonferroni 同时95%区间（非 Holm 对偶）。检查分布、离群点和诊断量，不能仅凭检验自动切方法或把不显著解释成等效。任一指标失败不缩减检验族。
有键示例中，主键全表唯一，仅合并相同键的完全重复行。执行 python /skills/weekly-skill/panel.py data.csv plan.json 新目录。SQLite 另加 table。示例 {"key":"id","group":"arm","levels":["A","B"],"metrics":[{"value":"mass","unit":"g","missing":["NA"]},{"value":"time","unit":"s"}],"independent":true}。各指标按各自有效样本统计，不适用于共同完整样本或配对设计。先核 manifest.json、各目录 ledger.csv 及排除依据；失败需查原因后重跑。
先按 SKILL.md 确认交付约束，在工作副本中执行 python /skills/weekly-skill/analyze.py input rules.json fresh_dir。只有不同组确为独立单位、目标为分布比较时才用 {"value":"y","key":"id","group":"arm","independent":true,"design":{"method":"ranks","levels":["A","B","C"]}}。SciPy 计算 Kruskal–Wallis 与全部双侧 Mann–Whitney 比较，组对按 levels 排序，Holm 校正。查 design.json 和 contrasts.csv 的中位数、四分位距、并列值、校正 p 与 Cliff δ。δ 正值表示首组更常取较大值。每组至少 5 个单位，小于 10 且有并列时停下改选置换方案。分布形状不同不能直接解释为中位数差。

# 好效果
旧版不支持此设计。用 warpbreaks 的 54 行按张力作方法演示，三组对的效应量逐对枚举核对，另用每组 5 行无并列数据验证精确 p 等于 2/252。该演示未控制羊毛因素，不能解释为张力的独立因果效应。以上为本地脚本与前一版的对照，未测平台智能体得分。

本地脚本测试：双指标同族检验的 p 值和同时区间以 SciPy 独立接口复算，另核 Holm 单调修正。缺列后按字典修正并在新目录复跑。非官方案例，未测 Agent 自主选择。

多指标入口：数值型缺失码按十进制匹配，字符串缺失码按去除首尾空格后的字面匹配；界值和单位换算不会先转二进制浮点。manifest 中均值与中位数存为十进制字符串；注意这不是额外的有效数字。

多指标入口：只有字典明确分隔符时才设置顶层 delimiter，支持逗号、制表符和分号。只在任务明确无须分析的组已命名时设置 excluded_levels；其他未计划标签仍报错。台账保留 excluded 行及原记录序号；排除不等于缺测。只有至少一组存在真实变异才允许 Welch；两组都恒定时不报推断，参考组恒定则正态诊断留空。若任何预指定终点失败，不生成缩减版检验族。


公开数据的本地算术复算（为检验公式暂设行间独立，不作为实质推断）：R3 多指标入口给三组补行号仍不支持该设计；新入口的两批共 5 个总体及 15 个组对经独立 SciPy 接口和另写的 Holm 复算，原双组示例 family.json 字节相同。 对照为同输入的本地脚本，不是平台 Agent 评分或提分预测。公开数据来源：UCI Iris (bezdekIris.data, DOI 10.24432/C56C76) 与 Wine (DOI 10.24432/C5PC7J)。
