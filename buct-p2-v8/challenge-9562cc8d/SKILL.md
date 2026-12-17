---
name: plot-evidence
description: "把科研表格或数据库绘制成可核对的图件，交付代码、图注和所需格式。"
---
# 科研数据可视化

读 /input/task.md、case.json、字典和原始文件，按现场输出约定交付。原件只读。在 /app/work 运行，按需记录依赖与核验。先看下方适用范围，只在调用内置脚本时查同目录 TOOLS.md。需独立复跑的程序不能依赖现场 Skill 路径。

从读图问题选择图型。分布用原始点或分位区间，关系用散点，变化用真实时间轴。确认样本单位与组序。只算一次绘图表，图、标注和图注都读这张表。写清单位、每组有效 n、区间定义和缺失处理，区分离散范围和推断区间。

计划有空组时按计划左连，空位显示 n=0，不放假点。纵向缺访切断线和带。多组绝对值用统一尺度。密集标签可用轴外对齐列，按组数调整图高。Matplotlib 的 ax.get_yaxis_transform() 让标签横向用轴比例、纵向跟随数据行。SVG 要求可编辑时先设 svg.fonttype='none'。同一画布导出各格式，查看成图，核对极值、图例、单位与遮挡。

清洁 CSV 的散点、个体轨迹、箱线和相关图可用 scatter.py。单指标分组原始点和均值用 analyze.py。其他统计定义按工单直接绘图。

把对账写进生成程序，在新目录实跑并核对关键结果。失败不发布失效产物。只将约定成品放入 /app/output。回读 result.json，对照 case_id、原契约字段、类型与实际文件，报告来源、改动、状态和局限，缺证据不补造。

## 最小调用示例

Python 3，清洗用标准库，绘图需 Matplotlib 3.7+，Welch 需 SciPy 1.10+。示例 raw.csv 表头 id,g,x，六行依次为 01,A,1 / 02,A,2 / 03,A,3 / 04,B,4 / 05,B,5 / 06,B,6。将 {"key":"id","group":"g","value":"x","plot":true} 存为 rules.json，在工作目录运行 `python /skills/weekly-skill/analyze.py raw.csv rules.json fresh_dir`。示意结果为应有六个点，两组均值 2 和 5，核对 marks.csv、points.png 与 points.pdf。
