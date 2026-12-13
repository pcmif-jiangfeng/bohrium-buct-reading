# 好任务
为已有 make_figure() 脚本的作者按 JSON 导出 TIFF、PDF 或 EPS，防止只看保存参数遗漏实际尺寸偏差。不能从低分辨率位图恢复细节。

# 好作品
从 SKILL.md 进入，按案例约束执行下列步骤。export_artwork.py 与入口同目录。迁移时替换示例输入、字段映射和输出限制，重新运行并复核。

## 逐条实测
1. 检查提供的绘图代码及依赖，确认仅在隔离工作目录生成图形。复制 export_artwork.py 到工作目录。Python、matplotlib 3.7+、Pillow 10+；PDF 使用 PyMuPDF 或 Poppler。运行 python export_artwork.py spec.json plot.py /app/output。脚本支持 file_name、format、width_mm、height_mm、dpi、color_mode、compression、transparent、max_bytes、font_family、min_font_pt、min_linewidth_pt、fonts_embedded。按实际配置映射嵌套键、英寸与字节单位，多规格独立子目录执行，最终按原键和原单位回填。未知项必须补测或置空且不通过。
2. TIFF 核像素、两轴 dpi、色彩通道、压缩标签与物理尺寸，按原容差比较。需要 ICC 则用给定 profile 转换并复读。PDF 用 pdffonts、pdfimages -list 和页面路径核嵌入、Type 3、图像有效分辨率与非整页栅格化；EPS 用 gs -dSAFER -dBATCH -dNOPAUSE -dEPSCrop -sDEVICE=png16m -r150 -sOutputFile=preview.png fig.eps 并查 BoundingBox、字体资源和实际描边。矢量无全局 dpi。禁止把源对象值当成实测值。
3. 核透明叠加改变，必要时对局部按底色合成，保留其他矢量对象。检查所有边缘、图例、数学符号与原图；有遮挡先调布局再重导，不用 tight 裁掉指定画幅。把额外测量与工具证据合并进 preflight.json，逐项 required、measured、pass，按全部必需项重算 all_pass；无法渲染必须说明。另交 result.json。

示例：spec.json 为 {"file_name":"a.tif","width_mm":25.4,"height_mm":25.4,"dpi":300,"color_mode":"RGB","compression":"lzw"}，plot.py 定义 def make_figure(): import matplotlib.pyplot as plt; return plt.figure()。运行上述命令，预期 300×300 像素和检查记录，仅演示接口。

# 好效果
自备折线图经 TIFF 回读核对了尺寸、LZW、RGB 和分辨率；PDF 核了页面尺寸，EPS 核了文件头边界。未验证 EPS 在外部软件的显示，未知配置须补充实测。
以上为自备样例，不代表平台评测结果。
