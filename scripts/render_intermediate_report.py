"""Create a two-column IEEE-style review PDF from the authoritative report Markdown.

Optional document tooling: reportlab and Pillow. Does not load recommendation data.
"""
import argparse
import html
import json
import re
from pathlib import Path

from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import BaseDocTemplate, Frame, FrameBreak, Image, PageTemplate, Paragraph, Spacer, Table, TableStyle


def inline(value):
    math_fragments=[]
    def math_text(match):
        expr=match.group(1)
        for a,b in [('\\alpha','α'),('\\lambda','λ'),('\\widetilde R','R~'),('\\circ','∘'),('\\le','≤'),('\\ge','≥'),('\\lceil','⌈'),('\\rceil','⌉'),('\\log','log'),('\\min','min'),('\\max','max'),('\\_','_')]:expr=expr.replace(a,b)
        expr=re.sub(r'\\mathrm\{([^{}]*)\}',r'\1',expr).replace('{','').replace('}','')
        rendered=html.escape(expr)
        rendered=re.sub(r'(?<=[A-Za-z0-9])_([A-Za-z0-9]+)',r'<sub>\1</sub>',rendered)
        # STIX's italic face lacks several relation glyphs; keep variables italic
        # but draw these symbols in the embedded regular math-capable face.
        for symbol in '≤≥∘⌈⌉':
            rendered=rendered.replace(symbol,'</i><font name="Paper">'+symbol+'</font><i>')
        math_fragments.append('<i>'+rendered+'</i>')
        return f'MATHFRAGMENT{len(math_fragments)-1}END'
    value=re.sub(r'\\\((.*?)\\\)',math_text,value)
    value=value.replace('−','-').replace('–','-').replace('—','-').replace('’',"'").replace('“','"').replace('”','"')
    links=[]
    def link(match):
        links.append((match.group(1),match.group(2)));return f'LINKTOKEN{len(links)-1}END'
    value=re.sub(r'\[([^]]+)\]\(([^)]+)\)',link,value)
    value=html.escape(value)
    value=re.sub(r'\*\*([^*]+)\*\*',r'<b>\1</b>',value)
    value=re.sub(r'\*([^*]+)\*',r'<i>\1</i>',value)
    value=value.replace('`','')
    for index,(label,target) in enumerate(links):
        value=value.replace(f'LINKTOKEN{index}END',f'<link href="{html.escape(target,quote=True)}">{html.escape(label)}</link>')
    for index,fragment in enumerate(math_fragments):value=value.replace(f'MATHFRAGMENT{index}END',fragment)
    return value


