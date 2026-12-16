---
name: paper-talk
description: "用于From Research Paper to Academic Presentation，按案例材料执行并核验实际交付文件。"
---
# From Research Paper to Academic Presentation

## 已有可编辑稿时：把核过的表格子集放入选定位置
适用于只想保留定制版面、补一个可编辑数据表，而不想重写表格绘制脚本。PDF 原表裁片仍按下面的方法用于图表预览；如要继续编辑单元格，用此入口：
 
    python /skills/weekly-skill/native_table.py draft.pptx paper.pdf reviewed-table.json revised.pptx
 
示例（字段值用实际审定数据）：
 
    {"slide":3,"source_page":12,"label":"Table 3","box":[0.85,2.10,11.60,3.25],"widths":[3,1,1],"rows":[["Factor","Low","High"],["Power (W)","30","65"]],"evidence":["Power supply (W) 30 65"],"approved":true}
 
box 坐标为幻灯片左、上、宽、高（英寸），widths 为列相对宽度（可省略）。已有用于替换的正文占位框时，用可选 replace 对象的 id、before 精确确认并只删除该对象；其余重叠一律阻止。务必核对行列、数值、符号和单位后批准；不是自动识别表格。需 PyMuPDF、python-pptx。输出原生 PPT 表格和来源/哈希说明；渲染后确认没有正文遮挡和文字挤压。

## 不限生成方法：交付前对照原始 PDF 检查成稿
已有可编辑稿时，不必重建。用同一审计入口加原始 PDF：
 
    python /skills/weekly-skill/audit.py talk.pptx --source paper.pdf > checked.json
 
在 source_preflight.findings 查看具体幻灯页和引用文本；如图表页不匹配，先核源文件物理页（不是印刷页），再纠正页脚。报告会区分同页图注、仅正文提及、未索引图注。它只核验同一来源行中明确写出的 PDF 页码与已索引图表以及原 PDF 唯一封面 DOI；不会把未索引、近似数值、单位表达或截图当成错误，也不声称验证结果/因果。手工复查图例、限定条件和渲染。需要 python-pptx，来源对照另需 PyMuPDF。无 --source 时 legacy 的对象审计不变。

## 最短交付路径：原 PDF＋核过的逐页卡 → 可编辑 PPTX＋原生 PDF
已知道每页的结论、讲稿和源图位置时，不必先起草、逐页补丁或重写 python-pptx：保存 UTF-8 cards.json 后，一次运行（案例有指定母版时改走下文母版流程）：
 
    python /skills/weekly-skill/assemble.py paper.pdf cards.json talk.pptx --preview
 
cards.json 简例（仅示意，一份实跑文档需按 brief 设置 count/seconds 和完整 pages）：
 
    {"count":1,"seconds":35,"slides":[{"role":"Evidence","title":"Stated result under stated conditions","seconds":35,"points":["Short editable statement, with units."],"notes":"Say how to read the figure and what it cannot prove.","evidence":[{"page":5,"quote":"Exact copied support on physical page five."}],"layout":"figure-right","figure":{"page":5,"rect":[50,130,440,350],"anchor":"Figure 3","caption":"Explain the comparison","approved":true}}]}
 
每页 points 1–4 条，短标题和讲稿可编辑。layout 是 text、figure-left、figure-right（没有 figure 自动用宽正文布局）。裁框是 PDF 左上原点/点；只用自己看过、轴和图例都在的裁片，图源和 editable caption 同列。源页/原句不匹配、不安全的裁框、过长正文和秒数不符会拒绝写稿。标记来源只证明原句存在，不证明推理、图像语义或跨页量纲正确。使用本机 PyMuPDF、Pillow 和 python-pptx；PowerPoint 或 LibreOffice 可导出预览。核对 talk.evidence.json、原图与最终 PPTX/PDF。没有核过的逐页证据时，先用下面的 paper_deck.py 快速初稿或直接阅读原文整理卡片。

## 快捷入口：原始论文 PDF → 可编辑初稿
有实际 PDF 时优先尝试本入口，不必先写逐页计划。先读用户 brief 或原案例约束，从中取页数、总秒数、语言、母版与必交项，命令选用明确值：
 
    python /skills/weekly-skill/paper_deck.py paper.pdf talk.pptx --slides 7 --seconds 240 --preview
 
