from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_ALIGN_PARAGRAPH as AL
from docx.enum.table import WD_TABLE_ALIGNMENT as TA, WD_CELL_VERTICAL_ALIGNMENT as VA
from docx.shared import Inches, Pt, RGBColor
from docx.oxml import OxmlElement as E
from docx.oxml.ns import qn
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from lxml import etree as L
import csv, re, statistics

wd=Path(__file__).resolve().parent
name='沙雅县棉田蓝水节省潜力与灌溉策略'
outputs=wd/'results'
rep=wd/'reports';rep.mkdir(exist_ok=True)
cache=wd/'cache';cache.mkdir(exist_ok=True)
gh='https://github.com/jiaju1115-code/shaya-cotton-water'
def read(file):
    with (outputs/file).open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def select(file,**kw):
    return [r for r in read(file+'.csv') if all(str(v)==str(r[k]) for k,v in kw.items())]
sm={row['plan']:row for row in read('comparison_summary.csv')}
pot=read('potential.csv')
assert round(float(sm['season0']['saveB']),2)==12.85 and round(float(sm['protected0']['saveB']),2)==.05
md=[]
doc=Document()
sec=doc.sections[0]
sec.page_width=Inches(8.5); sec.page_height=Inches(11)
sec.left_margin=sec.right_margin=sec.top_margin=sec.bottom_margin=Inches(1)
sec.footer_distance=Inches(.46)
prop=doc.core_properties
prop.title=name
prop.author='沙雅县棉花水足迹研究小组'
prop.last_modified_by=prop.author
prop.subject='2000—2024 年典型棉田逐日模拟与灌溉日程比较'
prop.keywords='沙雅县, 籽棉, 蓝绿水足迹, 分期灌溉'
prop.comments=''
def el(tag,**kv):
    x=E('w:'+tag)
    for key,v in kv.items(): x.set(qn('w:'+key),str(v))
    return x
for e in sec._sectPr.xpath('./w:docGrid'):e.getparent().remove(e)
def font(obj,size=12,bold=False,cjk='宋体',color='000000'):
    ft=obj.font
    ft.name='Times New Roman'; ft.size=Pt(size)
    ft.bold=bold; ft.italic=False; ft.color.rgb=RGBColor.from_string(color)
    rpr=obj._element.get_or_add_rPr()
    fam=rpr.rFonts
    for attr in list(fam.attrib):
        if 'theme' in attr.lower(): del fam.attrib[attr]
    for a in ('ascii','hAnsi','cs'):fam.set(qn('w:'+a),'Times New Roman')
    fam.set(qn('w:eastAsia'),cjk)
    for sp in rpr.xpath('./w:spacing'):rpr.remove(sp)
    return obj
def style(st,size,bold,before,after,leading=1.1,cjk='宋体',color='000000'):
    if st not in doc.styles:doc.styles.add_style(st,WD_STYLE_TYPE.PARAGRAPH)
    x=doc.styles[st]
    font(x,size,bold,cjk,color)
    pf=x.paragraph_format
    pf.space_before=Pt(before);pf.space_after=Pt(after);pf.line_spacing=leading
    pf.widow_control=True
    for z in x.element.xpath('./w:pPr/w:pBdr/w:bottom'):z.set(qn('w:val'),'nil')
    return x
style('Normal',12,False,0,6)
style('Title',19,True,0,10,1.1,'黑体')
style('Heading 1',15,True,10,6,1.1,'黑体')
style('Caption',11,True,4,4,1.05,'黑体')
style('表内数据',11,False,0,0,1.04)
style('表注',10.5,False,5,5,1.05)
style('Footnote Text',9.5,False,0,1,1.0)
style('Footer',10.5,False,0,0)
for nm in ('Footnote Reference','Hyperlink'):
    if nm not in doc.styles:doc.styles.add_style(nm,WD_STYLE_TYPE.CHARACTER)
