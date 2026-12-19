---
name: paper-talk
description: "用于From Research Paper to Academic Presentation，按案例材料执行并核验实际交付文件。"
---
# From Research Paper to Academic Presentation

读 /input 的 task.md、case.json、模板和源材料。工单优先。原件只读，工作文件放 /app/work。按实际任务直接使用下面的路径。

让听众知道结论、依据以及何时不能照用。先按工单和听众选主张，快速通读全文，同一份页索引复用到图表、方法和局限。数字回看原表及脚注，公式、负号、上下标和不对称区间对照渲染页。区分观测、拟合、他人结果和复算，保留统计量、单位及适用条件。

用原表行列生成一份数据，图表、讲稿和记录直接引用。附加计算也从这些行列算，不从舍入后的整体值倒推分项，不靠口算。只保留影响判断的对照和反例。切勿让简化图代替原有证据。

有可抽取文本时可用 PyMuPDF 一次定位候选页。示例返回从 1 起算的 PDF 页，命中后需回看上下文。

    import pymupdf
    def locate(path, terms):
        with pymupdf.open(path) as pdf:
            pages = [" ".join(p.get_text(sort=True).split()).casefold() for p in pdf]
        return {t:[i for i,s in enumerate(pages,1) if t.casefold() in s] for t in terms}

例如 locate("paper.pdf", ["Table", "limitations"])。无命中时看渲染页或 OCR。可见页保留一条主张、关键证据和短引，讲稿解释数字、条件与过渡，用同一份页记录给出时长及原文物理页、表图号或章节。

## 交付

采用指定版式和真实标题槽。改稿保留原有格式。保存后重开核对数据、链接和备注，实际导出并逐页查看裁切、重叠、乱码、单位和页脚。一次通过就结束，未完成项如实说明。回读 /app/output 内实际文件及 result.json，核对文件清单、状态、来源和限制。

Python 3.10+，python-pptx 1.0+。盘点示例 python /skills/weekly-skill/audit.py input.pptx > inventory.json。简单建页、定点替换、工具参数和完整最小调用见 METHODS.md。复杂表图直接处理实际稿件，不必另建工具计划。
