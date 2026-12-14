# 好任务
为已有 make_figure() 脚本的作者按 JSON 导出 TIFF、PDF 或 EPS，防止只看保存参数遗漏实际尺寸偏差。不能从低分辨率位图恢复细节。

# 好作品
从 SKILL.md 进入，按案例约束执行下列步骤。export_artwork.py 与入口同目录。迁移时替换示例输入、字段映射和输出限制，重新运行并复核。

## 逐条实测
1. 检查提供的绘图代码及依赖，确认仅在隔离工作目录生成图形。复制 export_artwork.py 到工作目录。Python、matplotlib 3.7+、Pillow 10+；PDF 使用 PyMuPDF 或 Poppler。运行 python export_artwork.py spec.json plot.py /app/output。脚本支持 file_name、format、width_mm、height_mm、dpi、color_mode、compression、transparent、max_bytes、font_family、min_font_pt、min_linewidth_pt、fonts_embedded。按实际配置映射嵌套键、英寸与字节单位，多规格独立子目录执行，最终按原键和原单位回填。未知项必须补测或置空且不通过。
2. TIFF 核像素、两轴 dpi、色彩通道、压缩标签与物理尺寸，按原容差比较。需要 ICC 则用给定 profile 转换并复读。PDF 用 pdffonts、pdfimages -list 和页面路径核嵌入、Type 3、图像有效分辨率与非整页栅格化；EPS 用 gs -dSAFER -dBATCH -dNOPAUSE -dEPSCrop -sDEVICE=png16m -r150 -sOutputFile=preview.png fig.eps 并查 BoundingBox、字体资源和实际描边。矢量无全局 dpi。禁止把源对象值当成实测值。
3. 核透明叠加改变，必要时对局部按底色合成，保留其他矢量对象。检查所有边缘、图例、数学符号与原图；有遮挡先调布局再重导，不用 tight 裁掉指定画幅。把额外测量与工具证据合并进 preflight.json，逐项 required、measured、pass，按全部必需项重算 all_pass；无法渲染必须说明。另交 result.json。

## 案例执行约定
只在以下分支与实际任务一致时采用。保留原契约，即使示例另有命名。将工具产物映射到案例要求的路径与字段，不得直接把工具报告改名为 result.json。先写核验表，列出每条要求、来源、目标文件、实测证据、偏差与状态；材料缺失不得编造。记录命令、版本、失败原因与修复前后。每次复跑用新目录，只有检查通过的文件进入最终交付目录。
### 导出失败的处理
min_linewidth_pt 覆盖有描边的折线、标记边缘、坐标轴和集合，保持原本的零线宽。核验 PDF 时用 PyMuPDF 读取实际路径、字号、字体名与嵌入信息。字体名忽略空白和常见字重后缀；带数学字体的混排必须按案例字体白名单逐项复核。仅装 Poppler 时可检查尺寸与渲染，无法确认的字体和线宽仍标为未通过。
导出前检查后缀与配置一致。脚本输出的 source_text_outside_canvas 是源图包围框警报，须与最终渲染交叉核对，不能视为文件属性。遇到裁切先扩大内部边距，再用同一尺寸重绘。EPS 有 Ghostscript 时自动渲染预览；缺工具时只报告文件头测量。PDF 有 PyMuPDF 时检查实际字体大小、路径数量和嵌入情况。仅检查到路径不能证明数据曲线全部为矢量。all_pass 只汇总配置项，原配置若有嵌套或异名项须逐项补全原要求与实测后再计算，未验证项保留 false。禁止删除未通过项。

示例：spec.json 为 {"file_name":"a.tif","width_mm":25.4,"height_mm":25.4,"dpi":300,"color_mode":"RGB","compression":"lzw"}，plot.py 定义 def make_figure(): import matplotlib.pyplot as plt; return plt.figure()。运行上述命令，预期 300×300 像素和检查记录，仅演示接口。
示例不通过项为 max_bytes=1，必须保留实际字节数并将 all_pass 设为 false。

# 好效果
85×60 mm、600 dpi、LZW RGB 的 TIFF 回读为 2008×1417 像素；核了 PDF 页面、EPS 边界，另测超出字节上限及扩展名冲突。未验证 EPS 外部显示。90×72 mm 的另一个 PDF 样例中，坐标轴原为 0.8 pt，修订后 PyMuPDF 读得最小线宽 1 pt、最小字号 12 pt，DejaVu Sans 已嵌入。
以上为自备样例，不代表平台评测结果。