doc.styles['Footnote Reference'].font.superscript=True
doc.styles['Hyperlink'].font.color.rgb=RGBColor.from_string('084F89')
doc.styles['Hyperlink'].font.underline=True
def para(txt,sty='Normal',align=AL.JUSTIFY,keep=False,new=False):
    md.append(({'Title':'# ','Heading 1':'## ','Caption':'### '}.get(sty,''))+re.sub(r'\[(\d+)\]',r'[^\1]',txt))
    p=doc.add_paragraph(style=sty)
    p.alignment=align
    pf=p.paragraph_format
    pf.keep_with_next=keep; pf.keep_together=True
    if new:pf.page_break_before=True; pf.space_before=Pt(0)
    for seg in re.split(r'(\*\*.*?\*\*|\[\d+\])',txt):
        if not seg:continue
        if re.fullmatch(r'\[\d+\]',seg):
            rr=p.add_run(style='Footnote Reference')
            rr._r.append(el('footnoteReference',id=seg[1:-1]))
        elif seg.startswith('**'):
            r=p.add_run(seg[2:-2]);r.bold=True
        else:p.add_run(seg)
    return p
def head(t,new=False):return para(t,'Heading 1',AL.LEFT,True,new)
def cap(t):return para(t,'Caption',AL.LEFT,True)
def table(headers,data,widths,textcols):
    assert sum(widths)==468
    md.append('| '+' | '.join(s.replace('\n',' ') for s in headers)+' |\n|'+'|'.join(['---']*len(headers))+'|\n'+'\n'.join('| '+' | '.join(row)+' |' for row in data))
    tb=doc.add_table(rows=0,cols=len(headers))
    tb.autofit=False;tb.alignment=TA.CENTER
    for j,w in enumerate(widths):tb.columns[j].width=Pt(w)
    pr=tb._tbl.tblPr
    bd=el('tblBorders')
    for side in ['top','left','bottom','right','insideH','insideV']:
        bd.append(el(side,val='single',sz=5,color='D9D9D9'))
    pr.append(bd)
    margin=el('tblCellMar')
    for side,v in [('top',58),('left',85),('bottom',58),('right',85)]:
        margin.append(el(side,w=v,type='dxa'))
    pr.append(margin)
    for i,row in enumerate([headers]+data):
        rr=tb.add_row()
        props=rr._tr.get_or_add_trPr()
        props.append(el('cantSplit'))
        if not i:props.append(el('tblHeader'))
        for j,val in enumerate(row):
            c=rr.cells[j];c.width=Pt(widths[j])
            c.vertical_alignment=VA.CENTER
            bg='E0EDF7' if i==0 else ('F4F8FB' if i%2==0 else 'FFFFFF')
            c._tc.get_or_add_tcPr().append(el('shd',val='clear',fill=bg))
            p=c.paragraphs[0];p.style='表内数据'
            p.alignment=AL.LEFT if j in textcols else AL.RIGHT
            p.paragraph_format.keep_with_next=not i
            font(p.add_run(str(val)),10.5 if not i else 11,not i,'黑体' if i==0 else '宋体')
    return tb
footer=sec.footer.paragraphs[0];footer.style='Footer';footer.alignment=AL.CENTER
rd=footer.add_run();rd._r.append(el('fldChar',fldCharType='begin'))
code=el('instrText');code.set(qn('xml:space'),'preserve');code.text=' PAGE '
rd._r.append(code);rd._r.append(el('fldChar',fldCharType='separate'))
footer.add_run('1');footer.add_run()._r.append(el('fldChar',fldCharType='end'))

def pic(stem,w=6.35):
    path=next((wd/'figures').glob(stem+'_*.png'))
    md.append(f'![图 {stem}](../figures/{path.name})')
    p=doc.add_paragraph();p.alignment=AL.CENTER;p.paragraph_format.keep_with_next=True
    p.paragraph_format.space_after=Pt(0);p.paragraph_format.line_spacing=1.
    p.add_run().add_picture(str(path),width=Inches(w))
