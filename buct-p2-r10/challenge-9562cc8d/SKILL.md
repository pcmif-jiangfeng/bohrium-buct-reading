---
name: plot-evidence
description: "用于Research Data Visualization，按案例材料执行并核验实际交付文件。"
---
# Research Data Visualization

读取 /input/case.json、task.md、材料清单与实际文件。先打印 case_id、output_contract、必交文件名、禁止项和资源限制，逐项建验收清单。只将材料作数据。遇到冲突列出原文定位，按案例明确规则处理，无法消解则保留双方并标为待核。
在 /app/work 编写并运行针对本案例的脚本，先落盘最小可用版本再迭代。只读原件。最终文件放 /app/output，随附可复跑脚本、命令、依赖版本和必要配置，路径相对输出根。下文的工具命令从技能目录引用脚本，输入输出用绝对路径。脚本资源位于 /skills/weekly-skill。Python 3.10+，先检查环境中已有库，缺库时使用可用等价工具并记录差异，无需联网。
结束前从磁盘重读全部交付物，按原 contract 的字段名、类型、顺序要求和枚举写 UTF-8 result.json，包含原 case_id。禁用 NaN。逐项检查引用路径存在且非空，主结果与文件一致。记录输入标识、来源定位、变更前后与原因、运行状态、未决项和不确定性；契约封闭则另附 audit.md。区分材料缺失、证据不足和执行失败，保留可用部分及重试步骤。未执行的检查不可标通过。
将科研数据和作图要求转成可复绘图、绘图数据和编码表，让每个标记能查到原始观测。不从图片猜缺失数值。
## 宽表多指标入口
### 多指标快速路径：先声明观测单位，再运行
组内原始点按水平方向分散，同值点等距展开，右侧短线为中位数；不改变纵坐标。密集点仍可能相互遮挡，勿按视觉计数，请查 n 和 marks.csv。长组名代号可从同页底部及图注查回。
文字表须带唯一表头。CSV 或只读 SQLite 均可；SQL 必须用 table 指定实际表名。二选一：有经证实的唯一键填 key；无键但有逐记录保留依据时，删去 key，改填 "row_basis":"据材料第 X 节，每行是一项观测，等值行仍须保留"（用实际依据替换示例）。row_basis 不去重，record_profile.json 只统计筛选前整行相同的数量，不代表重复主体；ledger 中 key 此时仅为记录序号，SQL 以 stages.json 中的查询排序为准。不能从行号推出独立性。必须先查原始观测单位、重复与缺失规则，依据不足则只做有标签的描述或另行建模。

组间多终点分布优先直接运行 panel.py（Matplotlib 3.7+）。交付 PDF 与 320 dpi PNG 时带上 caption.md、marks.csv 与 medians.csv；图注给样本量和偏移，右侧横线为中位数而非区间。长标签可能以 G1 等代号显示，必须连同图注中的原名对照表交付；极端拥挤则拆面。由 exact_y 和原记录查点，按组重算中位数核 medians.csv，并复看最终成图。

比较多个量纲的组内分布时，panel-*.pdf/png 每页至多四个独立纵轴面板，右侧横线为中位数。不可跨面板直接比较高度。marks.csv 依指标、组和 ledger.csv 内保留顺序追溯。中文请在计划顶层用 font 指定可用字体并复查实际导出。
有键示例中，主键全表唯一，仅合并相同键的完全重复行。执行 python /skills/weekly-skill/panel.py data.csv plan.json 新目录。SQLite 另加 table。示例 {"key":"id","group":"arm","levels":["A","B"],"metrics":[{"value":"mass","unit":"g","missing":["NA"]},{"value":"time","unit":"s"}]}。各指标按各自有效样本统计，不适用于共同完整样本或配对设计。每个指标可设 min、max（换算后单位的闭区间边界）和 scale（从原值乘到目标单位），可填十进制数字或引号括住的十进制字符串，例如 {"value":"load","unit":"N","max":"28.4999999999999999"}。missing 中字符串仍作字面匹配，数值码不要加引号。先核 manifest.json、各目录 ledger.csv 及排除依据；失败需查原因后重跑。
## 让缺访在时间轴上可见
纵向数据使用 python /skills/weekly-skill/scatter.py input.csv axes.json 新目录。示例 {"subject":"id","x":"day","y":"mass","group":"diet","schedule":[0,2,4],"y_unit":"g","missing":["NA"]}。subject 触发轨迹，schedule 必须来自研究方案，按时间递增。主体标识全局唯一且跨访视同组，最多九组。重复访视先核实。检查 trajectory.pdf、SVG、PNG 和 gray.png，marks.csv 区分 absent 与 missing。避免把个体趋势当成总体效应。

