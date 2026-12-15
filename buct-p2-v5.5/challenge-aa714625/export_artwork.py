"""Export a reviewed matplotlib make_figure script and inspect the saved artifact."""
from pathlib import Path
import sys,json,runpy,re,subprocess,io
import matplotlib as mpl
mpl.use('Agg')
from PIL import Image

config,script,out=map(Path,sys.argv[1:])
from measure import settings,finish,eps_extra,pdf_extra
import warnings,os
c,flat,case_id=settings(config)
issues=[]
def capture(msg,category,filename,lineno,file=None,line=None):
    if 'Glyph ' in str(msg) or 'layout not applied' in str(msg):
        if str(msg) not in issues:issues.append(str(msg))
    else:print(msg,file=sys.stderr)
warnings.showwarning=capture
out.mkdir(parents=True,exist_ok=True)
dst=out/c['file_name']
if any(p.exists() for p in (dst,out/'preview.png',out/'result.json',out/'preflight.json')):
    raise ValueError('use fresh output directory')
if dst.name!=c['file_name'] or dst.is_symlink() or dst.suffix.lower() not in ('.tiff','.tif','.pdf','.eps'):
    raise ValueError('expected a local TIFF, PDF or EPS name')
fmt=c.get('format',dst.suffix[1:]).lower()
if fmt=='tif': fmt='tiff'
if fmt != {'.tif':'tiff','.tiff':'tiff','.pdf':'pdf','.eps':'eps'}[dst.suffix.lower()]:
    raise ValueError('extension and requested format disagree')
dpi=int(c.get('dpi',300))
mpl.rcParams.update({'pdf.fonttype':42,'ps.fonttype':42,'savefig.bbox':None})
sys.path.insert(0,str(script.resolve().parent))
cwd=Path.cwd()
config,script,out,dst=[p.resolve() for p in (config,script,out,dst)]
try:
    os.chdir(script.parent)
    fig=runpy.run_path(str(script))['make_figure']()
finally:os.chdir(cwd)
from matplotlib.backends.backend_agg import FigureCanvasAgg
canvas=FigureCanvasAgg(fig)
w,h=fig.get_size_inches()*25.4
width,height=c.get('width_mm',w),c.get('height_mm',h)
if fmt=='tiff':
    width,height=[(round(v*dpi/25.4)+0.0001)*25.4/dpi for v in (width,height)]
fig.set_size_inches(width/25.4,height/25.4)
from matplotlib.text import Text
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.collections import Collection
canvas.draw()
for t in fig.findobj(Text):
    if 'font_family' in c: t.set_fontfamily(c['font_family'])
    if 'min_font_pt' in c: t.set_fontsize(max(c['min_font_pt'],t.get_fontsize()))
if 'min_linewidth_pt' in c:
    floor=c['min_linewidth_pt']
    for line in fig.findobj(lambda a:isinstance(a,(Line2D,Patch))):
        if 0<line.get_linewidth()<floor:
            line.set_linewidth(floor)
        if isinstance(line,Line2D) and 0<line.get_markeredgewidth()<floor:
            line.set_markeredgewidth(floor)
    for collection in fig.findobj(Collection):
        if len(collection.get_edgecolors()):
            collection.set_linewidths([max(w,floor) if w else w for w in collection.get_linewidths()])
if fmt=='eps' and any(isinstance(a,(int,float)) and 0<a<1 for a in
                     (obj.get_alpha() for obj in fig.findobj())):
    issues.append('Review translucent layers before EPS delivery')
if not fig.get_layout_engine():
    boxes=[ax.get_position() for ax in fig.axes]
    if boxes and all(ax.get_subplotspec() is not None for ax in fig.axes) and not any(a.overlaps(b) for i,a in enumerate(boxes) for b in boxes[:i]):
        fig.tight_layout(pad=1.1)
renderer=canvas.get_renderer()
painted=set()
draw_text=renderer.draw_text
def mark_text(*args,**kw):
    painted.add(kw.get('mtext'))
    return draw_text(*args,**kw)
renderer.draw_text=mark_text
canvas.draw()
renderer.draw_text=draw_text
overflow=[]
for t in fig.findobj(Text):
    if t not in painted and t not in fig.texts and t not in [txt for ax in fig.axes for txt in ax.texts]:continue
    if not t.get_visible() or not t.get_text().strip(): continue
    box=t.get_window_extent(renderer)
    if box.width and box.height and (box.x0<0 or box.y0<0 or box.x1>fig.bbox.width or box.y1>fig.bbox.height):
        overflow.append(t.get_text())
observed={'file_name':dst.name}
def normalize(v):
    return {'lzw':'tiff_lzw','none':'raw','uncompressed':'raw','deflate':'tiff_adobe_deflate','zip':'tiff_adobe_deflate','tif':'tiff','grayscale':'l'}.get(str(v).lower(),str(v).lower())
