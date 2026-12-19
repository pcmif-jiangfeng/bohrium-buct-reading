---
name: plot-evidence
description: "用于Research Data Visualization，按案例材料执行并核验实际交付文件。"
---
# Research Data Visualization

用图直接回答研究问题。若样本范围很宽，先看尺度和零值。图中直标决定结论的对象，用原始单位解释对照。按最终尺寸先排最密的一组，预留图例、长名称与端点空间。

读取 /input 的 task.md、case.json、字典和原件。工单优先。只读输入，工作文件放 /app/work，运行一次交付入口，回读 /app/output 的成品和 result.json，核对数据、文件、状态、来源和限制。没有要求的核验材料留在工作区。

## 直接用在工作脚本中的示例

单图优先同轴展示关键对照，只有拥挤或量纲不同才分面。相同量的多面板共享可比刻度。密集散点只标关键记录，余者在交付表可查。直接按像素设画布，避免紧裁改变栏宽。

    import matplotlib.pyplot as plt
    mm, dpi = 90, 300
    w = round(mm*dpi/25.4)
    plt.rcParams["svg.fonttype"] = "none"
    fig, ax = plt.subplots(figsize=((w+0.01)/dpi, 3), dpi=dpi, layout="constrained")
    ax.plot([0,1],[2,4])
    fig.canvas.draw()
    assert fig.canvas.get_width_height()[0] == w

示例 1063 px。导出前看标签边界与数据是否遮挡，核对图注、汇总和实际绘图样本，特别注明各面板缺失与分母。图、图注和汇总表均从同一份数据派生。

与任务匹配时直接复用。通用工具的参数、依赖和完整最小输入在 METHODS.md，工具位于 /skills/weekly-skill。定制任务直接按工单脚本运行，不必先试通用命令。外部复跑不得依赖交付目录之外的私有文件。