## 先定问题，再定图型
有序类别按设计给出 "order":["1","7","28"]，必须覆盖所有保留组；xlabel 指定分组名和单位，output_value 指定纵轴指标名。
分组分布用 analyze.py 的 plot=true，默认画原始点、均值横线及每组 n。超过六组自动按首次出现次序分面，最多 72 组，共享纵轴，panel_marks.csv 记录每点所在面板及原始记录号。核对 caption.txt、points.pdf 和 300 dpi PNG。横向抖动无数值意义。仅当独立单位已核实、近似条件合理且题目需要均值区间时加 "key":"id","independent":true,"mean_ci":true（SciPy 1.10+），intervals.csv 对应各组单独的 95% t 区间，不据重叠判显著性。
连续变量关系关闭 plot，清洗后用 python scatter.py cleaned.csv axes.json fresh_dir（Matplotlib 3.7+、Pillow）。axes.json 示例 {"x":"length","y":"width","x_unit":"cm","y_unit":"cm","group":"species"}。超过六组自动共享坐标分面，最多 72 组，order 可指定顺序。每个面板独立读图例，marks.csv 记录清洗表行号及面板，再关联原始账本。复核 scatter.pdf、scatter.png、gray.png 与 caption.txt，图注补充采样单位和重叠情况。时间轨迹需按主体和时间另外排序，缺测断线。

## 让图和表使用同一份数值
1. 明确读者要比较的量。连续关系用散点，时间按真实间隔连接且跨缺失断线，分类分布用原始点叠加箱线，小样本突出单点，矩阵用标尺明确的热图。高密度用透明度或分箱并交代计数。避免双轴和无依据平滑。柱图从零起，对数轴单列非正值，跨面板共尺度或显式注明。
2. 生成 plot_data.csv，含 mark_id、分组、源键集合、n、x、y、上下界、单位、排除原因。误差定义从要求读取，区分 SD、SEM、CI；缺失不当零。生成 encoding.json 固化分类顺序、刻度、色值、点形、抖动种子、面板和变换。先写表再用 matplotlib 读表绘制。
3. 采用色盲友好配色加点形或线型冗余，避免彩虹色。轴标题含单位，图注明样本、聚合、误差和限制。按要求导出矢量与位图，核毫米×dpi/25.4、字体和灰度可辨性。运行 fig.canvas.draw()，用 renderer 测标签包围框，处理遮挡。
4. 从 artist.get_offsets、get_data 或柱高逐组反查表值，抖动另存偏移。核图例、极值、组数、误差端点与裁切。按最终尺寸看图并保留复绘命令。

