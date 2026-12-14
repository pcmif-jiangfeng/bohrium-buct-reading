# 好任务
只按行顺序连线会跨主体、跨缺访。高密度轨迹还可能把记录数误读成主体数。

# 好作品
先按 SKILL.md 确认图型、字段和交付约束。纵向数据使用 python /skills/weekly-skill/scatter.py input.csv axes.json 新目录。示例 {"subject":"id","x":"day","y":"mass","group":"diet","schedule":[0,2,4],"y_unit":"g","missing":["NA"]}。subject 触发轨迹，schedule 必须来自研究方案，按时间递增。主体标识全局唯一且跨访视同组，最多九组。重复访视先核实。检查 trajectory.pdf、SVG、PNG 和 gray.png，marks.csv 区分 absent 与 missing。避免把个体趋势当成总体效应。

# 好效果
旧版没有主体轨迹路径。ChickWeight 四组 50 个主体的 600 个计划位置中，578 个观测逐行比对，22 个缺访断线。另用乱序记录区分未到访与到访未测，并测试重复、超计划、空组和数值下溢。以上为本地脚本与前一版的对照，未测平台智能体得分。