def tip(t):para(t,'表注')
def num(v,dec=2):
    a=float(v)
    if abs(a)<0.5*10**(-dec):a=0.
    return f'{a:,.{dec}f}'.replace('-','−')
def rate(v):return num(v)+'%'
para(name,'Title',AL.CENTER,True)
para('**如果能提前知道整季天气，在逐年保产、季末土壤储水不减少的条件下，模型找到的日程平均少耗蓝水 12.85%。**但在 2001 年，入选日程从播种起连续 95 天不灌水。若再要求全季灌水不超过 400 mm，苗期、蕾期、花铃期的平均缺水程度均不加重，目前找到的逐年方案平均少耗 0.84%，25 年沿用同一日程少耗 0.05%。[1]')
para('因此，沙雅县棉田能安全实现的最大节水率仍未确定。**更值得做田间试验的是先减少土壤蒸发，再调整灌水。**若在现有覆膜基础上把潜在土壤蒸发再降低 15%，并保护前三期，固定日程可少耗蓝水 3.50%。这个结果取决于假设，尚缺田间验证。')
head('灌进田里的水与棉田消耗的水有何不同')
para('灌水量是送入田块的水。蓝水消耗是灌溉等来源的水经土壤蒸发和作物蒸腾离开田块的部分。绿水消耗来自降雨。留在土里的水尚未消耗。少耗蓝水与少灌水可以相差很大。')
cap('表 1　与同年 400 mm 基准相比的 25 年平均结果')
rows=[]
for k,n in [('base','基准'),('B193','原 B193'),('four0','四期配水，逐年选'),('season0','逐日调水，逐年选'),('budget0','限量，同一日程'),('protected0','保护前三期，同一日程'),('protected_evap0','保护前三期并抑蒸，同一日程')]:
    a=sm[k]
    rows.append([n,num(a['I']),num(a['B_m3ha'],1),rate(a['saveB']),num(a['Y'],3)])
table(['方案','灌水量\nmm','蓝水消耗\nm³/ha','蓝水降幅','籽棉产量\nt/ha'],rows,[174,68,83,70,73],{0})
tip('除原 B193 外，表中候选都逐年满足产量和季末储水下限。B193 年均减产 1.60%，最差年减产 2.87%。蓝水降幅先逐年计算再取算术平均。1 mm 水深相当于每公顷 10 m³。')
para('模拟对象是 1 公顷典型棉田。研究采用 2000—2024 年沙雅代表点的逐日气象，每年从相同的 300 mm 储水独立起算，暂按蓝绿水各半记账。结果不按全县面积外推。[2]')
para('**固定日程也可能高估节水。**表中降幅为 6.93% 的方案在 25 年回放中都能保产，但直到年内第 154 天才首次灌水。它依赖播前土壤储水充足和早期受旱可恢复两项假设，不能直接作为生产定额。')
head('产量要求决定了可选的节水空间',True)
para('把每年籽棉产量下限设为同年基准产量的 100% 至 90%，分别寻找蓝水消耗最少的日程。原模型 12 个日程中的最大日灌水深约 6.95 mm。若把这一上限改为试验性的 30 mm/日，不减产的蓝水降幅为 13.41%。两种上限均未经过当地设备实测。')
pic('01',6.29)
tip('图 1　所有曲线均要求季末储水不低于同年基准。虚线是放宽部分约束后推算的节水上限。各点取自实际模拟的候选，连线只展示趋势。')
cap('表 2　不同减产上限下，已找到的年均蓝水降幅')
fx=select('common_summary',guard='protected',objective='meanB',factor='1')
if not fx:fx=select('common_summary',guard='protected',objective='meanB',factor='1.0')
rows=[]
for a,c in zip(pot,fx):
    rows.append([str(a['limit'])+'%',rate(a['four']),rate(a['season']),rate(a['season_noextra']),rate(a['season_protected']),rate(c['saveB'])])
