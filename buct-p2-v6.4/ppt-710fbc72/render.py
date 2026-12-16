"""Compare editable text to the actual PDF export. python render.py deck.pptx deck.pdf new_dir [min_pt]"""
import hashlib,json,sys,unicodedata
from pathlib import Path
from collections import Counter
from PIL import Image
import pymupdf as pdf
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE

src,proof,out=map(Path,sys.argv[1:4])
min_pt=float(sys.argv[4]) if len(sys.argv)>4 else 0
out.mkdir(parents=True,exist_ok=False)
deck=Presentation(src)
doc=pdf.open(proof)
def norm(text):
    return ''.join(unicodedata.normalize('NFKC',text).split()).replace('\xad','').replace('−','-')
def objects(shapes):
    for obj in shapes:
        if obj.shape_type==MSO_SHAPE_TYPE.GROUP:
            yield from objects(obj.shapes)
        elif obj.has_table:
            for i,row in enumerate(obj.table.rows):
                for j,cell in enumerate(row.cells):
                    if not cell.is_spanned:
                        yield f'{obj.shape_id}[{i},{j}]',cell.text,None
        elif obj.has_text_frame and obj.text.strip():
            for index,para in enumerate(obj.text_frame.paragraphs,1):
                yield f'{obj.shape_id} paragraph {index}',para.text,obj
def visible(s,page,pix):
    # Check the final composite, including overlaid shapes invisible to PDF text extraction.
    image=Image.frombytes('RGB',(pix.width,pix.height),pix.samples).convert('L')
    scale=pix.width/page.rect.width
    def crop(box):
        return image.crop(tuple(round(v*scale) for v in (box & page.rect)))
    def contrast(tile):
        bounds=tile.getextrema()
        if not bounds: return 1
        def linear(v):
            v/=255
            return v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4
        return (linear(bounds[1])+.05)/(linear(bounds[0])+.05)
    if contrast(image)<1.15:
        return ['blank or near-uniform page']
    issues=[]
    for block in page.get_text('rawdict',flags=pdf.TEXTFLAGS_RAWDICT & ~pdf.TEXT_PRESERVE_IMAGES)['blocks']:
        for line in block.get('lines',[]):
            for span in line['spans']:
                misses=[]
                for char in span['chars']:
                    if not char['c'].isalnum():continue
                    box=pdf.Rect(char['bbox'])
                    if box.width*scale<3:continue
                    if contrast(crop(box))<2.0:misses.append(char['c'])
                if misses:
                    issues.append(f"hidden or faint text at {tuple(round(v) for v in span['bbox'])}: {''.join(misses[:16])}")
    for obj in s.shapes:
        if obj.shape_type!=MSO_SHAPE_TYPE.PICTURE:continue
        area=pdf.Rect(obj.left,obj.top,obj.left+obj.width,obj.top+obj.height)
        area*=pdf.Matrix(page.rect.width/deck.slide_width,page.rect.height/deck.slide_height)
        if contrast(crop(area))<1.15:issues.append('empty picture region '+str(obj.shape_id))
    return issues

def audit(s,page):
    issues=[]
    sx=page.rect.width/deck.slide_width
    sy=page.rect.height/deck.slide_height
    if abs(sx/sy-1)>.005:issues.append('aspect ratio differs')
    runs=[]
    for block in page.get_text('dict',flags=pdf.TEXTFLAGS_DICT & ~pdf.TEXT_PRESERVE_IMAGES)['blocks']:
        for line in block.get('lines',[]):
            for span in line['spans']:
                txt=norm(span['text'])
                if not txt:continue
                box=pdf.Rect(span['bbox'])
                runs.append((box,txt))
                if '\ufffd' in txt:issues.append('missing glyph: '+txt[:36])
                if min_pt and span['size']<min_pt-.15:issues.append(f"small type {span['size']:.1f} pt: {txt[:36]}")
    all_text=''.join(t for _,t in runs)
    counts=Counter()
    for key,text,obj in objects(s.shapes):
        target=norm(text)
        if not target:continue
        counts[target]+=1
        if all_text.count(target)<counts[target]:
            issues.append(f'missing or split text {key}: {target[:42]}')
        if obj is None:continue
        if obj.rotation or obj._element.getparent().tag.endswith('}grpSp'):
            issues.append(f'inspect rotation/group {key}')
            continue
        if None in (obj.left,obj.top,obj.width,obj.height):
            issues.append(f'unresolved bounds {key}')
            continue
        rect=pdf.Rect(obj.left*sx,obj.top*sy,(obj.left+obj.width)*sx,(obj.top+obj.height)*sy)
        # Slight allowance for font ascenders and PDF rounding.
        margin=pdf.Rect(rect.x0-3,rect.y0-4,rect.x1+3,rect.y1+4)
        if not page.rect.contains(rect) and not (page.rect+(-1,-1,1,1)).contains(rect):
            issues.append('outside page '+key)
        if target not in ''.join(t for b,t in runs if margin.contains(b)):
            issues.append('outside frame or misplaced '+key)
    for i,(box,txt) in enumerate(runs):
        for other,label in runs[:i]:
            common=(box & other).get_area()
            if common>0.42*min(box.get_area(),other.get_area()) and common>6:
                issues.append('possible collision: '+txt[:18]+' / '+label[:18])
    return list(dict.fromkeys(issues))
result=dict(pptx_sha256=hashlib.sha256(src.read_bytes()).hexdigest(),pdf_sha256=hashlib.sha256(proof.read_bytes()).hexdigest(),
            expected=len(deck.slides),actual=len(doc),pages=[],min_pt=min_pt)
for i,page in enumerate(doc):
    pix=page.get_pixmap(matrix=pdf.Matrix(1280/page.rect.width,1280/page.rect.width))
    pix.save(out/f'{i+1}.png')
    issues=audit(deck.slides[i],page) if i<len(deck.slides) else ['unexpected page']
    if i<len(deck.slides): issues.extend(visible(deck.slides[i],page,pix))
    result['pages'].append(dict(page=i+1,issues=issues))
result['pass']=bool(len(doc)) and len(doc)==len(deck.slides) and not any(p['issues'] for p in result['pages'])
(out/'audit.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
if not result['pass']:sys.exit('inspect exported pages and audit.json before delivery')
