---
name: analysis-stages
description: "用于A Skill for Multistep Scientific Data Analysis，按案例材料执行并核验实际交付文件。"
---
# A Skill for Multistep Scientific Data Analysis

先确定每行代表什么、比较分母和数据有效版本。在同一个入口生成唯一分析明细，由它派生报告、表和图。若总体差异可能来自构成，按已有可比条件量化变化与覆盖范围，解释结论是否反转。

读取 /input 的 task.md、case.json、字典和原件。工单优先。只读输入，工作文件放 /app/work，运行一次交付入口，回读 /app/output 的成品和 result.json，核对数据、文件、状态、来源和限制。没有要求的核验材料留在工作区。

对可换库的报告，先从未舍入的差值生成方向，图、标题和正文共用。样本数、排名和比较结论都随输入改变，不把本次方向写死。示例仅用于同口径的两项差值：

    def compare(a, b):
        sign = lambda x: (1 if x>0 else -1 if x<0 else 0)
        return "有零差" if not a or not b else "同向" if sign(a)==sign(b) else "反向"

先处理缺测和不可估。方向不确定时直接列有符号差值及单位。

## 直接用在工作脚本中的示例

输入有多张表时先验连接基数。在 SQLite 中可先查维表键是否唯一，再用左连接找漏配，避免静默扩大或缩小分母。最小示例（将表和字段替换为真实名称）：

    SELECT k, COUNT(*) FROM dim GROUP BY k HAVING COUNT(*)>1;
    SELECT COUNT(*) FROM fact f LEFT JOIN dim d ON f.k=d.k WHERE d.k IS NULL;

预期唯一且完整时前者无行、后者为 0。版本表先按业务键确定权威行再判资格。按工单决定冲突与缺失去向。只在同一份明细上分组，用未舍入值算差及排序，按有效分母加权。不能把缺组填成零。单样本标明代表性。

与任务匹配时直接复用。通用工具的参数、依赖和完整最小输入在 METHODS.md，工具位于 /skills/weekly-skill。定制任务直接按工单脚本运行，不必先试通用命令。外部复跑不得依赖交付目录之外的私有文件。
