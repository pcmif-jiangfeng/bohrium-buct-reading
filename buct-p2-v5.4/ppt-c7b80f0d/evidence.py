"""Local checks for PDF text, not a semantic verifier for arbitrary figures."""
import re
import unicodedata
from decimal import Decimal

def norm(text):
    return ' '.join(unicodedata.normalize('NFKC',text).replace('−','-').split())

measurement=re.compile(r'(?<![A-Za-z0-9.+-])([+-]?\d+(?:\.\d+)?)\s*(mAh\s*g-1|Wh\s*kg-1|mAh|mV|V|mA|mW|mg|g|M|°C|C|%|(?:repeated )?cycles?|次|圈)(?![A-Za-z0-9/%])')
def quantities(text):
    values=[]
    # Carry the final unit back to the first endpoint only for explicit numeric ranges.
    text=re.sub(r'(\d+(?:\.\d+)?)\s*(?:至|到|and|to|–)\s*(\d+(?:\.\d+)?)\s*(mV|V|mg|%|°C|M)(?![a-zA-Z])',r'\1 \3 ; \2 \3',norm(text))
    for number,unit in measurement.findall(text):
        unit='cycles' if unit in ('圈','次') or 'cycle' in unit else unit.replace(' ','')
        values.append((Decimal(number),unit))
    return values

def check_support(doc,spec,claim):
    pos=spec['page']
    if type(pos)!=int or not 1<=pos<=len(doc): raise ValueError('invalid evidence page')
    quote=norm(spec['quote'])
    if len(quote)<16: raise ValueError('need a contextual quotation')
    hits=[b for b in doc[pos-1].get_text('blocks') for _ in range(norm(b[4]).count(quote))]
    if len(hits)!=1: raise ValueError('quote not unique within a single evidence block')
    result=dict(page=pos,block=list(hits[0][:4]),quote=quote,verification='text only')
    observed=quantities(claim)
    reference=quantities(quote)
    if observed and 'pair' not in spec:
        for value,unit in observed:
            if (value,unit) not in reference:
                raise ValueError('unsupported quantity or unit: '+str(value)+' '+unit)
        result['verification']='quantity matches only; verify interpretation'
    if '%' in norm(claim) and '保持率' in claim and not re.search(r'retention|保持率',quote,re.I):
        raise ValueError('retention metric absent')
    if '损失率' in claim and not re.search(r'loss|损失率',quote,re.I):
        raise ValueError('loss metric absent')
    # A parallel list in a "respectively" statement is a positional mapping.
    if 'pair' in spec:
        if not re.search(r'\brespectively\b|分别',quote,re.I): raise ValueError('no ordered relation')
        lists=spec['pair']
        if len(lists)!=2: raise ValueError('two parallel lists required')
        indices=[]
        spans=[]
        for entry in lists:
            unit=norm(entry['unit'])
            numbers=entry['values']
            if not unit or len(numbers)<2 or not all(isinstance(n,str) and re.fullmatch(r'-?\d+(?:\.\d+)?',n) for n in numbers):
                raise ValueError('use exact decimal strings')
            rx=r'(?<![\d.,+\-])'+r',\s*(?:and\s+)?'.join(map(re.escape,numbers))+r'\s*'+re.escape(unit)+r'(?![\w/%])'
            match=re.search(rx,quote)
            if not match or re.search(r'\d,\s*(?:and\s+)?$',quote[:match.start()]):
                raise ValueError('source sequence or unit mismatch')
            spans.append(match.span())
            term=norm(entry['selected'])
            if not re.search(r'(?<![\d.+\-])'+re.escape(term)+r'\s*'+re.escape(unit)+r'(?![a-zA-Z0-9/%])',norm(claim)):
                raise ValueError('value and unit missing in claim')
            if numbers.count(term)!=1: raise ValueError('ambiguous selected value')
            indices.append(numbers.index(term))
        if spans[0][1]>spans[1][0] or len(lists[0]['values'])!=len(lists[1]['values']) or indices[0]!=indices[1]:
            raise ValueError('mismatched corresponding values')
        selected=quantities(' ; '.join(x['selected']+' '+x['unit'] for x in lists))
        if any(v not in selected for v in observed):
            raise ValueError('additional quantity not supported by selected pair')
        result.update(verification='ordered pair only',position=indices[0]+1)
    return result

