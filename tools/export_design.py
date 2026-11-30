"""Export the reviewed Markdown design to a paginated Chinese PDF with vector UML.

Document tool dependency only: pip install reportlab
"""
import re
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.graphics.shapes import Drawing, Line, Polygon, Rect, String
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (SimpleDocTemplate, Paragraph, PageBreak, Spacer, Table,
                                TableStyle, KeepTogether, Preformatted)


BASE = Path(__file__).resolve().parents[1]


def arrow(drawing, x1,y1,x2,y2, dashed=False):
    drawing.add(Line(x1,y1,x2,y2,strokeColor=colors.HexColor("#607787"),
                     strokeWidth=.8,strokeDashArray=[3,2] if dashed else None))
    import math
    angle = math.atan2(y2-y1,x2-x1)
    points = [x2,y2,x2-6*math.cos(angle-.4),y2-6*math.sin(angle-.4),
              x2-6*math.cos(angle+.4),y2-6*math.sin(angle+.4)]
    drawing.add(Polygon(points,fillColor=colors.HexColor("#607787"),strokeColor=None))


def class_uml():
    drawing = Drawing(495,540)
    boxes = {
        "CliClient":(5,475,135,"run / render"), "TkClient":(170,475,135,"dispatch / draw_board"),
        "ViewBuilder":(350,475,140,"plan()"), "Controller":(85,390,135,"execute(text) : Feedback"),
        "ViewPart":(350,390,140,"kind / children"), "GameService":(85,300,135,"start / restart / load"),
        "JsonRepository":(260,300,140,"save / load / replay"),
        "GameSession":(85,210,135,"apply / undo / history"),
        "GameFactory":(260,210,140,"create(kind, size)"),
        "GameState":(5,120,135,"immutable board / turn"),
        "Action":(170,120,135,"kind / row / col"), "RuleSet":(350,120,140,"abstract: place / pass"),
        "GomokuRules":(275,20,125,"place()"), "GoRules":(415,20,80,"place / score"),
    }
    for a,b in (("CliClient","Controller"),("TkClient","Controller"),("ViewBuilder","ViewPart"),
                ("Controller","GameService"),("GameService","GameSession"),
                ("GameService","JsonRepository"),("GameService","GameFactory"),
                ("JsonRepository","GameFactory"),("GameSession","GameState"),
                ("GameSession","Action"),("GameSession","RuleSet"),
                ("GomokuRules","RuleSet"),("GoRules","RuleSet")):
        x1,y1,w1,_ = boxes[a]
        x2,y2,w2,_ = boxes[b]
        if y1 > y2:
            arrow(drawing,x1+w1/2,y1,x2+w2/2,y2+50)
        elif y1 < y2:
            arrow(drawing,x1+w1/2,y1+50,x2+w2/2,y2)
        else:
            arrow(drawing,x1+w1,y1+25,x2,y2+25)
    for name,(x,y,width,detail) in boxes.items():
        drawing.add(Rect(x,y,width,50,fillColor=colors.HexColor("#f0f6f7"),
                         strokeColor=colors.HexColor("#7596a2"),strokeWidth=.8))
        drawing.add(Line(x,y+28,x+width,y+28,strokeColor=colors.HexColor("#7596a2"),strokeWidth=.5))
        drawing.add(String(x+width/2,y+35,name,fontName="CN-Bold",fontSize=9,textAnchor="middle"))
        drawing.add(String(x+width/2,y+12,detail,fontName="CN",fontSize=7.5,textAnchor="middle"))
    return drawing


def sequence_uml():
    drawing = Drawing(495,390)
    actors = [(45,"Client"),(145,"Controller"),(245,"Service"),(345,"Session"),(445,"Rules")]
    for x,name in actors:
        drawing.add(Rect(x-40,350,80,30,fillColor=colors.HexColor("#f0f6f7"),strokeColor=colors.HexColor("#7596a2")))
        drawing.add(String(x,361,name,fontName="CN-Bold",fontSize=9,textAnchor="middle"))
        drawing.add(Line(x,350,x,10,strokeColor=colors.HexColor("#9dafb8"),strokeDashArray=[3,3]))
    for x1,x2,y,text,dashed in [
        (45,145,320,"execute(move 2 3)",False),(145,245,280,"move(2,3)",False),
        (245,345,240,"apply(Action)",False),(345,445,200,"place(state,1,2)",False),
        (445,345,160,"新状态 / GameError",True),(345,245,120,"保存备忘录与动作",True),
        (245,45,80,"Feedback：成功或失败",True),(45,145,40,"刷新棋盘与状态",False)]:
        arrow(drawing,x1,y,x2,y,dashed)
        drawing.add(String((x1+x2)/2,y+7,text,fontName="CN",fontSize=8,textAnchor="middle"))
    return drawing