assert len(rows)==7
table(['减产上限','四期配水','逐日调水','逐日且限量','逐日保护前三期','固定保护前三期'],rows,[64,65,69,80,94,96],set())
tip('前四个结果列按当年完整天气挑选，最后一列全年份使用同一日程。限量指最多灌 400 mm。保护前三期同时包含该限量，并要求前三期各自的平均水分胁迫系数不低于基准。')
para('严格保产时，每公顷年均蓝水消耗从 4,017.62 m³ 降至 3,501.51 m³。用产量、蒸腾和土壤水量平衡推得的下界为 2,953.86 m³，仍相差 547.65 m³。对应的最大节水率在已实现的 12.85% 与理论上限 26.48% 之间。**没有证明全局最优。**')
head('为什么大幅节水的日程可能不适合棉田',True)
para('成员 A 的模型根据天气、冠层和根区缺水程度估算每日蒸腾，用蒸腾量与参考蒸散量的比值累积生物量，再按固定比例折算籽棉产量。成员 B 按土壤水源占比分摊蒸发、蒸腾和渗漏。消耗性水足迹等于蓝绿水蒸散总量除以籽棉产量。[3]')
pic('06',6.14)
tip('图 2　25 年平均累计灌水与作物水分状况。下图的系数越接近 1，缺水越轻。逐年选出的方案平均在年内第 168 天才开始灌水，基准从第 112 天开始。')
para('**高节水结果依赖模型允许的后期补偿。**逐年方案把前两期平均灌水量从 105.71 mm 降至 11.08 mm。吐絮期天气转凉，每毫米蒸腾对模型产量的贡献更大。模型未充分描述早期受旱造成的冠层缩小、落花和落铃。南疆试验发现开花期亏水后的恢复有限。[4]')
para('逐年调水使土壤蒸发减少 26.40 mm，作物蒸腾减少 27.79 mm，绿水消耗也少了 2.58 mm。三项合计少耗蓝水 51.61 mm，但实际只少灌 1.11 mm，季末多存水 52.77 mm。主要贡献来自蒸散减少，降雨替代作用有限。')
para('若单独追求少灌水，允许动用季末储水时平均只灌 328.54 mm，季末却比基准少存 38.04 mm。恢复储水约束后需要 356.38 mm。若追求每吨籽棉耗水最低，水足迹可降至 880.70 m³/t，灌水量反而升至 631.10 mm。')
para('把花铃期缺水对收获指数的影响加入敏感性试验后，原先达到 12.85% 降幅的日程只有 5 年仍能保产。这项假设用于检查模型风险，惩罚幅度尚无本地标定。')
head('只用决策时已知的信息，能否稳定节水',True)
para('原模型按完整十日雨量分配各日有效降雨。为避免提前知道未来降雨，动态策略改为按已发生的累计雨量计算当天新增有效雨量，并用相同算法重算基准。每天灌水前只能读取昨日结束时的土壤状态和过去的天气。')
para('2000—2014 年用于调参，2015—2019 年用于验证。锁定规则后才评估最后五年。历史资料已参与原课题设计，这属于内部时间留出检验，仍需用新的年份和田间观测独立验证。')
cap('表 3　2020—2024 年留出期，严格保产且季末储水不减少')
rows=[]
for k,n in [('uniform','统一缺水阈值'),('stage','四期分别设阈值'),('recent','结合近三日降雨'),('mpc','向前推算五天')]:
    a=next(a for a in read('dynamic_summary.csv') if a['family']==k and a['split']=='test' and a['objective']=='meanB' and float(a['limit'])==0 and float(a['stock'])==1)
    import gzip
    with gzip.open(outputs/'dynamic_year.csv.gz','rt',encoding='utf-8-sig') as fp:
        count=sum(r['valid']=='True' and float(r['saveB'])>1e-8 for r in csv.DictReader(fp) if r['family']==k and r['objective']=='meanB' and r['split']=='test' and float(r['limit'])==0 and float(r['stock'])==1)
    rows.append([n,num(a['I']),rate(a['saveB']),a['passed']+'/5',str(count)+'/5'])