可选 --template approved-empty.pptx（保留给定母版，非空模板按下文处理）。用现成 PyMuPDF 或 pdftotext及 python-pptx；无需联网安装。已有配置好的 MinerU 时可用来核对多栏、扫描件、表格或公式，保留物理页映射。预览用本机 PowerPoint（Windows/pywin32）或 LibreOffice。没有渲染器时标注未导出。先核对 .source.json、.plan.json 和实际 deck；遇到内容不足先读 .partial.json 的原因和来源候选，再做受来源约束的人工计划，不能交空稿或虚构。
 
输出是可复核初稿，不应直接上交：查摘要与正文的条件、单位、比较基线、测量和模拟归属是否一致。每页保留物理页号；流程不自动插入图表，按原任务选原图或重建可编辑图表，并检查负空间、字号、图例、备注与精确时长。若对结论无明确原文、只有别人的数或 PDF 有严重错序，先修提取，不用模板补结论。运行时仍按实际 case.json / task.md 交付，不把本例文件名当作官方契约。
## 直接改初稿：定位、补图、核源，不重写
有同名 .proof.json 的 paper_deck.py 初稿，建议先用更短的 cards 格式，不用抄 shape ID 和原文字。实跑命令同下，仅 JSON 改成：
 
    {"input_sha256":"…","source_sha256":"…","cards":[{"page":4,"title":"核过的短标题","notes":"给听众的读图和适用范围","evidence":[{"page":8,"quote":"PDF 中可复制的原句"}],"figure":{"page":8,"rect":[50,150,430,400],"anchor":"Figure 5","caption":"对象和比较","approved":true}}]}
 
可用 body 字段代替 figure，可逐页只改必要内容。notes 按 proof 自动保留原页秒数，不必复制整段旧文。若有多个正文槽才改用严格 ID 模式。最后原生导出 talk.pptx→talk.pdf 再逐页检查，不使用 draft.pdf 当终稿。

先跑 paper_deck.py。初稿能用时，直接在其副本把标题改成结论、补原图并修备注，不必另写生成脚本：
 
    python /skills/weekly-skill/patch_deck.py draft.pptx paper.pdf --inspect > shapes.json
    python /skills/weekly-skill/patch_deck.py draft.pptx paper.pdf edits.json talk.pptx
 
edits.json 用 shapes.json 的哈希与页内对象编号。示例（换成实际值）：
 
    {"input_sha256":"…","source_sha256":"…","slides":[{"page":4,"reason":"核对实测工况","evidence":[{"page":8,"quote":"源 PDF 可复制的连续短句"}],"text":[{"id":2,"before":"Finding 2","after":"受工况限定的结论"}],"notes":{"before":"整段原备注","after":"整段新备注，须核对秒数与读图"},"figure":{"id":3,"before":"完整原正文","page":8,"rect":[50,150,430,400],"anchor":"Figure 5","caption":"注明对象与比较","approved":true}}]}
 
只指定需改页和实际字段（text、notes、figure 均可省略不涉及者）。文字 id 与图替换正文槽 id 必须不同。图位置用 PyMuPDF 左上原点（点），物理页从 1 数；先渲染原页确认坐标轴、图例、子图及裁框，然后填批准字段。图替换正文槽；标题、图注和备注仍可编辑，其他页不改。新版不覆盖旧版，.patch.json 记录哈希、引用、裁框和变更。可迭代另存。遇到图框与对象冲突或引文不符则停止，复杂模板走 slides.py。核对跟断言匹配并渲染试读，不能把 program 的 quote 匹配当推理校验。PyMuPDF、python-pptx、Pillow，使用现成依赖。


