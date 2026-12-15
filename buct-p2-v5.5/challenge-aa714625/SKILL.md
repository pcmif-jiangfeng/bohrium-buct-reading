---
name: artwork-check
description: "按 JSON 和 make_figure() 导出科研 TIFF、PDF、EPS，从真实文件生成预检报告并复核交付契约。"
---
# 规范导出与文件检查

## 先找到图稿和验收条件

读 /input/case.json、task.md 和资源清单。列出 case_id、output_contract、要求 JSON、含 make_figure() 的绘图脚本及其数据和字体。先检查脚本与依赖，只运行案例提供的可信作图代码。保留数据、单位、图例、系列顺序、分面和科学含义。只改导出与排版。在 /app/work 以原有相对目录复制作图依赖，用全新目录试跑。输入不完整时明确记录，不拿示例替代。

运行 python /skills/weekly-skill/export_artwork.py 要求.json 作图脚本.py 新输出目录。传绝对路径，measure.py 与入口同目录。Python 3.10+、Matplotlib 3.7+、Pillow，PDF 首选 PyMuPDF，或 pdfinfo、pdftoppm 补测。EPS 需要 gs 或 gswin64c。先查实际可用工具，不臆造环境。多份要求各自运行。

最小自备示例，要求为 {"file_name":"figure.tif","width_mm":85,"height_mm":60,"dpi":300,"compression":"LZW","color_mode":"RGB"}。作图脚本示意

```python
def make_figure():
    import matplotlib.pyplot as plt
    fig,ax=plt.subplots()
    ax.plot([0,1],[1,2])
    return fig
```

示例预期 TIFF 1004×709 像素。另读 preflight.json 和 result.json。严禁将预期值填入 measured。

## 按格式处理

- 文件名必须取 file_name。输入有嵌套时脚本展开叶键并记录点路径。核对原始字段，遇到同名键、复合对象、英寸、点数、MiB、显式容差或不同命名，在工作副本写映射，按原单位和判据回填。不得丢弃不支持的要求。max_bytes 为字节，max_size_mb 按十进制。严禁用 bbox_inches=tight 改变画幅。
- TIFF 在指定画幅按目标 dpi 从原图重绘。用 Pillow 重新解码，核实像素、两轴分辨率、通道、压缩、透明度和字节数。毫米等于像素乘 25.4 再除该轴 dpi。默认允许半个像素取整。ICC 要求用给定配置转换并检查标签，普通 CMYK 转换不能证明符合指定印刷配置。超限先试许可的无损压缩。不得上采样冒充原生细节。
- PDF 复读页面、字形、嵌入字体、Type 3、最细描边、矢量路径和图像。核对字体族和数学符号，检查真实数据曲线仍为矢量。矢量没有整页 dpi。min_image_dpi 是按轴对齐放置框估计的有效值，旋转图需另算变换。若禁止透明，检查软遮罩、图层和 ExtGState 后再下结论。Poppler 环境另用 pdffonts 和 pdfimages -list 检查。
- EPS 读两种 BoundingBox、字体和路径，Ghostscript 实际渲染。字体与线宽解析适用本工具写出的 Matplotlib PostScript，复杂内联命令需单独查验。若源有半透明叠层，先按背景局部合成并保留其他向量，再与源图对照。不允许直接丢弃透明信息。
- 文件头与声明冲突、无预览工具或实测证据不足时保留失败原因。可修复项逐次修正并重新运行，严禁只改通过标志。

## 交付前逐项回读

打开最终 TIFF 或矢量实际渲染图，放大核对四边、图例、负号、上下标、希腊字母、图层和最细线。若挤压，先调内部边距、分面间距、刻度密度与图例锚点，不能缩小到字号下限以下。边缘检查只作筛查，满版设计另核。不得宣称没有实际运行过的软件兼容性。

将契约要求的图稿、preflight.json 和 result.json 放入 /app/output。每条检查包含 required、measured、pass，all_pass 汇总全部硬要求与完整性。将未知项补测，缺证据保留 null 与 false。脚本生成的 result.json 是基础记录，必须按真实 output_contract 补齐或转换字段、类型、枚举、相对路径、case_id 和状态，封闭契约删除额外字段。不要交工作预览或无关样例。最后重读两份 JSON 和图稿，核实文件名、摘要、字节数及各项结论一致。