def check_crop(page,rect,item,claim,source,lang_dir=None):
    text=norm(page.get_text(clip=rect))
    scanned=False
    if not text and item.get('ocr'):
        import pymupdf
        with pymupdf.open() as cropped:
            p=cropped.new_page(width=rect.width,height=rect.height)
            p.insert_image(p.rect,pixmap=page.get_pixmap(clip=rect,dpi=240))
            tp=p.get_textpage_ocr(language=item['ocr'],dpi=240,full=True,tessdata=lang_dir)
            text=norm(tp.extractText())
            scanned=True
    anchor=norm(item.get('anchor',''))
    if not anchor:
        raise ValueError('need a unique figure anchor in the crop')
    # Avoid a leading match on 10, 1a, 1.2, or 1-2.
    token=r'(?<![a-zA-Z0-9])'+re.escape(anchor)+r'(?![a-zA-Z0-9]|[.\-]\d)'
    if len(re.findall(token,text,re.I))!=1:
        raise ValueError('figure anchor absent or ambiguous')
    pattern=r'(?:Fig(?:ure)?\.?|图)\s*(\d+(?:[.-]\d+)*[a-z]?)'
    number=re.search(pattern,anchor,re.I)
    citations=re.findall(pattern,norm(source),re.I)
    if number and citations and number[1].lower() not in {x.lower() for x in citations}:
        raise ValueError('source citation disagrees with crop')
    result={'anchor':anchor,'claim_check':'manual review required','ocr':scanned}
    if 'support' in item:
        result['support']=check_support(page.parent,item['support'],claim)
    if scanned:
        result['ocr_review']='Inspect crop visually before release; no automatic numeric approval'
        return result
    match=re.search(r'([A-Za-z0-9_-]+)\s*组[^比\n]{0,32}比\s*([A-Za-z0-9_-]+)\s*组\s*(高|低)\s*(\d+(?:\.\d+)?)\s*([A-Za-zμ%/0-9]+)',norm(claim))
    if not match:
        return result
    left,right,direction,amount,unit=match.groups()
    if left==right or not re.search(r'(?<![A-Za-zμ/])'+re.escape(unit)+r'(?![A-Za-zμ/0-9])',text):
        raise ValueError('group or unit mismatch')
    words=page.get_text('words',clip=rect)
    def value(label):
        # Inline label=value or one isolated value level with a row label.
        literal=re.escape(label)
        inline=re.findall(r'(?<![A-Za-z0-9])'+literal+r'\s*[:=]\s*([+-]?\d+(?:\.\d+)?)(?![\d.eE])\s*([a-zA-Zμ%/0-9]*)',text)
        if any(u and u!=unit for _,u in inline):
            raise ValueError('group unit mismatch')
        values=[n for n,u in inline]
        if not values:
            labels=[w for w in words if norm(w[4])==label]
            if len(labels)!=1: raise ValueError('ambiguous group label')
            w=labels[0]
            values=[norm(v[4]) for v in words if v[0]>=w[2] and
                    abs((v[1]+v[3]-w[1]-w[3])/2)<(w[3]-w[1])*.45 and
                    re.fullmatch(r'[+-]?\d+(?:\.\d+)?',norm(v[4]))]
        if len(values)!=1: raise ValueError('ambiguous group evidence')
        return Decimal(values[0])
    a,b=value(left),value(right)
    if not Decimal(amount) or a-b!=Decimal(amount)*(1 if direction=='高' else -1):
        raise ValueError('claim direction or magnitude contradicts figure')
    result.update(claim_check='numeric difference only',values={left:str(a),right:str(b)},unit=unit)
    return result
