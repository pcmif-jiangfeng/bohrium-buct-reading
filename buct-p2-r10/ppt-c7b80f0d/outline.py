"""Extractive first cut from sectioned material. No model calls or prefilled pages."""
from pathlib import Path
from pptx import Presentation
from pptx.enum.shapes import PP_PLACEHOLDER as PH
import hashlib,json,sys,subprocess,re,os,shutil,unicodedata

HEAD={
'question':r'研究问题|背景|前言|目的|引言|研究目的|introduction|objectives?|background|research question',
'method':r'研究方法|方法|实验方法|材料与方法|试验设计|实验|methods?|materials and methods|research methodology|methodology|experimental(?: setup| section)?',
'result':r'结果(?:与讨论)?|实验结果|研究结果|results?(?: and discussion)?|findings',
'limit':r'局限(?:性)?|研究局限|限制|局限与展望|(?:study )?limitations?|limitations and future work',
'close':r'总结|结论(?:与展望)?|conclusions?|summary',
'discussion':r'讨论|discussion',
'skip':r'摘要|abstract|参考文献|references|bibliography|acknowledg(?:e)?ments|附录|appendix'}
def read(path):
    ext=path.suffix.lower()
    if ext=='.docx':
        from docx import Document
        for i,p in enumerate(Document(path).paragraphs,1):yield '¶'+str(i),p.text
    elif ext=='.pdf':
        try:import pymupdf
        except ImportError:
            if not shutil.which('pdftotext'):raise ValueError('need PyMuPDF or pdftotext; check OCR')
            pages=subprocess.check_output(['pdftotext','-enc','UTF-8',str(path.resolve()),'-']).decode().rstrip('\f').split('\f')
        else:
            with pymupdf.open(path) as doc:pages=[p.get_text(sort=True) for p in doc]
        for i,v in enumerate(pages,1):
            if not v.strip():raise ValueError(f'blank or scanned p.{i}; verify/OCR first')
            yield 'p.'+str(i),v
    else:
        yield 'text',path.read_text('utf-8-sig')

CAPTION=re.compile(r'^\s*(?:Supplementary\s+)?(?:Fig(?:ure)?\.?|Table|[图表])\s*[A-Z]?\d+\b',re.I)
EXTERNAL=re.compile(r'\bet\s+al\.?(?:\s|\b)|\b(?:earlier|previous|prior|published|historical)\s+(?:work|stud(?:y|ies)|reports?|literature|data|measurements?)\b|\b(?:according to|as reported by|as shown by|in the literature|in a number of studies|several studies|the authors demonstrated|the authors found|the authors reported|they developed|they reported|this earlier|it has been shown|according to\s*\[|compar(?:ed|ison) with (?:published|literature))\b|等(?:人)?(?:报道|发现)|已有研究|据.*报道',re.I)
OWN=re.compile(r'\b(?:our|we|this study|here|in this work)\b|本(?:文|研究|试验|实验)|我们',re.I)
MEASURE=re.compile(r'\d.*(?:%|mg|kPa|MPa|mm|°C|μm)|(?:increased|reduced|improved|rose|fell|decreased|retained|下降|提高|增加|保留)',re.I)
CONDITION=re.compile(r'\b(?:at|under|only|for|among|versus|relative to|compared (?:with|to)|after)\b|在.*条件|仅|相较|相比',re.I)
def locate_kind(q,caption):
    if EXTERNAL.search(q):return 'external_or_mixed'
    if not caption:return 'body'
    return 'attributed_caption' if OWN.search(q) and MEASURE.search(q) and CONDITION.search(q) else 'unverified_caption'
def extract(path):
    records=[]
    role='skip'
    for loc,block in read(path):
        lines=block.splitlines()
        pending=[]
        def flush():
            text=' '.join(v for _,v in pending)
            caption=CAPTION.search(text)
            for sent in re.split(r'(?<=[。！？])\s*|(?<=[.!?])\s+(?=[A-Z])',text):
                if role!='skip' and len(sent.strip())>=8:
                    records.append(dict(role=role,location=f'{loc} L{pending[0][0]}–{pending[-1][0]}',quote=sent.strip(),kind=locate_kind(sent.strip(),bool(caption)),
                                        figure_anchor=caption.group(0).strip() if caption else None))
            pending.clear()
        for i,line in enumerate(lines,1):
            h=re.sub(r'^\s*(?:#+\s*)?(?:\d+[\d.]*[、.)]?\s*)?','',line).strip().rstrip('：:')
            new=next((key for key,pat in HEAD.items() if re.fullmatch(pat,h,re.I)),None)
            if new or not line.strip() or CAPTION.search(line):flush()
            if new:role=new
            elif line.strip():pending.append((i,line.strip()))
        flush()
    return records
