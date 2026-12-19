---
name: deck-revise
description: "用于Academic Presentation Generation and Editing，按案例材料执行并核验实际交付文件。"
---
# Academic Presentation Generation and Editing

读 /input 的 task.md、case.json、模板和源材料。工单优先。原件只读，工作文件放 /app/work。按实际任务直接使用下面的路径。

有起始稿先锁定允许改的页、对象和事实。沿关系找对应图表、工作簿和备注，不按页号猜文件名。旧值在别处出现时按含义决定是否联动。保留未授权文本、标签开关、动画和链接；只改目标 run，不重建整页。图表核对分类顺序、缓存、公式依赖与嵌入表，含公式时禁止用 replace_data 整表覆盖。无法可靠重算就说明影响。

从同一份变更记录生成日志，核对图、表、结论和讲稿。直接处理 OOXML 时可用下例找出真实变化的部件，含新增和删除。写包传文件名或 copy.copy(info)，不复用源 ZipInfo，内嵌包同理。

    from zipfile import ZipFile
    def changed(before, after):
        with ZipFile(before) as a, ZipFile(after) as b:
            x,y=set(a.namelist()),set(b.namelist())
            return sorted((x ^ y) | {p for p in x & y if a.read(p)!=b.read(p)})

例如 changed("source.pptx","deck.pptx")。沿关系检查变化是否影响其他页。原件与成品的部件比对不能证明渲染一致。按工单要求实导成品，明确要求视觉差分或共享部件有风险时再对照原稿。若任务为新建，按受众和时间规划页序、材料与模板槽，详见 METHODS.md。

## 交付

采用指定版式和真实标题槽。改稿保留原有格式。保存后重开核对数据、链接和备注，实际导出并逐页查看裁切、重叠、乱码、单位和页脚。一次通过就结束，未完成项如实说明。回读 /app/output 内实际文件及 result.json，核对文件清单、状态、来源和限制。

Python 3.10+，python-pptx 1.0+。盘点示例 python /skills/weekly-skill/audit.py input.pptx > inventory.json。简单建页、定点替换、工具参数和完整最小调用见 METHODS.md。复杂表图直接处理实际稿件，不必另建工具计划。
