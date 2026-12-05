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
from reportlab.platypus import BaseDocTemplate, Frame, FrameBreak, Image, NextPageTemplate, PageBreak, PageTemplate, Paragraph, Spacer, Table, TableStyle


def inline(value):
    math_fragments=[]
    def math_text(match):
        expr=match.group(1)
        for a,b in [('\\alpha','α'),('\\lambda','λ'),('\\widetilde R','R~'),('\\circ','elementwise'),('\\le','≤'),('\\ge','≥'),('\\lceil','ceil('),('\\rceil',')'),('\\log','log'),('\\min','min'),('\\_','_')]:expr=expr.replace(a,b)
        expr=re.sub(r'\\mathrm\{([^{}]*)\}',r'\1',expr).replace('{','').replace('}','')
        rendered=html.escape(expr)
        rendered=re.sub(r'(?<=[A-Za-z])_([A-Za-z]+)',r'<sub>\1</sub>',rendered)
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


def render(source,output,math_dir,font_dir):
    for name,file in [('Paper','STIXGeneral.ttf'),('PaperBold','STIXGeneralBol.ttf'),('PaperItalic','STIXGeneralItalic.ttf')]:
        pdfmetrics.registerFont(TTFont(name,str(font_dir/file)))
    pdfmetrics.registerFontFamily('Paper',normal='Paper',bold='PaperBold',italic='PaperItalic',boldItalic='PaperBold')
    width,height=letter;margin=43;gap=18;column=(width-2*margin-gap)/2
    body=ParagraphStyle('body',fontName='Paper',fontSize=10,leading=11.5,spaceAfter=5,alignment=TA_JUSTIFY)
    heading=ParagraphStyle('heading',parent=body,fontName='PaperBold',fontSize=10,leading=12,spaceBefore=10,spaceAfter=6,alignment=TA_CENTER,keepWithNext=True)
    title=ParagraphStyle('title',parent=body,fontName='PaperBold',fontSize=17,leading=19,alignment=TA_CENTER,spaceAfter=6)
    subtitle=ParagraphStyle('subtitle',parent=body,fontSize=9,leading=10,alignment=TA_CENTER)
    caption=ParagraphStyle('caption',parent=body,fontSize=8.5,leading=10,alignment=TA_CENTER,spaceAfter=5,keepWithNext=True)
    cells=ParagraphStyle('cells',parent=body,fontSize=7.6,leading=8.8,spaceAfter=0,alignment=TA_CENTER)
    references=ParagraphStyle('references',parent=body,fontSize=8.6,leading=10,spaceAfter=5)
    doc=BaseDocTemplate(str(output),pagesize=letter,title='Game-Relative Playtime Weighting - Intermediate Report Draft',author='Project draft for student review')
    def footer(canvas,document):
        canvas.setFont('Paper',8);canvas.setFillColor(colors.HexColor('#555555'))
        canvas.drawCentredString(width/2,22,str(document.page))
        canvas.drawString(margin,height-23,'Intermediate report draft | Preliminary validation evidence')
    def frame(x,y,w,h,name):return Frame(x,y,w,h,id=name,leftPadding=0,rightPadding=0,topPadding=0,bottomPadding=0)
    doc.addPageTemplates([
        PageTemplate(id='First',frames=[frame(margin,height-112,width-2*margin,74,'title'),
            frame(margin,40,column,height-165,'left-first'),frame(margin+column+gap,40,column,height-165,'right-first')],onPage=footer,autoNextPageTemplate='Body'),
        PageTemplate(id='Body',frames=[frame(margin,40,column,height-80,'left'),frame(margin+column+gap,40,column,height-80,'right')],onPage=footer),
        PageTemplate(id='Figures',frames=[frame(margin,40,width-2*margin,height-80,'figures')],onPage=footer)])
    text=source.read_text(encoding='utf-8');lines=text.splitlines();story=[];figures=[]
    story.append(Paragraph(inline(lines[0][2:]),title))
    story.append(Paragraph('Intermediate report - December 4, 2026',subtitle));story.append(FrameBreak())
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
            for name in math_manifest[math_index]:
                path=math_dir/name;w,h=PILImage.open(path).size;draw_w=min(w*72/240,column*.98)
                story.append(Image(str(path),width=draw_w,height=h/w*draw_w,hAlign='CENTER'));story.append(Spacer(1,4))
            math_index+=1;i+=1
            while i<len(lines) and lines[i].strip()!='\\]':i+=1
            i+=1;continue
        if line.startswith('!['):
            match=re.match(r'!\[([^]]+)\]\(([^)]+)\)',line);figures.append((match.group(1),source.parent/match.group(2)));i+=1;continue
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
        style=references if in_references else (caption if value.startswith('Table ') else body)
        story.append(Paragraph(inline(value),style))
    if figures:
        story+=[NextPageTemplate('Figures'),PageBreak()]
        for label,path in figures:
            w,h=PILImage.open(path).size;draw_w=width-2*margin
            story.append(Image(str(path),width=draw_w,height=h/w*draw_w))
            story.append(Paragraph(inline(label),caption));story.append(Spacer(1,16))
    doc.build(story)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--math-dir',type=Path,required=True);parser.add_argument('--font-dir',type=Path,required=True)
    args=parser.parse_args();render(args.source,args.output,args.math_dir,args.font_dir)
    print(f'Saved IEEE-style review PDF: {args.output.name}')
