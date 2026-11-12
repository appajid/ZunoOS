#!/usr/bin/env python3
"""Optional python-docx report export; production OS has no Python dependency."""
from docx import Document
from docx.shared import Inches,Pt,RGBColor
from docx.enum.table import WD_TABLE_ALIGNMENT,WD_CELL_VERTICAL_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.opc.constants import RELATIONSHIP_TYPE
from write_m5_report import report,REPO


def make_document():
    document=Document(); section=document.sections[0]
    section.page_width=Inches(8.5); section.page_height=Inches(11)
    section.top_margin=section.bottom_margin=Inches(.7)
    section.left_margin=section.right_margin=Inches(.75)
    for name in ['Normal','Title','Subtitle','Heading 1','Heading 2','Caption']:
        style=document.styles[name]; style.font.name='Calibri'; style.font.color.rgb=RGBColor(0,0,0)
    document.styles['Normal'].font.size=Pt(10.5)
    document.styles['Normal'].paragraph_format.space_after=Pt(7)
    document.styles['Normal'].paragraph_format.line_spacing=1.07
    document.styles['Title'].font.size=Pt(28)
    document.styles['Heading 1'].font.size=Pt(20)
    document.styles['Heading 2'].font.size=Pt(12)
    document.styles['Caption'].font.size=Pt(9)
    footer=section.footer.paragraphs[0]; footer.alignment=2
    footer.add_run('ZunoOS M5 verification  |  ')
    field=OxmlElement('w:fldSimple'); field.set(qn('w:instr'),'PAGE'); footer._p.append(field)

    def table(headers,records,widths):
        t=document.add_table(rows=1,cols=len(headers)); t.alignment=WD_TABLE_ALIGNMENT.CENTER; t.autofit=False
        for col,width in zip(t.columns,widths): col.width=Inches(width)
        for cell,value in zip(t.rows[0].cells,headers): cell.text=str(value)
        repeat=OxmlElement('w:tblHeader'); t.rows[0]._tr.get_or_add_trPr().append(repeat)
        for row in records:
            for cell,value in zip(t.add_row().cells,row): cell.text=str(value)
        for i,row in enumerate(t.rows):
            keep=OxmlElement('w:cantSplit'); row._tr.get_or_add_trPr().append(keep)
            for j,(cell,width) in enumerate(zip(row.cells,widths)):
                cell.width=Inches(width); cell.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
                props=cell._tc.get_or_add_tcPr(); borders=OxmlElement('w:tcBorders')
                for edge in ['top','left','bottom','right']:
                    border=OxmlElement('w:'+edge); border.set(qn('w:val'),'single'); border.set(qn('w:sz'),'4'); border.set(qn('w:color'),'D9D9D9'); borders.append(border)
                props.append(borders)
                shade=OxmlElement('w:shd'); shade.set(qn('w:fill'),'DCE6EF' if i==0 else ('F4F6F8' if i%2==0 else 'FFFFFF')); props.append(shade)
                margins=OxmlElement('w:tcMar')
                for edge in ['top','bottom','left','right']:
                    margin=OxmlElement('w:'+edge); margin.set(qn('w:w'),'85'); margin.set(qn('w:type'),'dxa'); margins.append(margin)
                props.append(margins)
                for paragraph in cell.paragraphs:
                    paragraph.paragraph_format.space_after=Pt(2)
                    paragraph.paragraph_format.line_spacing=1.02
                    if j>0: paragraph.alignment=1
                    for run in paragraph.runs: run.font.size=Pt(9.3); run.bold=i==0
        spacer=document.add_paragraph(); spacer.paragraph_format.space_after=Pt(0)

    for index,(title,blocks) in enumerate(report()):
        if index==0:
            logo=document.add_paragraph().add_run().add_picture(str(REPO/'assets/branding/zunoos-symbol-preview.png'),width=Inches(.55))
            logo._inline.docPr.set('descr','ZunoOS ribbon symbol supplied by the user')
            document.add_paragraph(title,'Title')
        else:
            document.add_page_break(); document.add_heading(title,1)
        for block in blocks:
            kind=block[0]
            if kind=='p': document.add_paragraph(block[1])
            elif kind=='subtitle': document.add_paragraph(block[1],'Subtitle')
            elif kind=='h': document.add_heading(block[1],2)
            elif kind=='table': table(*block[1:])
            elif kind=='image':
                paragraph=document.add_paragraph(); paragraph.paragraph_format.keep_with_next=True; paragraph.alignment=1
                picture=paragraph.add_run().add_picture(str(block[1]),width=Inches(6.0))
                picture._inline.docPr.set('descr',block[2])
                document.add_paragraph(block[2],'Caption')
            elif kind=='code':
                paragraph=document.add_paragraph()
                paragraph.paragraph_format.line_spacing=1.0
                run=paragraph.add_run(block[1]); run.font.name='Courier New'; run.font.size=Pt(8.5)
            elif kind=='reference':
                paragraph=document.add_paragraph(); paragraph.paragraph_format.space_after=Pt(3)
                link=OxmlElement('w:hyperlink')
                link.set(qn('r:id'),paragraph.part.relate_to(block[2],RELATIONSHIP_TYPE.HYPERLINK,is_external=True))
                run=OxmlElement('w:r'); props=OxmlElement('w:rPr')
                color=OxmlElement('w:color'); color.set(qn('w:val'),'000000'); props.append(color)
                underline=OxmlElement('w:u'); underline.set(qn('w:val'),'single'); props.append(underline)
                run.append(props); text=OxmlElement('w:t'); text.text=block[1]; run.append(text); link.append(run); paragraph._p.append(link)
    for style in document.styles:
        for border in list(style.element.iter(qn('w:pBdr'))): border.getparent().remove(border)
    document.core_properties.title='ZunoOS M5 Application Contract Verification'
    document.core_properties.author=''
    path=REPO.parent/'ZunoOS_M5_Verified_Results.docx'
    document.save(path); print(path)


if __name__=='__main__': make_document()
