---
name: master-fit
description: "把论文或现有科研演示迁入目标 PowerPoint 模板，保留可编辑对象与证据。"
---
# 科研演示模板适配
读取 /input 的 task.md、case.json、字典及实物，按原契约执行。原件只读，工作文件在 /app/work。仅交付指定文件至 /app/output，回读 result.json，核对 case_id、字段类型、实际文件和状态。说明来源、变更、局限与未完成项。

用 Python 3.10+、python-pptx 1.0+。对模板和已有稿各运行一次 python /skills/weekly-skill/audit.py 输入.pptx，保存 JSON。按 layout_boxes 的母版、版式和实际占位符 idx 联合选槽，注意同名版式。以模板为底，保留母版、主题和页脚。只移除确认可删的样例。按工单放置真实标题和内容，正文可编辑，不用截图替代原生图表和表格。

有旧稿时，用一份旧页到新页映射同时驱动排版、来源定位、讲稿和迁移记录。先建齐页面再按目标内容重连内链。源稿及成品 clicks 对照页号与外链，文字链接检查到 run，未解析动作回查关系。核对图表分类、序列、工作簿数值、图例和单位。多对象和跨页迁移直接按原件编写脚本，无需另造简单页面计划。
从论文开始时，把主张、条件、原文页码及图号和讲稿绑定。示例与研究结论分开。来源短行放在允许的内容区。原图等比放置，保留轴标与限定，截图小字用可编辑文字解释。

首导前按最窄版式排。对已标数值的柱图，若模板允许且网格线会穿过标签，关闭非必要主网格线（chart.value_axis.has_major_gridlines=False），保留刻度、单位和图例。表格逐格设置垂直对齐（居中用 cell.vertical_anchor=MSO_ANCHOR.MIDDLE），留足上下边距。优先遵循模板明确样式。核对每页备注与总时长。保存后重开核对母版、可编辑性和链接。用可用的 PowerPoint 或 LibreOffice 实导并逐页看断行、遮挡、裁切和图值。修正受影响页面后重新导出。无渲染器说明限制。

简单页面按需查 TOOLS.md。最小示例为无示例页的 template.pptx，母版 0 的版式 0 有标题槽 0。plan.json 写 {"mode":"create","count":1,"seconds":30,"pages":[{"master":0,"layout":0,"slots":{"0":"阶段结果"},"claim":"阶段结果","source":"示例材料第1页","seconds":30,"notes":"解释依据","check":["阶段结果"]}]}，运行 python /skills/weekly-skill/slides.py template.pptx plan.json revised.pptx。示例输出为一页可编辑稿和 revised.proof.json。