table(['控制方法','灌水量\nmm','蓝水降幅','产量与储水\n达标年数','同时少耗蓝水\n的年数'],rows,[124,75,75,93,101],{0})
tip('负降幅表示多耗蓝水。滚动控制用过去三日参考蒸散均值预估未来五天，假设无雨，每天只执行第一天的决定。留出期第一天及第五天预测的平均绝对误差分别为 0.98 和 1.30 mm/日。')
pic('05',6.22)
tip('图 3　各年均与当年基准比较。浅色区域只对动态控制代表留出期。固定日程用全部年份筛选，属于历史回放。')
para('滚动控制在偏干的 2023 年灌水 528.00 mm，蓝水消耗增加 5.78%。在较湿的 2024 年，蓝水消耗下降 4.67%。允许减产 3% 后，另一套滚动规则在留出期平均少耗蓝水 4.12%，但平均灌水 475.89 mm，仍高于基准。')
head('建议先验证抑制蒸发和分期调水的组合',True)
para('南疆试验显示，深松可改变土壤蒸发和作物蒸腾的比例。沙雅县的覆膜试验还观察到土壤温度、水盐分布和出苗情况随处理变化。现有数据无法把这些措施换算为本模型的固定抑蒸系数。本研究仅检验潜在土壤蒸发额外下降 15% 的假设。[5]')
pic('04',6.28)
tip('图 4　蓝水消耗降幅等于土壤蒸发减少量加作物蒸腾减少量，再加绿水蒸散增加量。图中所有水量均折算到 1 公顷。')
para('单独抑蒸时，作物蒸腾多了 10.97 mm，抵消部分节水效果，蓝水仅下降 0.72%。若保护前三期并重新优化固定日程，蓝水降幅为 3.50%，少耗 140.74 m³/ha，少灌 3.44 mm，产量平均提高 0.31%，季末多留水 11.65 mm。若放弃分期保护并提前知道天气，组合可达 15.20%，仍有早期受旱风险。')
head('如何开展田间试验与补偿评估')
para('建议保留原 400 mm 对照，设置单独调水、单独抑蒸和联合处理。联合情景下，四期分别灌 35.97、62.41、238.77 和 59.40 mm。先实测滴头流量、土壤含水率和盐分，再核对出苗、花铃损失、产量和季末储水。模型没有盐分运移过程，不能据此取消冬春淋洗。[6]')
para('若仅为演算，假定籽棉 7 元/kg、田间水费 0.20 元/m³、额外成本 300 元/ha，联合情景的年均盈亏平衡成本约为 131 元/ha。逐年补足亏损平均需 170 元/ha，约合每少耗 1 m³ 蓝水补偿 1.21 元。这些价格是假设，田块少耗的水也不能直接折算为流域新增供水。')

doc.save(cache/'body.docx')
W='http://schemas.openxmlformats.org/wordprocessingml/2006/main'
R='http://schemas.openxmlformats.org/officeDocument/2006/relationships'
PR='http://schemas.openxmlformats.org/package/2006/relationships'
CT='http://schemas.openxmlformats.org/package/2006/content-types'
def xml(z):return L.tostring(z,encoding='UTF-8',xml_declaration=True,standalone=True)
notes=L.Element('{'+W+'}footnotes',nsmap={'w':W,'r':R})
links=L.Element('{'+PR+'}Relationships',nsmap={None:PR})
for num,kind in [(-1,'separator'),(0,'continuationSeparator')]:
    n=el('footnote',id=num,type=kind);notes.append(n)
    p=el('p');n.append(p);ppr=el('pPr');p.append(ppr)
    ppr.append(el('spacing',before=0,after=0,line=240,lineRule='auto'))
    r=el('r');p.append(r);r.append(el(kind))