def width(s):return sum(2 if unicodedata.east_asian_width(x) in 'WF' else 1 for x in s)
def build(source,template,out,count,seconds):
    if not out.parent.exists() or out.exists():raise ValueError('fresh output inside existing work directory')
    deck=Presentation(template)
    if len(deck.slides):raise ValueError('need approved empty template; preserve original examples')
    options=[]
    for master,m in enumerate(deck.slide_masters):
        for li,layout in enumerate(m.slide_layouts):
            titles=[s for s in layout.placeholders if s.placeholder_format.type in (PH.TITLE,PH.CENTER_TITLE)]
            for b in layout.placeholders:
                if b.placeholder_format.type not in (PH.BODY,PH.OBJECT) or len(titles)!=1:continue
                t=titles[0]
                if b.top<t.top+t.height or min(b.width,t.width)<deck.slide_width*.55:continue
                options.append((b.width*b.height,master,li,t.placeholder_format.idx,b.placeholder_format.idx,b.width,b.height,t.width))
    if not options:raise ValueError('no large title/body pair; map manually')
    _,master,layout,ti,bi,w,h,tw=max(options)
    records=extract(source)
    roles=['question','method']+['result']*(count-4)+['limit','close']
    if count<5:raise ValueError('need >=5 slides; compress by hand for shorter talks')
    cn=any(re.search('[\u4e00-\u9fff]',r['quote']) for r in records)
    cues=(['研究问题','研究设计','主要发现','适用边界','结论'] if cn else ['Research question','Study design','Finding','Scope','Conclusion'])
    keys=['question','method','result','limit','close']
    prompts=(['明确比较对象与研究动机。','区分测量条件与待检验假设。','按原文比较方向解释数值和单位。','区分本研究与未验证的外推。','回到最初的问题，不扩大结论。'] if cn else
             ['Set up the comparison.','Separate design from hypothesis.','Explain the comparison with its original units.','Separate observations from extrapolation.','Return to the question within these limits.'])
    pages=[]
    used=set()
    def rank(r):
        text=r['quote']
        pointer=bool(re.search(r'\b(?:is|are|was|were) (?:shown|compared|presented|summari[sz]ed) in (?:Fig|Table)',text,re.I))
        has_measure=bool(re.search(r'\d(?:[\d.−-]*\d)?\s*(?:%|K\b|[kM]?Pa\b|mm\b|mg\b|μm\b|°C\b|%)',text))
        return (6*(r['role']=='result' and has_measure)-7*pointer +5*(r['kind']=='body')+2*bool(CONDITION.search(text)) +3*bool(re.search(r'\d',text)) + 2*bool(re.search('Fig|Table|图|表|compared|versus|相比',text,re.I))
                +3*bool(r['role']=='limit' and re.search('not|only|limit|未|仅|局限',text,re.I))
                -4*bool(re.search('previous|prior work|已有|他人',text,re.I)))
    def scope(q):
        return bool(re.search(r'\b(?:not (?:assess|test|validat|measur|evaluat|available)|only (?:(?:tested|assessed|evaluated|examined|considered|measured) )?(?:one|on|at|in|when|under|a single)|(?:difficult|impossible|not feasible) to (?:measure|test|assess)|measurement.*(?:difficult|impossible)|measurements? (?:were|was) (?:performed|taken) (?:on|at) (?:the )?selected|were conducted in the range|has not been validated|may not apply|cannot be generalized|uncertainty (?:of|in|was|values)|may (?:cause|contribute|explain)|could (?:cause|explain))\b|仅|尚未|不能外推',q,re.I))
    def measured_claim(q):
        return bool(MEASURE.search(q) and re.search(r'\b(?:increased|decreased|dropped|rose|fell|improved|higher|lower|reduced|deviation|retained|agreed|worse|better|measured value|compared with)\b|提高|下降|减少|实测',q,re.I))
    def eligible(role,r):
        q=r['quote']
        rr=r['role']
        if role=='result':
            if rr=='discussion':return measured_claim(q)
            return rr=='result' and not scope(q) and not re.search(r'\b(?:was|were) compared[.]',q,re.I)
        if role=='limit':
            if rr=='limit':return not re.search(r'^the (?:present )?study has several limitations[.]?$',q,re.I)
            return rr in ('method','result','discussion','close') and (scope(q) or (source.suffix.lower()=='.pdf' and re.search(r'\b(?:tests|experiments|measurements|characteristics)\b.{0,85}\b(?:single.phase|were conducted|were performed|mass flow (?:rate|rates)|operating conditions)\b',q,re.I)))
        if role=='question' and source.suffix.lower()=='.pdf':
            return rr==role and not re.match(r'^(?:In \[|According to|The first example|This is due to|Other works|Several papers)',q,re.I)
        return rr==role
    for i,role in enumerate(roles):
        pool=[r for r in records if eligible(role,r) and r['kind'] in ('body','attributed_caption') and r['quote'] not in used and width(r['quote'])<min(210,(w/12700/15)*(h/12700/40-1))]
        if source.suffix.lower()=='.pdf':
            # Fragments from split formula boxes, pure pointers and publishing backmatter are not findings.
            pool=[r for r in pool if re.match(r'^[A-Z\u4e00-\u9fff]',r['quote']) and
                  not re.search(r'[\U0001D400-\U0001D7FF]|[\u0300-\u036f]',r['quote']) and
                  not re.match(r'^[A-Z]{1,4}/|^(?:The same result|This value|These results)(?:\b|$)',r['quote']) and
                  r['quote'].endswith(('。','.','!','?')) and not re.match(r'^(?:funding|author contributions|data availability)\b',r['quote'],re.I)]
        if not pool:raise ValueError('insufficient concise independent evidence for '+role+'; inspect source, do not invent')
        def pdf_signal(row):
            q=row['quote']
            if source.suffix.lower()!='.pdf':return 0
            focus=bool(re.search(r'average percentage error|as high as|within \d|deviation|uncertainty|same COP|measured.*\d',q,re.I))
            contextual=bool(re.search(r'^(?:For those reasons|The same (?:order|result)|There (?:are|have been) many|It is worth)',q,re.I))
            if role=='result':
                return 22*focus-24*contextual
            if role in ('question','method','close'):
                own=bool(re.search(r'\b(?:this (?:study|work|paper)|we (?:study|test|measure|report)|was (?:experimentally )?tested|was fabricated|the present)\b',q,re.I))
                return 24*own+30*(role=='question' and own and row['location'].startswith('p.1 ')) + 12*focus - 22*contextual - 30*(role=='question' and not own and bool(re.search(r'\d\s*(?:%|–|times|fold)',q)))
            return 16*bool(re.search(r'(?:could explain|not available|could not|uncertainty.{0,55}\d|limitation.{0,40}\d)',q,re.I))
        r=max(pool,key=lambda row:pdf_signal(row)+rank(row)+(8+6*bool(re.search(r'\d\s*(?:%|[kM]?Pa\b)',row['quote'])))*(role=='result' and measured_claim(row['quote']))+10*(role=='limit' and scope(row['quote'])))
        q=r['quote']
        used.add(q)
        label=cues[keys.index(role)]
        if role=='result' and count>5:label+=' '+str(i-1)
        title,body=label,q
        if role in ('result','close') and width(q)<=min(23,tw/12700/26):
            title=q
            body=label
        if title==label and role=='result':
            # Exact source subjects distinguish independent endpoints. No inferred claims.
            m=re.match(r'(.{3,23}?)\s+(?:was|were|rose|fell|dropped|increased|decreased|remained|reached|showed)\b',q,re.I)
            if cn:m=re.match(r'([\u4e00-\u9fff]{2,9}?)(?:由|从|提高|降低|下降|上升|达到|为)',q)
            if m and width(m[1])<=20:title=m[1]
        loc=r['location'] + (' · '+r['figure_anchor'] if r['figure_anchor'] else '')
        cite=label+' · '+loc if title==q else loc
        text=(q+'\n' if title!=q else '')+cite
        if source.suffix.lower()=='.pdf':text=text.replace(cite,'PDF '+cite)
        transition=('下一步：' if cn else 'Next: ')+cues[keys.index(roles[i+1])] if i+1<count else pages[0]['evidence']['quote']
        notes='\n'.join([prompts[keys.index(role)],q,transition,source.name+' · '+loc])
        pages.append(dict(master=master,layout=layout,section=label,claim=title,slots={str(ti):title,str(bi):text},
                          weight=2 if role=='result' else 1,notes=notes,source=source.name+' · '+loc,evidence=r))
    from story import pacing
    pacing(pages,seconds)
    for page in pages:page['notes']=f"{page['seconds']} seconds\n\n"+page['notes']
    plan=dict(mode='create',requires_source_review=True,count=count,seconds=seconds,pages=pages,
              source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),candidates=records)
    planpath=out.with_suffix('.plan.json')
    with planpath.open('x',encoding='utf8') as f:json.dump(plan,f,ensure_ascii=False,indent=2)
    subprocess.run([sys.executable,'-B',str(Path(__file__).with_name('slides.py')),str(template),str(planpath),str(out)],check=True)
if __name__=='__main__':build(*map(Path,sys.argv[1:4]),*map(int,sys.argv[4:]))



