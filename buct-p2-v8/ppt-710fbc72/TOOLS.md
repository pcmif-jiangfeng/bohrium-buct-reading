# 内置工具说明
### 页面计划的执行与复核
claim 与 check 数组中的每一项都必须对应顶层文本框中的一整行，首尾空白除外。用完整数值与单位，例如“剂量 30 mg”，不能只填数字前缀。另核正负号、上下标、图表和表格数据，文本一致无法证明推论成立。脚本失败留下的草稿只供修复，禁止直接交付。
模板包含示例页时，仅当全部页面确认可替换，才在 create 计划中增加 replace_example_titles，按原顺序列出每页完整标题。脚本在新副本中添加目标页后移除已确认的示例页。不得对需要保留内容的起始稿启用。无标题、带非标准导航或相互链接的模板先单独处理。涉及 python-pptx 内部接口，若版本差异导致失败，改用已确认的无示例页模板副本。
用 python-pptx 1.0+。执行 `python /skills/weekly-skill/slides.py input.pptx plan.json revised.pptx`，输入为真实模板的无示例页副本或起始稿。先运行 audit.py 获取模板版式序号与对象 id。以原文建 plan.json，先填每页来源、主张、秒数和必须出现的原文片段，再生成页面。页码从 1 起，master 与 layout 从 0 起，slots 的键是实际占位符 idx。仅替换唯一匹配的完整文本 run。多 run、图表和复杂媒体按正文流程另行处理，新增或编辑完成后以 edit 模式、空 edits 复核最终版。
脚本重开文件生成 revised.proof.json，含页级来源、主张、版式与母版部件、主题哈希和缺失项。missing 非空则退出失败，保留未完成稿供修复。独立比对每页证据、时长、页脚及导出预览。检查仅覆盖顶层文本与备注，不能自动证明出处真实或版式美观。

## 可编辑交付
用 python-pptx 打开实际模板和起始稿，用 python /skills/weekly-skill/audit.py input.pptx > inventory.json 盘点，已有同版本清单直接复用。对照母版、layout 名、占位符 idx/类型/边界、页面尺寸和主题，逐页建 source_slide → target_layout → placeholder → evidence 对照表。模板必用时以模板本身为底，按 layout 对象 add_slide，按 idx 填充；去除示例页前确认没有需要保留的内容。跨文件重建对象及其媒体、链接和图表数据，禁止直接拷贝悬空 rId。继承主题与母版页脚，正文用真实文本框、表格用原生单元格，图表有数值才建原生图表。照片按比例裁放，保留图例、比例尺和出处。禁止整页截图。
逐页给出一句有依据的标题、一个主证据与必要限定；在模板允许的内容区注明源页或图表号，讲者备注写过渡、解释、限制与秒数，核总时长和硬性页数。用实际字体测行宽，避免自动缩至不可读。保存后重跑 audit.py 检查越界和空页，重开核文本、表格、图表、链接、讲者备注与可编辑性。用 libreoffice -env:UserInstallation=file:///tmp/slideproof --headless --convert-to pdf --outdir /app/output deck.pptx，再 pdftoppm -scale-to 1400 -png 输出各页预览（替换实际路径）。比较页数，逐页看重叠、断字、乱码、裁图和对齐，回改源稿再渲染。无渲染器时记录失败，结构检查不能证明视觉合格。

## 最小调用示例（自备）
plan.json 示例

```json
{"mode":"create","count":1,"seconds":30,"pages":[{"master":0,"layout":0,"slots":{"0":"阶段结果","1":"图 2"},"claim":"阶段结果","source":"示例 图 2","seconds":30,"notes":"解释图 2 的适用范围。"}]}
```
按目标版式重建内容，复核 proof 文件记录的主题哈希与目标模板一致，再比对源稿对象清单。
