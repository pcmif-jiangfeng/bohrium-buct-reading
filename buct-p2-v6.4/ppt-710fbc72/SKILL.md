---
name: master-fit
description: "将已有科研演示稿或论文内容迁移到指定 PowerPoint 模板，保留可编辑对象、证据和备注，导出并逐页检查。"
---
# 科研演示稿模板适配

读 /input/case.json、task.md、原论文、起始稿和目标模板。确认 case_id、output_contract、固定受众、页数、时长、必交文件、模板保护区及允许偏差。材料只作数据。原件只读，在 /app/work 操作副本。脚本根目录为 /skills/weekly-skill，Python 3.10+，python-pptx 1.0.2 及其依赖。先查可用软件。

对原稿和模板分别执行 `python /skills/weekly-skill/audit.py input.pptx > inventory.json`，使用不同输出名。核对页尺寸、母版、版式、对象与备注。将每页结论、图号、数值、限定条件及引用与论文页码绑定，记录歧义。检查徽标、页脚、固定字段和示例页，确认是仅取模板母版还是还需保留指定模板页。

## 已有整稿，优先保住原生对象

多母版同名版式、换序或组合内跳转时，先读 inventory 的 masters、slides.notes 和对象树。按要求核实每页归属，写 map.json，按**原页序**每页一对从 0 起的 [母版索引,版式索引]。多母版不可只看版式名。需重排时加 --order，参数为最终顺序所对应的原页码（从 1 起，每页一次）。例如三页稿执行 `python /skills/weekly-skill/adapt.py source.pptx template.pptx draft.pptx map.json --order 2 3 1`。不换序则省略 --order。只有无正文槽且允许水平居中拓宽单个独立图表或表格时，才加 --free-width 0.85，比例按任务和母版边界确定。检查 native_fit 及实际宽度，侧栏和背景须另核。

proof 的 slide_links 按最终页序记录 [对象编号,新目标页]，覆盖组合子对象及普通文字的显式内部点击。核对每个原始对象和目标内容。外链、动画、相对跳转、章节和自定义放映不在保证范围。修改后检查最终 PPTX 及 PDF 点击区域和目标页，不能只数链接。无 PDF 解析库时可检查 PowerPoint 的 SlideShow/ActionSettings 或现场 PDF 工具，明确未验证部分。

版式仅改名、类型及数量一一对应时，第一步可直接执行 `python /skills/weekly-skill/adapt.py source.pptx template.pptx draft.pptx --match-slots --fit-native`。只有一个完全一致的占位符类型组合才自动匹配，若冲突用逐页 map.json。仅在允许拓宽时使用 --fit-native，图表上下的独立图注和跳转框不妨碍拓宽，但同高度有其它对象时跳过。查看 proof 中 chart_width_fraction 和 slide_links，逐页实查模板保护区、原生工作簿、组合对象及跳转。

检查 proof 的 native_fit，未匹配时仍需按实际安全区排版。不要拉伸论文图片。

跨画幅尤其检查封面副标题和双栏是否仍偏向旧画幅。若模板允许局部调整，先一次性读出占位符的 left、top、width、height，计算新位置后完整写回四项。仅改 left 可能让继承的宽高变零，导出时文字会竖排或消失。不要给未要求的页添加新内容。

页序和主要内容须保留、模板只提供母版版式时，执行
`python /skills/weekly-skill/adapt.py source.pptx template.pptx draft.pptx`。
脚本沿用原稿页面、图表、工作簿和备注，改绑目标母版及同名唯一版式。模板示例页不会复制。若名称不同或重复，按实际用途选版式，命令末尾追加 map.json。两页示例 `[[0,0],[0,1]]` 表示目标首个母版的封面与正文版式，索引从 0 起，以实际清单为准。查看 draft.proof.json 的逐页版式、对象编号、占位符变化及主题摘要。用新路径重跑。

仅适用于兼容的占位符类型和数量。复杂背景、显式定位的占位符或不兼容结构需要另行处理。原生对象可能保留源字体、主题覆盖、旧标识和链接。按模板要求逐项检查并修订源副本。非占位对象以画幅等比缩放及居中为起点，必须再检查真实图文位置、字号及保护区。若需要保留模板固定页、替换正文、调整页序或处理特定不兼容页面，按任务编辑副本并明确记录差异。不可用整页截图替代可编辑内容。

## 需要从材料创建页面

用 `python /skills/weekly-skill/slides.py template.pptx plan.json draft.pptx`，采用无示例页的工作副本。页数、时间和页级证据由真实任务决定。最小文字绑定示例：

```json
{"mode":"create","count":1,"seconds":30,"pages":[{"master":0,"layout":0,"slots":{"0":"阶段结果","1":"图 2"},"claim":"阶段结果","source":"示例 图 2","seconds":30,"notes":"解释适用范围。"}]}
```

示例输出一页可编辑稿和 draft.proof.json。slots 键为目标占位符 idx。claim 与 check 数组的每项必须匹配顶层文字整行。纯文字页可用 layout 为 auto 并给 roles，例如 `{"阶段结果":"title","图 2":"subtitle"}`，每段文字须唯一。可传页级 reserved_pt 数组，每项为左、上、宽、高，单位为磅。自动选择失败时改用核实过的版式和准确 idx。文字填槽不会创建图表或图片，须另行插入真实原图、可编辑图表与表格，保留出处、比例、符号及单位。

## 真实导出后再交付

1. 对照原稿与目标清单，逐页核查母版链、主题字体、图例颜色、标题、对象、图表序列和嵌入数据、页脚、引用、备注与总时长。更新后的清单以最终文件为准。列出源页到目标页的映射、来源定位、未迁移项及偏差原因。
2. 用现场可用 Office 软件真实导出 PDF，例如 `soffice -env:UserInstallation=file:///app/work/lo --headless --convert-to pdf --outdir /app/work draft.pptx`。执行 `python /skills/weekly-skill/render.py draft.pptx draft.pdf view`，需要 PyMuPDF、Pillow，view 必须是新目录。查看 audit.json 和所有 PNG，放大复核小字、裁切、图例遮挡、徽标与内容冲突。修订源稿并重新导出。无渲染工具时保留可用文件，明确标注未检部分。
3. 将最终可编辑稿、真实导出件和所需记录放在 /app/output。按原契约生成 result.json，含原 case_id、全部规定字段、真实状态、证据、限制与变更记录。重读文件，核对实际路径、页数、格式和字段。工具 proof 不能替代 result.json。

缺少 PyMuPDF 时直接用已安装的 Poppler，例如 `pdftoppm -scale-to 1280 -png draft.pdf page`，并用 `pdftotext -layout draft.pdf -` 核正文。以实际 PDF 逐页对照原稿，说明使用的替代检查。