def note(num,parts):
    n=el('footnote',id=num);notes.append(n)
    p=el('p');n.append(p)
    pp=el('pPr');p.append(pp);pp.append(el('pStyle',val=doc.styles['Footnote Text'].style_id))
    rr=el('r');p.append(rr)
    rp=el('rPr');rr.append(rp);rp.append(el('rStyle',val=doc.styles['Footnote Reference'].style_id))
    rr.append(el('footnoteRef'))
    for part in parts:
        if isinstance(part,tuple):
            s,href=part
            id='rId'+str(len(links)+1)
            L.SubElement(links,'{'+PR+'}Relationship',Id=id,Type=RT.HYPERLINK,Target=href,TargetMode='External')
            par=el('hyperlink');par.set(qn('r:id'),id);p.append(par)
        else:s=part;par=p
        r=el('r');par.append(r);pr=el('rPr');r.append(pr)
        if isinstance(part,tuple):pr.append(el('rStyle',val='Hyperlink'))
        pr.append(el('rFonts',ascii='Times New Roman',hAnsi='Times New Roman',eastAsia='宋体'))
        pr.append(el('sz',val=19))
        t=el('t');t.set(qn('xml:space'),'preserve');t.text=s;r.append(t)
sources=[
[' 沙雅县棉花水足迹项目，',('研究代码与逐年对照','https://github.com/jiaju1115-code/shaya-cotton-water/tree/main/potential'),'，2000—2024 年。'],
[' NASA, ',('POWER','https://power.larc.nasa.gov/'),'，代表点 41.22°N、82.78°E。模拟从年内第 100 天持续至第 268 天。'],
[' Allen et al., ',('FAO-56','https://www.fao.org/4/x0490e/x0490e00.htm'),' (1998), chaps. 4, 7–8. Hoekstra, ',('Green-blue water accounting in a soil water balance','https://doi.org/10.1016/j.advwatres.2019.05.012'),' (2019), 112–17.'],
[' 《排灌机械工程学报》，',('《亏缺灌溉对南疆棉花生长和水分利用的影响》','https://zzs.ujs.edu.cn/pgjxgcxb/CN/10.3969/j.issn.1674-8530.19.0329'),'，分生育期田间试验。'],
[' 参见 ',('Agronomy 16, 359','https://www.mdpi.com/2073-4395/16/3/359'),'，蒸散分配结果。另见',('《双膜覆盖和咸水补灌对棉田土壤水盐分布及棉花产量的影响》','https://irrigate.whu.edu.cn/jsgg/CN/10.12396/jsgg.2025341'),'，研究区与试验结果。'],
[' 参见 ',('Agronomy 16, 2167','https://www.mdpi.com/2073-4395/16/21/2167'),'，南疆冬灌频次试验，讨论与结论。']]
for i,parts in enumerate(sources,1):
    note(i,parts)
    md.append('[^'+str(i)+']: '+''.join(s if isinstance(s,str) else '['+s[0]+']('+s[1]+')' for s in parts))
(rep/'中文研究总结.md').write_text('\n\n'.join(md)+'\n',encoding='utf8')
with ZipFile(cache/'body.docx') as z:files={f:z.read(f) for f in z.namelist()}
rels=L.fromstring(files['word/_rels/document.xml.rels'])
L.SubElement(rels,'{'+PR+'}Relationship',Id='rIdStudyFootnotes',Type=RT.FOOTNOTES,Target='footnotes.xml')
types=L.fromstring(files['[Content_Types].xml'])
L.SubElement(types,'{'+CT+'}Override',PartName='/word/footnotes.xml',ContentType='application/vnd.openxmlformats-officedocument.wordprocessingml.footnotes+xml')
files.update({'word/_rels/document.xml.rels':xml(rels),'[Content_Types].xml':xml(types),'word/footnotes.xml':xml(notes),'word/_rels/footnotes.xml.rels':xml(links)})
with ZipFile(rep/(name+'.docx'),'w',compression=ZIP_DEFLATED) as z:
    for f,v in files.items():z.writestr(f,v)
print('DOCX',len(doc.tables),'tables',len(doc.paragraphs),'paragraphs',sum(len(re.findall('[一-龥]',p.text)) for p in doc.paragraphs),'Chinese characters')
