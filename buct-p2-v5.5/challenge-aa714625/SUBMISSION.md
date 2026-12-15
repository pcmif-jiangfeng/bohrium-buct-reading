# 好任务
面向已有 Matplotlib 图稿的论文作者，按投稿规范生成 TIFF、PDF 或 EPS。保存参数无法证明图稿可打开、尺寸正确或文字完整。输入为 JSON 与 make_figure() 作图脚本，不改研究数据，不从低清图片恢复细节。

# 好作品
从 SKILL.md 进入。运行 python export_artwork.py 要求.json 作图脚本.py 新目录。入口控制尺寸、字体、描边和导出。measure.py 复读文件，记录图像内容、页面边界、字体、大小、来源摘要和未通过原因。先修复再导出，依据案例契约交命名图稿、preflight.json 和 result.json。需要 Python、Matplotlib、Pillow，矢量复核另需 PyMuPDF 或 Poppler、Ghostscript。

# 好效果
自备双面板曲线在 155×82 mm 画幅下实测 RGB、CMYK、灰度 LZW TIFF，另以 PyMuPDF 检查 PDF、Ghostscript 渲染 EPS。旧版对画外文字和缺失 EPS 渲染程序仍会报通过，现均能检出。另测空白图、字节超限、未知要求和扩展名冲突。符号语义、复杂透明叠层和印刷配置仍需逐项核验。未测试印厂软件或平台隐藏案例。
