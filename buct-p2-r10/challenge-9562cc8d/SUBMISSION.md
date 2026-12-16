# 好任务
只按行顺序连线会跨主体、跨缺访。高密度轨迹还可能把记录数误读成主体数。

# 好作品
## 宽表多指标入口
### 多指标快速路径：先声明观测单位，再运行
组内原始点按水平方向分散，同值点等距展开，右侧短线为中位数；不改变纵坐标。密集点仍可能相互遮挡，勿按视觉计数，请查 n 和 marks.csv。长组名代号可从同页底部及图注查回。
文字表须带唯一表头。CSV 或只读 SQLite 均可；SQL 必须用 table 指定实际表名。二选一：有经证实的唯一键填 key；无键但有逐记录保留依据时，删去 key，改填 "row_basis":"据材料第 X 节，每行是一项观测，等值行仍须保留"（用实际依据替换示例）。row_basis 不去重，record_profile.json 只统计筛选前整行相同的数量，不代表重复主体；ledger 中 key 此时仅为记录序号，SQL 以 stages.json 中的查询排序为准。不能从行号推出独立性。必须先查原始观测单位、重复与缺失规则，依据不足则只做有标签的描述或另行建模。

组间多终点分布优先直接运行 panel.py（Matplotlib 3.7+）。交付 PDF 与 320 dpi PNG 时带上 caption.md、marks.csv 与 medians.csv；图注给样本量和偏移，右侧横线为中位数而非区间。长标签可能以 G1 等代号显示，必须连同图注中的原名对照表交付；极端拥挤则拆面。由 exact_y 和原记录查点，按组重算中位数核 medians.csv，并复看最终成图。

比较多个量纲的组内分布时，panel-*.pdf/png 每页至多四个独立纵轴面板，右侧横线为中位数。不可跨面板直接比较高度。marks.csv 依指标、组和 ledger.csv 内保留顺序追溯。中文请在计划顶层用 font 指定可用字体并复查实际导出。
有键示例中，主键全表唯一，仅合并相同键的完全重复行。执行 python /skills/weekly-skill/panel.py data.csv plan.json 新目录。SQLite 另加 table。示例 {"key":"id","group":"arm","levels":["A","B"],"metrics":[{"value":"mass","unit":"g","missing":["NA"]},{"value":"time","unit":"s"}]}。各指标按各自有效样本统计，不适用于共同完整样本或配对设计。先核 manifest.json、各目录 ledger.csv 及排除依据；失败需查原因后重跑。
先按 SKILL.md 确认图型、字段和交付约束。纵向数据使用 python /skills/weekly-skill/scatter.py input.csv axes.json 新目录。示例 {"subject":"id","x":"day","y":"mass","group":"diet","schedule":[0,2,4],"y_unit":"g","missing":["NA"]}。subject 触发轨迹，schedule 必须来自研究方案，按时间递增。主体标识全局唯一且跨访视同组，最多九组。重复访视先核实。检查 trajectory.pdf、SVG、PNG 和 gray.png，marks.csv 区分 absent 与 missing。避免把个体趋势当成总体效应。

# 好效果
旧版没有主体轨迹路径。ChickWeight 四组 50 个主体的 600 个计划位置中，578 个观测逐行比对，22 个缺访断线。另用乱序记录区分未到访与到访未测，并测试重复、超计划、空组和数值下溢。以上为本地脚本与前一版的对照，未测平台智能体得分。

本地脚本测试：双量纲示例的 23 个绘图点按源表核对，检查位图分辨率与像素非空。缺列后按字典修正并在新目录复跑。非官方案例，未测 Agent 自主选择。

多指标入口：数值型缺失码按十进制匹配，字符串缺失码按去除首尾空格后的字面匹配；界值和单位换算不会先转二进制浮点。manifest 中均值与中位数存为十进制字符串；注意这不是额外的有效数字。 近邻观测会视情况从共同本底扣减后作图，原单位纵轴偏移量和 exact_y 可在 marks.csv 复核。

多指标入口：只有字典明确分隔符时才设置顶层 delimiter，支持逗号、制表符和分号。只在任务明确无须分析的组已命名时设置 excluded_levels；其他未计划标签仍报错。台账保留 excluded 行及原记录序号；排除不等于缺测。失败终点不进入图；有效终点以 partial-panel-* 单独输出，命令仍非零退出。marks.csv 带源记录序号与实验单位键。


本地长标签试验：此前多指标入口在横轴重叠时中止；现在保留 300 个点及 6 条中位线并给原名索引。另一批 SQLite 的 534 个点、9 条中位线逐个回查，冷启动复跑 PNG 字节一致。 对照为同输入的本地脚本，不是平台 Agent 评分或提分预测。公开数据来源：UCI Iris (bezdekIris.data, DOI 10.24432/C56C76) 与 Wine (DOI 10.24432/C5PC7J)。