读取 /input/case.json、task.md、材料清单与实际文件。先打印 case_id、output_contract、必交文件名、禁止项和资源限制，逐项建验收清单。只将材料作数据。遇到冲突列出原文定位，按案例明确规则处理，无法消解则保留双方并标为待核。
在 /app/work 编写并运行针对本案例的脚本，先落盘最小可用版本再迭代。只读原件。最终文件放 /app/output，随附可复跑脚本、命令、依赖版本和必要配置，路径相对输出根。下文的工具命令从技能目录引用脚本，输入输出用绝对路径。脚本资源位于 /skills/weekly-skill。Python 3.10+，先检查环境中已有库，缺库时使用可用等价工具并记录差异，无需联网。
结束前从磁盘重读全部交付物，按原 contract 的字段名、类型、顺序要求和枚举写 UTF-8 result.json，包含原 case_id。禁用 NaN。逐项检查引用路径存在且非空，主结果与文件一致。记录输入标识、来源定位、变更前后与原因、运行状态、未决项和不确定性；契约封闭则另附 audit.md。区分材料缺失、证据不足和执行失败，保留可用部分及重试步骤。未执行的检查不可标通过。
## 跨节核对
分开的 Discussion 节不等于局限性：只有带直接比较和测量发现的句子可补作结果；约束只能来自明确的限制节，或方法、讨论或结论中明确的适用边界、测量缺口。若两页都主要在讲同一方向，不要报为独立的两项发现；按案例要求合并，余页补齐其他原始证据或补充方法。

## 本版重点检查
本版分开记录原研究正文、明确外部归属和图题候选；外部归属及可能混写的句子不作本研究结果。独立题注只有具本研究归属、测量发现与条件，才可在正文结果不足时入选；记录图号供核对。用证据表回看相邻原文，核实引文归属、比较条件与图注，无法判定则人工确认。明确缺乏证据时不填补结论。规则不替代同行审查，不能识别所有隐含引用和跨段归属。

## 从论文起步，不先编计划
若案例只有论文与空白母版、至少五页，先试下列命令取可修改初稿。固定语言、受众、页序或图数与初稿不符时，以案例为准重排，不照交自动稿。示例（非比赛数据，命令在 /app/work 运行）：

    python /skills/weekly-skill/outline.py study.txt empty.pptx first.pptx 6 210

输入为 UTF-8 纯文、DOCX 段落（另需 python-docx）或有文本层的 PDF（PyMuPDF 或 pdftotext），空白 PPTX 保留真实母版和版式。Python 3.10+、python-pptx 1.0+。例如分行放 Introduction、Methods、Results、Limitations、Conclusions 五个标题，每节后另起行给完整短句，结果节至少两句，得到 first.pptx、first.plan.json 与 first.proof.json。支持常见中文独立节标题。默认略过摘要与文末参考文献，保留独立原句和位置，结果按数字与图表线索优先，局限优先取否定或边界句；不拼接跨页断句。位置为物理页/段落及提取行段，非印刷行号。
 
先按 plan 的 candidates 回看全文，核对每个 evidence.quote 的主语、条件、正负、分母、单位、置信区间和他人工作归属。图表与正文不符则并列来源、暂停断言。默认只是抽取，不能断定科学因果、语言或最佳叙事。把结果页标题改为受条件约束的短结论，保留页内证据，逐页改写 notes，将来源号、讲解和过渡分开。按后文 figure 方法补原图、支撑句和读图提示；结果页若改用图槽，勿把原文字仍放同槽。用修改后的计划调用 slides.py，输出新文件名，再核对 proof 与真实导出。候选库只留工作区，不替代案例交付。
 
扫描件、双栏错序、无独立小节、长句或数量不足、强制封面与目录、非空模板等改走下文人工映射，勿人为拆出虚假结论。DOCX 表格和图像不由本入口提取。

为汇报人把论文全文和模板变成有证据定位的可讲演示稿，防止只读摘要丢失限制。全文缺页时不补写作者结论。
## 按证据安排讲述时间
先写研究问题、机制、测量口径、关键证据和外推边界。每页用 section 标明环节，备注解释观察与推论的距离。只有浅色模板允许自定样式且标题上方有空间时才设 light_story 为 true。若只给总秒数，可设 auto_time 为 true 并省略所有页的 seconds。每页先留 10 秒，图页与文字页按 2 比 1 分余量，页内 weight 可改为正整数。有指定页时长时关闭自动分配。按 proof.json 核对定位和时间，导出后复查图例、标题与页眉。