def main():
    pdfmetrics.registerFont(TTFont("CN","C:/Windows/Fonts/simsun.ttc",subfontIndex=0))
    pdfmetrics.registerFont(TTFont("CN-Bold","C:/Windows/Fonts/simhei.ttf"))
    pdfmetrics.registerFontFamily("CN",normal="CN",bold="CN-Bold",italic="CN",boldItalic="CN-Bold")
    styles = {
        "body":ParagraphStyle("body",fontName="CN",fontSize=10,leading=16,spaceAfter=7,wordWrap="CJK"),
        "title":ParagraphStyle("title",fontName="CN-Bold",fontSize=23,leading=31,spaceAfter=18,textColor=colors.HexColor("#153745")),
        "h2":ParagraphStyle("h2",fontName="CN-Bold",fontSize=14,leading=21,spaceBefore=13,spaceAfter=9,keepWithNext=True,textColor=colors.HexColor("#153745")),
        "h3":ParagraphStyle("h3",fontName="CN-Bold",fontSize=11,leading=18,spaceBefore=8,spaceAfter=5,keepWithNext=True),
        "cell":ParagraphStyle("cell",fontName="CN",fontSize=8,leading=12,wordWrap="CJK",alignment=TA_LEFT),
        "code":ParagraphStyle("code",fontName="CN",fontSize=8,leading=13,wordWrap="CJK",backColor=colors.HexColor("#f1f5f6")),
    }

    def rich(text):
        text = escape(text)
        def link(match):
            label,url = match.group(1),match.group(2)
            if url.startswith("../demo/"):
                url = "https://github.com/vankari/oohw/blob/main/demo/"+url.split("/")[-1]
            elif not url.startswith("http"):
                return label
            return f'<link href="{url}" color="#226e8a">{label}</link>'
        text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)",link,text)
        text = re.sub(r"&lt;(https?://[^&]+)&gt;",r'<link href="\1" color="#226e8a">\1</link>',text)
        text = re.sub(r"`([^`]+)`",r'<font color="#226e8a">\1</font>',text)
        return re.sub(r"\*\*([^*]+)\*\*",r"<b>\1</b>",text)

    lines = (BASE/"docs/design.md").read_text(encoding="utf-8").splitlines()
    story = []
    index = 0
    diagrams = 0
    while index < len(lines):
        line = lines[index].strip()
        index += 1
        if not line:
            continue
        if line.startswith("```"):
            language = line[3:]
            code = []
            while index < len(lines) and not lines[index].startswith("```"):
                code.append(lines[index]); index += 1
            index += 1
            if language == "mermaid":
                diagrams += 1
                diagram = class_uml() if diagrams == 1 else sequence_uml()
                story.append(KeepTogether([Paragraph("图 1：核心类及依赖" if diagrams == 1 else "图 2：落子执行时序",styles["h3"]),diagram]))
            else:
                story.append(Preformatted("\n".join(code),styles["code"],maxLineLength=85))
            continue
        if line.startswith("|"):
            rows = [line]
            while index < len(lines) and lines[index].strip().startswith("|"):
                rows.append(lines[index].strip()); index += 1
            parsed = [[c.strip() for c in row.strip("|").split("|")] for row in rows]
            parsed = [row for row in parsed if not all(re.fullmatch(r":?-+:?",c.replace(" ","")) for c in row)]
            columns = len(parsed[0])
            widths = {2:[125,370],3:[115,170,210]}.get(columns,[495/columns]*columns)
            table = Table([[Paragraph(rich(cell),styles["cell"]) for cell in row] for row in parsed],
                          colWidths=widths,repeatRows=1,hAlign="LEFT")
            table.setStyle(TableStyle([
                ("BACKGROUND",(0,0),(-1,0),colors.HexColor("#dcebf0")),
                ("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white,colors.HexColor("#f5f8f9")]),
                ("VALIGN",(0,0),(-1,-1),"TOP"),("BOX",(0,0),(-1,-1),.5,colors.HexColor("#b8c9d0")),
                ("INNERGRID",(0,0),(-1,-1),.25,colors.HexColor("#d0dce1")),
                ("TOPPADDING",(0,0),(-1,-1),7),("BOTTOMPADDING",(0,0),(-1,-1),7),
                ("LEFTPADDING",(0,0),(-1,-1),7),("RIGHTPADDING",(0,0),(-1,-1),7)]))
            story.extend([table,Spacer(1,9)])
            continue
        level = len(line)-len(line.lstrip("#"))
        style = "title" if level == 1 else "h2" if level == 2 else "h3" if level else "body"
        text = line[level:].strip() if level else line
        if level == 2 and text == "4. UML":
            story.append(PageBreak())
        story.append(Paragraph(rich(text),styles[style]))

    def footer(canvas,doc):
        canvas.setFont("CN",8)
        canvas.setFillColor(colors.HexColor("#627c88"))
        canvas.drawString(50,30,"OOHW · 棋类对战平台 · 第一阶段")
        canvas.drawRightString(A4[0]-50,30,f"{doc.page}")
    target = BASE/"docs/第一阶段设计文档.pdf"
    SimpleDocTemplate(str(target),pagesize=A4,leftMargin=50,rightMargin=50,topMargin=45,bottomMargin=48,
                      title="棋类对战平台 第一阶段设计文档",author="oohw").build(story,onFirstPage=footer,onLaterPages=footer)
    print(target)


if __name__ == "__main__":
    main()