with mpl.rc_context({'pdf.fonttype':42,'ps.fonttype':42,'savefig.bbox':None}):
    if fmt=='tiff':
        buf=io.BytesIO()
        fig.savefig(buf,format='png',dpi=dpi,transparent=c.get('transparent',False))
        mode=c.get('color_mode','RGBA' if c.get('transparent') else 'RGB').upper()
        raster=Image.open(buf).convert('RGBA')
        if mode!='RGBA':
            raster=Image.alpha_composite(Image.new('RGBA',raster.size,'white'),raster)
        im=raster.convert('L' if mode in ('GRAYSCALE','GRAY','GREYSCALE') else mode)
        im.save(dst,format='TIFF',dpi=(dpi,dpi),compression=normalize(c.get('compression','raw')))
        with Image.open(dst) as im:
            im.load()
            x,y=im.info['dpi']
            observed.update(format=im.format,dpi=[float(x),float(y)],color_mode=im.mode,
                compression=im.info.get('compression'),width_mm=25.4*im.width/x,height_mm=25.4*im.height/y,
                pixels=im.size,transparent='A' in im.getbands() and im.getchannel('A').getextrema()[0]<255)
    else:
        fig.savefig(dst,format=fmt,dpi=dpi,transparent=c.get('transparent',False))
        raw=dst.read_bytes()
        if raw.startswith(b'%PDF'):
            observed['format']='PDF'
            try:
                try:
                    import pymupdf as fitz
                except ImportError:
                    import fitz
                with fitz.open(dst) as doc:
                    page=doc[0]
                    page.get_pixmap(dpi=180).save(str(out/'preview.png'))
                    pdf_extra(doc,page,observed)
                    fonts=page.get_fonts()
                    drawings=page.get_drawings()
                    lines=[p['width'] for p in drawings if p.get('width')]
                    spans=[s for block in page.get_text('dict')['blocks'] for line in block.get('lines',[]) for s in line['spans'] if s['text'].strip()]
                    observed['rendered']=True
                    observed['font_family']=sorted({s['font'].split('+')[-1] for s in spans})
                    observed.update(min_font_pt=min((s['size'] for s in spans),default=None),
                        vector_paths=len(drawings),has_vector=bool(drawings))
                    observed.update(width_mm=page.rect.width*25.4/72,height_mm=page.rect.height*25.4/72,
                        fonts=[f[3] for f in fonts],fonts_embedded=bool(fonts) and all(bool(doc.extract_font(f[0])[3]) for f in fonts),
                        min_linewidth_pt=min(lines,default=None),images=len(page.get_images()),paths=len(page.get_drawings()))
            except ImportError:
                info=subprocess.check_output(['pdfinfo',str(dst)]).decode(errors='replace')
                a,b=re.search(r'Page size:\s+([\d.]+) x ([\d.]+)',info).groups()
                observed.update(width_mm=float(a)*25.4/72,height_mm=float(b)*25.4/72)
                subprocess.run(['pdftoppm','-singlefile','-png','-scale-to','1000',str(dst),str(out/'preview')],check=True)
                with Image.open(out/'preview.png') as preview:
                    preview.load()
                    observed['rendered']=True
        elif raw.startswith(b'%!PS') and b'EPSF' in raw[:80]:
            a,b,d,e=map(float,re.search(rb'^%%HiResBoundingBox: (.*)$',raw,re.M)[1].split())
            observed.update(format='EPS',width_mm=(d-a)*25.4/72,height_mm=(e-b)*25.4/72)
            import shutil
            eps_extra(raw,observed)
            gs=shutil.which('gs') or shutil.which('gswin64c')
            if gs:
                subprocess.run([gs,'-dSAFER','-dBATCH','-dNOPAUSE','-dEPSCrop','-sDEVICE=png16m',
                    '-r150','-sOutputFile='+str(out/'preview.png'),str(dst)],check=True)
                with Image.open(out/'preview.png') as preview:
                    preview.load()
                    observed['rendered']=True
observed['max_bytes']=dst.stat().st_size
def check(k,v,m):
    if m is None: return False
    if k=='dpi': return all(abs(a-v)<0.01 for a in m)
    if k in ('width_mm','height_mm'): return abs(m-v)<=(12.71/dpi if fmt=='tiff' else 0.01)
    if k.startswith('max_'): return m<=v
    if k=='color_mode' and str(v).lower() in ('gray','grey','greyscale'):return m=='L'
    if k=='font_family':
        def name(s): return re.sub(r'[\s_-]+','',s).lower()
        return bool(m) and all(name(f) in {name(v)+style for style in ('','regular','bold','italic','oblique','bolditalic','boldoblique')} for f in m)
    if k.startswith('min_'): return m>=v
    if k in ('format','compression','color_mode'): return normalize(m)==normalize(v)
    return m==v
finish(out,dst,flat,observed,check,overflow,issues,case_id,config,script)