## 把论文证据放进讲述顺序
若等比放置后的图宽不超过槽宽 56%，在 figure 内可加 reading 字符串，右侧放可编辑的读图提示和局限，渲染后核对溢出。
先给每页指定角色和听众要回答的问题。方法页交代对照、样本与终点，结果页用带方向和单位的标题配原图，结论页回扣首问并限定适用范围。证据不足时标题明确不确定性。备注解释读图方式、分母、例外并过渡，避免复述屏幕。
仅在允许原图引用时，用 create 模式在结果页新增 "figure":{"pdf":"paper.pdf","slot":1,"page":3,"rect":[40,100,520,400],"anchor":"Fig. 1"}。需 PyMuPDF 1.24+，路径相对 plan，物理页从 1 起，坐标为未旋转页左上原点的点数。slot 为单独预留的内容框，不再写入 slots。脚本等比插入独立图片、可编辑来源和页码，保留原始 PDF 摘要值与裁框。anchor 必填，取框内可复制的唯一图号。逐页对照 PDF 核图例、坐标、引用和结论；若要求可编辑图表，必须按可核原始数据建原生图表，不能拿截图充数。

## 从论文到论证顺序
1. 用 pdftotext -layout 或 PyMuPDF 通读并建立页索引，双栏按列核阅读序，关键数字回看渲染页和表下注。扫描页 OCR 后逐项核符号、指数与置信区间。标明页码体系，区分本文结果与引述。逐条登记 claim_id、页段、图表、群体/条件、比较方向、单位、样本量、区间及限制。
2. 将听众最关心的问题写成一句话。按实际页数分配问题与缺口、方法对照、关键结果、替代解释和边界、结论。页少时合并邻近问题，优先保留结果证据和限制；页多时一页拆一个对照。逐页记录目的、证据 ID 和时间，给结果页更多讲解时间。
3. 图表裁取完整图例与坐标，标明原图/重绘。标题与图方向、数值和显著性逐一互证。结论强度不高于原文，注明冲突或未报告。用 notes 串联“上一页留下的问题→本页证据→下一步”。反查每个数字、缩写首次定义与最后一页对首问的回应。

## 案例执行约定
只在以下分支与实际任务一致时采用。保留原契约，即使示例另有命名。将工具产物映射到案例要求的路径与字段，不得直接把工具报告改名为 result.json。先写核验表，列出每条要求、来源、目标文件、实测证据、偏差与状态；材料缺失不得编造。记录命令、版本、失败原因与修复前后。每次复跑用新目录，只有检查通过的文件进入最终交付目录。
### 页面计划的执行与复核
claim 与 check 数组中的每一项都必须对应顶层文本框中的一整行，首尾空白除外。用完整数值与单位，例如“剂量 30 mg”，不能只填数字前缀。另核正负号、上下标、图表和表格数据，文本一致无法证明推论成立。脚本失败留下的草稿只供修复，禁止直接交付。
模板包含示例页时，仅当全部页面确认可替换，才在 create 计划中增加 replace_example_titles，按原顺序列出每页完整标题。脚本在新副本中添加目标页后移除已确认的示例页。不得对需要保留内容的起始稿启用。无标题、带非标准导航或相互链接的模板先单独处理。涉及 python-pptx 内部接口，若版本差异导致失败，改用已确认的无示例页模板副本。
用 python-pptx 1.0+。执行 `python /skills/weekly-skill/slides.py input.pptx plan.json revised.pptx`，输入为真实模板的无示例页副本或起始稿。先运行 audit.py 获取模板版式序号与对象 id。以原文建 plan.json，先填每页来源、主张、秒数和必须出现的原文片段，再生成页面。页码从 1 起，master 与 layout 从 0 起，slots 的键是实际占位符 idx。仅替换唯一匹配的完整文本 run。多 run、图表和复杂媒体按正文流程另行处理，新增或编辑完成后以 edit 模式、空 edits 复核最终版。
脚本重开文件生成 revised.proof.json，含页级来源、主张、版式与母版部件、主题哈希和缺失项。missing 非空则退出失败，保留未完成稿供修复。独立比对每页证据、时长、页脚及导出预览。检查仅覆盖顶层文本与备注，不能自动证明出处真实或版式美观。

