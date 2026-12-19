---
name: master-fit
description: "用于Academic Presentation Template and Layout Adaptation，按案例材料执行并核验实际交付文件。"
---
# Academic Presentation Template and Layout Adaptation

读 /input 的 task.md、case.json、模板和源材料。工单优先。原件只读，工作文件放 /app/work。按实际任务直接使用下面的路径。

从目标模板直接建页。用母版名、版式和占位符 idx 选槽；源稿、模板分别盘点一次。按内容先确定页序并建齐页面，再把链接指到新页对象。以同一份页序映射生成来源说明、讲稿与迁移日志，封面留给研究问题。

先核对图表原值、单位和分母。有组成差异时，给出一项同口径的组内对照，说明它如何改变总体解释。保留原生表图、工作簿、图例、主题和页脚；不复制悬空关系。不同来源的同名版式不可混用。

首导前按实际槽宽排最长一行，空占位符不留项目符号。表格逐格居中对齐纵向。已在页标题写清图意时，去掉模板未要求保留的重复自动图题。标题层级沿用目标主题，给关键对照留出空间。已有数值标签时避免网格线穿字，保留单位和刻度；同一图的年份图例和分组说明就近排列。示例仅用于新建表格与图，避免更改原稿指定样式。

    from pptx.enum.text import MSO_ANCHOR
    def fit(table, chart):
        for cell in table.iter_cells():
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        chart.has_title = False

调整占位符高度时先读原框并同时写回位置和宽度，以免继承宽度丢失。

## 交付

采用指定版式和真实标题槽。改稿保留原有格式。保存后重开核对数据、链接和备注，实际导出并逐页查看裁切、重叠、乱码、单位和页脚。一次通过就结束，未完成项如实说明。回读 /app/output 内实际文件及 result.json，核对文件清单、状态、来源和限制。

Python 3.10+，python-pptx 1.0+。盘点示例 python /skills/weekly-skill/audit.py input.pptx > inventory.json。简单建页、定点替换、工具参数和完整最小调用见 METHODS.md。复杂表图直接处理实际稿件，不必另建工具计划。