def render(source,output,math_dir,font_dir,asset_root=None):
    for name,file in [('Paper','STIXGeneral.ttf'),('PaperBold','STIXGeneralBol.ttf'),('PaperItalic','STIXGeneralItalic.ttf')]:
        pdfmetrics.registerFont(TTFont(name,str(font_dir/file)))
    pdfmetrics.registerFontFamily('Paper',normal='Paper',bold='PaperBold',italic='PaperItalic',boldItalic='PaperBold')
    # Provisional standard conference geometry: Letter, 0.625-in sides,
    # 0.75-in top, 1-in bottom, two 3.5-in columns with a 0.25-in gutter.
    # This is a review layout, not a certification against a course template.
    width,height=letter;margin=45;bottom=72;top=height-54;gap=18;column=(width-2*margin-gap)/2
    body=ParagraphStyle('body',fontName='Paper',fontSize=10,leading=11.5,spaceAfter=4,alignment=TA_JUSTIFY)
    heading=ParagraphStyle('heading',parent=body,fontName='PaperBold',fontSize=10,leading=12,spaceBefore=10,spaceAfter=6,alignment=TA_CENTER,keepWithNext=True)
    title=ParagraphStyle('title',parent=body,fontName='Paper',fontSize=22,leading=24,alignment=TA_CENTER,spaceAfter=8)
    subtitle=ParagraphStyle('subtitle',parent=body,fontSize=9,leading=10,alignment=TA_CENTER)
    caption=ParagraphStyle('caption',parent=body,fontSize=8.5,leading=9.7,alignment=TA_CENTER,spaceAfter=5)
    table_caption=ParagraphStyle('table-caption',parent=caption,keepWithNext=True)
    cells=ParagraphStyle('cells',parent=body,fontSize=8.2,leading=9.5,spaceAfter=0,alignment=TA_CENTER)
    references=ParagraphStyle('references',parent=body,fontSize=8.6,leading=10,spaceAfter=4)
    doc=BaseDocTemplate(str(output),pagesize=letter,title='Game-Relative Playtime Weighting - Intermediate Report Draft',author='Project draft for student review')
    text=source.read_text(encoding='utf-8');lines=text.splitlines();story=[]
    if '{{' in text:raise ValueError('Resolve evidence tokens with prepare_intermediate_report.py before rendering')
    asset_root=asset_root or source.parent
    figures=[]
    for label,relative in re.findall(r'^!\[([^]]+)\]\(([^)]+)\)$',text,flags=re.M):
        path=asset_root/relative;w,h=PILImage.open(path).size
        draw_w=width-2*margin;draw_h=h/w*draw_w
        para=Paragraph(inline(label),caption);_,caption_h=para.wrap(draw_w,1000)
        figures.append((path,draw_w,draw_h,para,caption_h))
    if len(figures)!=3:raise ValueError('The integrated preview requires exactly three verified figures')
    # Full-width top floats on pages 4-6; prose continues in two columns below.
    # No separate figure appendix or blank forced page is introduced.
    def footer(canvas,document):
        canvas.setFont('Paper',8);canvas.setFillColor(colors.HexColor('#555555'))
        canvas.drawCentredString(width/2,22,str(document.page))
    def frame(x,y,w,h,name):return Frame(x,y,w,h,id=name,leftPadding=0,rightPadding=0,topPadding=0,bottomPadding=0)
    def columns(ceiling,name):
        return [frame(margin,bottom,column,ceiling-bottom,'left-'+name),
                frame(margin+column+gap,bottom,column,ceiling-bottom,'right-'+name)]
    def schedule(canvas,document):
        # Set the next template explicitly at page end. ReportLab's automatic
        # transition otherwise repeats a template in this installed version.
        following={'First':'Second','Second':'Third','Third':'Figure1','Figure1':'Figure2',
                   'Figure2':'Figure3','Figure3':'Body','Body':'Body'}
        document.handle_nextPageTemplate(following[document.pageTemplate.id])
    templates=[PageTemplate(id='First',frames=[frame(margin,top-110,width-2*margin,110,'title')]
                           +columns(top-123,'first'),onPage=footer,onPageEnd=schedule),
               PageTemplate(id='Second',frames=columns(top,'second'),onPage=footer,onPageEnd=schedule),
               PageTemplate(id='Third',frames=columns(top,'third'),onPage=footer,onPageEnd=schedule)]
    for number,(path,draw_w,draw_h,para,caption_h) in enumerate(figures,1):
        reserved=draw_h+caption_h+17
        def paint(canvas,document,figure=(path,draw_w,draw_h,para,caption_h)):
            footer(canvas,document)
            p,w,h,label,ch=figure
            canvas.drawImage(str(p),margin,top-h,width=w,height=h,mask='auto')
            label.drawOn(canvas,margin,top-h-5-ch)
        templates.append(PageTemplate(id='Figure'+str(number),frames=columns(top-reserved,'figure'+str(number)),
                         onPage=paint,onPageEnd=schedule))
    templates.append(PageTemplate(id='Body',frames=columns(top,'body'),onPage=footer,onPageEnd=schedule))
    doc.addPageTemplates(templates)
    story.append(Paragraph(inline(lines[0][2:]),title))
    story.append(Paragraph('Author and affiliation pending student confirmation',subtitle))
    story.append(Paragraph('Student-review draft | Provisional IEEE conference layout',subtitle));story.append(FrameBreak())
    math_manifest=json.loads((math_dir/'math_manifest.json').read_text());math_index=0;section=0;in_references=False;i=1
    while i<len(lines):
        line=lines[i].strip()
        if not line or line.startswith('Intermediate report draft -'):i+=1;continue
        if line.startswith('## '):
            name=line[3:];in_references=name=='References'
            if name not in ('Abstract','References'):
                section+=1;name=['I','II','III','IV','V'][section-1]+'. '+name.upper()
            story.append(Paragraph(name,heading));i+=1;continue
        if line=='\\[':
            equation=[]
            for name in math_manifest[math_index]:
                path=math_dir/name;w,h=PILImage.open(path).size;draw_w=min(w*72/240,column*.98)
                draw_w=min(draw_w,column*.91)
                equation.append(Image(str(path),width=draw_w,height=h/w*draw_w,hAlign='CENTER'))
                equation.append(Spacer(1,3))
            numbered=Table([[equation,Paragraph('('+str(math_index+1)+')',cells)]],
                           colWidths=[column*.94,column*.06])
            numbered.setStyle(TableStyle([('VALIGN',(0,0),(-1,-1),'MIDDLE'),('LEFTPADDING',(0,0),(-1,-1),0),('RIGHTPADDING',(0,0),(-1,-1),0)]))
            story.append(numbered);story.append(Spacer(1,4))
            math_index+=1;i+=1
            while i<len(lines) and lines[i].strip()!='\\]':i+=1
            i+=1;continue
        if line.startswith('!['):
            i+=1;continue
        if line.startswith('|'):
            rows=[]
            while i<len(lines) and lines[i].strip().startswith('|'):
                row=[c.strip() for c in lines[i].strip().strip('|').split('|')]
                if not all(re.fullmatch('[-:]+',c) for c in row):
                    rendered=[inline(c) for c in row]
                    if not rows:rendered=[c.replace('@','<br/>@') for c in rendered]
                    rows.append([Paragraph(c,cells) for c in rendered])
                i+=1
            table=Table(rows,colWidths=[column/len(rows[0])]*len(rows[0]),repeatRows=1,hAlign='CENTER')
            table.setStyle(TableStyle([('LINEABOVE',(0,0),(-1,0),.6,colors.black),('LINEBELOW',(0,0),(-1,0),.35,colors.black),
                                       ('LINEBELOW',(0,-1),(-1,-1),.6,colors.black),('TOPPADDING',(0,0),(-1,-1),3),('BOTTOMPADDING',(0,0),(-1,-1),3),('VALIGN',(0,0),(-1,-1),'MIDDLE')]))
            story+=[table,Spacer(1,7)];continue
        paragraph=[line];i+=1
        while i<len(lines) and lines[i].strip() and not lines[i].strip().startswith(('## ','|','![','\\[')):
            if in_references and re.match(r'\d+\. ',lines[i].strip()):break
            paragraph.append(lines[i].strip());i+=1
        value=' '.join(paragraph)
        if in_references:value=re.sub(r'^(\d+)\. ',r'[\1] ',value)
        style=references if in_references else (table_caption if value.startswith('Table ') else body)
        story.append(Paragraph(inline(value),style))
    doc.build(story)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--math-dir',type=Path,required=True);parser.add_argument('--font-dir',type=Path,required=True)
    parser.add_argument('--asset-root',type=Path,help='Original Markdown directory when --source is an ignored resolved copy')
    args=parser.parse_args();render(args.source,args.output,args.math_dir,args.font_dir,args.asset_root)
    print(f'Saved IEEE-style review PDF: {args.output.name}')