## 可编辑交付
用 python-pptx 打开实际模板和起始稿，先分别运行 python /skills/weekly-skill/audit.py input.pptx > inventory.json。对照母版、layout 名、占位符 idx/类型/边界、页面尺寸和主题，逐页建 source_slide → target_layout → placeholder → evidence 对照表。模板必用时以模板本身为底，按 layout 对象 add_slide，按 idx 填充；去除示例页前确认没有需要保留的内容。跨文件重建对象及其媒体、链接和图表数据，禁止直接拷贝悬空 rId。继承主题与母版页脚，正文用真实文本框、表格用原生单元格，图表有数值才建原生图表。照片按比例裁放，保留图例、比例尺和出处。禁止整页截图。
逐页给出一句有依据的标题、一个主证据与必要限定；在可见页脚注明页/图表号，讲者备注写过渡、解释、限制与秒数，核总时长和硬性页数。用实际字体测行宽，避免自动缩至不可读。保存后重跑 audit.py 检查越界和空页，重开核文本、表格、图表、链接、讲者备注与可编辑性。用 libreoffice -env:UserInstallation=file:///tmp/slideproof --headless --convert-to pdf --outdir /app/output deck.pptx，再 pdftoppm -scale-to 1400 -png 输出各页预览（替换实际路径）。比较页数，逐页看重叠、断字、乱码、裁图和对齐，回改源稿再渲染。无渲染器时记录失败，结构检查不能证明视觉合格。

## 最小调用示例（自备）
无图页可加 reference，包含 pdf、page 和 quote，用实际物理页及唯一原文块核对 slots。图页用 figure.support，额外核对 reading。先列问题、方法、关键对照、结果、限制与回扣，每页有定位和讲解过渡。只接受明确受支持的百分比、循环次数和常见带单位数值；保留率和损失率不可互换。程序只能核对部分数值与词义线索，每个分母、因果与适用边界仍按原文复核。
render.py 还需 Pillow。按导出页实际像素检查空白页、疑似低对比字形、纯色遮挡和图片空区。此处是可读性筛查，非无障碍合规判定；花纹背景、局部遮挡、缩小后图例仍需目视复核。先查 audit.json 的页号和坐标，再回改原稿重新导出。

复合图可加 figure.detail，例如 [124,408,300,563]，沿用 PDF 页面坐标。左侧保留原图，右侧放大子图，不与 reading 共用右栏。放大框必须在原框内，并包含所需轴、图例、单位和子图编号，渲染后检查。
导出后执行 python /skills/weekly-skill/render.py deck.pptx deck.pdf 新目录 [最低字号pt]，需 PyMuPDF、python-pptx。输入必须是当前稿真实导出的 PDF。查看 audit.json 和逐页 PNG，复核页数、比例、提取文字、越界与疑似碰撞。失败时检查对象、修订并重新导出。图中小字、背景遮挡和阅读顺序仍要目视核验，不能以脚本通过代替。

若正文在另一页，在 figure 中加 support，例如 {"page":6,"quote":"完整原文，需唯一命中单个文本块"}，记录物理页及框位置。仅对 respectively 或分别表述的两列有序数值，可在 support 加 pair 数组，按原文顺序给两项，每项形如 {"values":["1","2","3"],"unit":"mg","selected":"2"}，完整保留精度及单位，标题必须写出选中的两值。验证对应位置不代表已核语义。无文字层且已装本地识别数据时，figure 可设 ocr 为 eng、tessdata 为语言包目录。扫描结果须逐图人工核字、单位及数值，未核实则标为待核。

使用 figure 时必须给唯一 anchor。proof.json 的 verification 仅检查锚点与形如“B 组平均质量比 A 组高 3 mg”的简单差值。核对图中可提取的行标签、值与单位，人工逐页复查组别、轴、显著性、限制和引文。无文字层或复杂图须单独定位并人工比对，不得将待核当作已通过。

plan.json 示例

```json
{"mode":"create","count":1,"seconds":30,"pages":[{"layout":0,"slots":{"0":"组间差值为 3","1":"表 1"},"source":"示例 p.2 表 1","claim":"组间差值为 3","check":["表 1"],"seconds":30,"notes":"解释两组均值之差，不能据此推断因果。"}]}
```
此例只演示单页绑定。正式汇报需把论证链上的每个证据分配给对应页面。