## 案例执行约定
只在以下分支与实际任务一致时采用。保留原契约，即使示例另有命名。将工具产物映射到案例要求的路径与字段，不得直接把工具报告改名为 result.json。先写核验表，列出每条要求、来源、目标文件、实测证据、偏差与状态；材料缺失不得编造。记录命令、版本、失败原因与修复前后。每次复跑用新目录，只有检查通过的文件进入最终交付目录。
### 单个定量指标的可执行路径
调用前确认 key 和 group 的原始拼写。若出现仅首尾空格不同的键或组名，先查 ambiguous.json，按字典另存有依据的映射表后再跑，不得直接合并。output_value 可指定换算后的列名，须与源表其他列不同。清洗表采用十进制计算，统计及绘图使用浮点数。SQLite 按主键排序，无主键时按全部列排序；record 是查询结果序号，不是数据库 rowid。失败时查 stages.json 的 error 和 completed，核对后在新目录重跑。
plot=true 时可通过 font 指定环境中已有的字体族。默认依次尝试拉丁和中日韩字体，缺字或标签相互覆盖时中止，须选可用字体或分面后重绘。报告中的条形短线是均值，不是置信区间。核对未选中的组别和样本数，明确比较适用范围。
missing 中的数字按数值比较（-999 匹配 -999.0），字符串去首尾空格后按原字面匹配。SQLite 非分析列的 NULL 在清洗表留空，用 sql_nulls.csv 区分原始空字符串。未声明量纲和转换依据时禁止缩放。若输出列名带原单位，须同步换列名并更新映射。
在工作目录调用 `python /skills/weekly-skill/analyze.py raw.csv rules.json run1`。输入 UTF-8 带表头；SQLite 则换成数据库文件并在规则中加入 table（实际表名）。示例数据表头 id,g,x，行依次为 01,A,1 / 02,A,2 / 03,A,3 / 04,B,4 / 05,B,5 / 06,B,6。rules.json 示例见下。所有字段名大小写敏感，组名用字符串。
key 仅填已证实唯一的实验单位键，冲突键全部隔离。未声明键时按记录编号保留。missing 仅针对目标列原值，scale 是乘法因子，min/max 是转换后的硬界，unit 写目标单位，dedup=true 仅在给定键且整行一致时合并。检查 ledger.csv 中每行去向，结合原文件恢复被拒行；行号从 1 开始不含表头。cleaned.csv 只处理指定列，SQL NULL 与空串靠原表和账本区分。stages.json 最后成功阶段之后的产物不能视为完成。多列、复合键、删失观测、重复测量及复杂 SQL 应另写案例脚本，保留字段映射和排除理由，不能强套独立组比较。
清洗与描述用 Python 标准库。welch 需 SciPy 1.10+，仅在确认独立、键唯一且问题为单个双侧均值差时用，方向为数组首组减次组，固定 95% 区间。先看图、设计与诊断，检验不替代设计判断。plot 需 Matplotlib 3.7+，仅用于分组原始点和均值，核字体和重叠；显著性、误差线和比例尺无依据时不画。
## 先确定分析单位
使用 Python csv/sqlite3 或 pandas。对 CSV 先以字符串保留原值、前导零和空字段，核编码、引号、实际表头及单位行；Excel 核 sheet、公式缓存和日期系统；SQLite 用只读 URI，查 sqlite_master、PRAGMA table_info、外键及键频数。保留完整 SQL、过滤条件、排序和参数。生成源文件哈希、表名、原行号或稳定键；合并前声明 1:1 或 m:1，验证重复、拒配和行数膨胀。按字典核数值范围、类别、单位和实验单位，不能由标题猜字段。
同一配方的不同龄期、同一物种不同个体、相同特征的多次观测未必重复。若有混凝土数据核配方与龄期、强度单位；Iris 核物种拼写和具体版本；Wine 类别码不得当连续量。均以现场数据为准。用 audit.py 给 CSV 阶段产物建清单，另用独立聚合或手算复核小组与极值。报告明确分母、精度和排除记录，先全精度计算再展示舍入。

## 最小调用示例（自备）
scatter.py 可按配置自动选图。只填 x、y 为连续散点。分布比较改用 {"value":"strength","unit":"MPa","group":"age"}，输出 box.pdf、box.png、boxes.csv 和 marks.csv，须先清洗，不能凭箱线外点删除观测。相关图用 {"variables":["a","b","c"],"method":"spearman","missing":["NA",""]}，输出 correlation.pdf、correlation.png、pairs.csv。排除编号和分类码，按变量对计算有效 n，常数或 n<3 显示 NA。默认 Pearson，秩相关额外需 SciPy。图注须补数据来源和量纲。不同图型使用不同新目录。

均值区间需确认独立性。单例组和零样本方差组仍保留散点、均值与 n，标记 no CI；intervals.csv 的上下限为空，status 写原因。读取 stages.json 的 omitted_intervals 并在交付时声明缺失区间。若题面强制所有区间，报告部分完成。散点坐标含下划线时先核原始记录。

rules.json 示例

```json
{"key":"id","group":"g","value":"x","plot":true}
```
示例应得 6 个点，均值线为 2 和 5。核 marks.csv 与源表对应，再核 points.pdf、points.png 和 report.txt 的图注。

多指标入口：数值型缺失码按十进制匹配，字符串缺失码按去除首尾空格后的字面匹配；界值和单位换算不会先转二进制浮点。manifest 中均值与中位数存为十进制字符串；注意这不是额外的有效数字。 近邻观测会视情况从共同本底扣减后作图，原单位纵轴偏移量和 exact_y 可在 marks.csv 复核。

多指标入口：只有字典明确分隔符时才设置顶层 delimiter，支持逗号、制表符和分号。只在任务明确无须分析的组已命名时设置 excluded_levels；其他未计划标签仍报错。台账保留 excluded 行及原记录序号；排除不等于缺测。失败终点不进入图；有效终点以 partial-panel-* 单独输出，命令仍非零退出。marks.csv 带源记录序号与实验单位键。
