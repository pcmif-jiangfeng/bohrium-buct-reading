---
name: infer-design
description: "用于统计分析与结果解读，按案例材料执行并核验实际交付文件。"
---
# 统计分析与结果解读

报告先给原单位的效应和区间，再说它能否支持研究问题中的实际差异。显著性与实际门槛分开判断。用独立单位数算不确定性，多次读数先按设计配对或归并。

读取 /input 的 task.md、case.json、字典和原件。工单优先。只读输入，工作文件放 /app/work，运行一次交付入口，回读 /app/output 的成品和 result.json，核对数据、文件、状态、来源和限制。没有要求的核验材料留在工作区。

复算时，站点或样本名、计数、结论和区间必须随输入改变。用同一判断变量写文字与数字，不要将本次结果当固定文案。示例在已有区间上生成与门槛的关系：

    def position(lo, hi, target):
        return "低于" if hi < target else "高于" if lo > target else "覆盖"

门槛单侧检验从对应的单侧 p 值与预设显著性水平决定，不能拿双侧零差检验代替。

## 直接用在工作脚本中的示例

若目标是独立单位等权平均变化，将每个单位的后减前存入一维 d。可在原分析脚本中直接生成估计与诊断，避免另跑一轮检验。示例需要 NumPy、SciPy。

    import numpy as np
    from scipy import stats
    d = np.asarray([1., 2., 3.])
    n, m = len(d), d.mean()
    se = d.std(ddof=1) / np.sqrt(n)
    if n > 1 and np.isfinite(se) and se > 0:
        lo, hi = stats.t.interval(.95, n-1, loc=m, scale=se)
        p = stats.ttest_1samp(d, 0).pvalue
        omit = (d.sum()-d)/(n-1)

示例 m=2。小样本可用 omit 的范围说明有无单个单位左右结论，不剔除原观察。实际应用检查配对键、缺失、分布与独立性，退化或不可估时说明原因。独立两组、非参数或因子设计见方法示例。

与任务匹配时直接复用。通用工具的参数、依赖和完整最小输入在 METHODS.md，工具位于 /skills/weekly-skill。定制任务直接按工单脚本运行，不必先试通用命令。外部复跑不得依赖交付目录之外的私有文件。
