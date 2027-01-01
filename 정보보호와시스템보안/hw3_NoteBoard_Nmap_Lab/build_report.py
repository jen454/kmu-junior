from pathlib import Path
from PIL import Image
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from xml.sax.saxutils import escape
import re
import unicodedata
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Image as PdfImage, PageBreak, KeepTogether, Table as PdfTable, TableStyle
from reportlab.lib.styles import ParagraphStyle


class BoldParagraph(Paragraph):
    def draw(self):
        super().draw()
        self.canv.saveState()
        self.canv.translate(0.22, 0)
        super().draw()
        self.canv.restoreState()


ROOT = Path(__file__).resolve().parent
CAP = ROOT / "보고서 캡쳐본"
ASSETS = ROOT / ".보고서_작업"
ASSETS.mkdir(exist_ok=True)
OUT = ROOT / "과제3_통합보고서_초안.docx"
PDF_OUT = ROOT / "과제3_통합보고서_초안.pdf"

pdfmetrics.registerFont(TTFont("ArialUnicode", "/Library/Fonts/Arial Unicode.ttf"))
pdfstyles = {
    "title": ParagraphStyle("title", fontName="ArialUnicode", fontSize=16, leading=22, alignment=1,
                            spaceAfter=5, textColor=colors.HexColor("#142333"), wordWrap="CJK"),
    "author": ParagraphStyle("author", fontName="ArialUnicode", fontSize=9.5, leading=14, alignment=2,
                             spaceAfter=9, wordWrap="CJK"),
    "Report Section": ParagraphStyle("section", fontName="ArialUnicode", fontSize=13, leading=18,
                                     spaceBefore=8, spaceAfter=5, textColor=colors.HexColor("#1c2736"),
                                     wordWrap="CJK", keepWithNext=True),
    "Report Subsection": ParagraphStyle("subsection", fontName="ArialUnicode", fontSize=10.3, leading=15,
                                        spaceBefore=6, spaceAfter=2, textColor=colors.HexColor("#1c2736"),
                                        wordWrap="CJK", keepWithNext=True),
    "Normal": ParagraphStyle("normal", fontName="ArialUnicode", fontSize=9.7, leading=14.1,
                             spaceAfter=4, wordWrap="CJK"),
    "Report Caption": ParagraphStyle("caption", fontName="ArialUnicode", fontSize=8, leading=11,
                                     alignment=1, textColor=colors.HexColor("#58676e"),
                                     spaceAfter=4, wordWrap="CJK"),
}
story = []
figure_count = 0


def shot(part, stamp):
    matches = [p for p in (CAP / str(part)).rglob("*.png") if stamp in p.name]
    if len(matches) != 1:
        raise ValueError((part, stamp, matches))
    return matches[0]


def attachment(number):
    name = f"사용자 첨부 파일{number if number > 1 else ''}.png"
    matches = [p for p in (CAP / "3" / "ai 사용").iterdir()
               if p.is_file() and unicodedata.normalize("NFC", p.name) == name]
    if len(matches) != 1:
        raise ValueError((name, matches))
    return matches[0]


def crop(name, src, box=None):
    target = ASSETS / f"{name}.png"
    with Image.open(src) as image:
        if box:
            image = image.crop(box)
        image.save(target, optimize=True)
    return target


def set_run_font(run, size=None, bold=None, color=None):
    run.font.name = "Apple SD Gothic Neo"
    rpr = run._element.get_or_add_rPr()
    rf = rpr.rFonts
    if rf is None:
        rf = OxmlElement("w:rFonts")
        rpr.insert(0, rf)
    for script in ("ascii", "hAnsi", "eastAsia", "cs"):
        rf.set(qn(f"w:{script}"), "Apple SD Gothic Neo")
    if size is not None:
        run.font.size = Pt(size)
    if bold is not None:
        run.bold = bold
    if color is not None:
        run.font.color.rgb = RGBColor(*color)
    return run


doc = Document()
sec = doc.sections[0]
sec.page_width = Inches(8.27)
sec.page_height = Inches(11.69)
sec.top_margin = Inches(0.60)
sec.bottom_margin = Inches(0.55)
sec.left_margin = Inches(0.67)
sec.right_margin = Inches(0.67)
sec.header_distance = Inches(0.25)
sec.footer_distance = Inches(0.28)

normal = doc.styles["Normal"]
normal.font.name = "Apple SD Gothic Neo"
normal.font.size = Pt(9.7)
normal.paragraph_format.space_after = Pt(4)
normal.paragraph_format.line_spacing = 1.13
normal.paragraph_format.widow_control = False

for stylename, size, before, after in [
    ("Report Section", 13, 8, 5),
    ("Report Subsection", 10.3, 6, 2),
    ("Report Caption", 8.0, 1, 4),
]:
    st = doc.styles.add_style(stylename, WD_STYLE_TYPE.PARAGRAPH)
    st.base_style = normal
    st.font.name = "Apple SD Gothic Neo"
    st.font.size = Pt(size)
    st.font.bold = stylename != "Report Caption"
    st.font.color.rgb = RGBColor(28, 39, 54) if stylename != "Report Caption" else RGBColor(88, 95, 103)
    st.paragraph_format.space_before = Pt(before)
    st.paragraph_format.space_after = Pt(after)
    st.paragraph_format.keep_with_next = True


def para(text="", style=None, align=None):
    p = doc.add_paragraph(style=style)
    if align is not None:
        p.alignment = align
    set_run_font(p.add_run(text))
    cls = BoldParagraph if style in ("Report Section", "Report Subsection") else Paragraph
    story.append(cls(escape(text), pdfstyles[style or "Normal"]))
    return p


def section(title):
    para(title, "Report Section")


def sub(title):
    para(title, "Report Subsection")


def figure(path, caption, width=6.65):
    global figure_count
    figure_count += 1
    caption = re.sub(r"^그림 \d+\.", f"그림 {figure_count}.", caption)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.keep_with_next = True
    p.add_run().add_picture(str(path), width=Inches(width))
    c = para(caption, "Report Caption", WD_ALIGN_PARAGRAPH.CENTER)
    cap_flowable = story.pop()
    with Image.open(path) as im:
        h = width * 72 * im.height / im.width
    story.append(KeepTogether([PdfImage(str(path), width=width * 72, height=h), cap_flowable]))
    return c


def page():
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(0)
    p.add_run().add_break(WD_BREAK.PAGE)
    story.append(PageBreak())


def small_table(rows, widths=None):
    t = doc.add_table(rows=0, cols=len(rows[0]))
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.style = "Light Shading Accent 1"
    for row in rows:
        cells = t.add_row().cells
        for i, val in enumerate(row):
            cells[i].text = str(val)
            cells[i].vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            for p in cells[i].paragraphs:
                p.paragraph_format.space_after = Pt(0)
                for r in p.runs:
                    set_run_font(r, 8.7)
    if widths:
        for row in t.rows:
            for i, w in enumerate(widths):
                row.cells[i].width = Inches(w)
    doc.add_paragraph().paragraph_format.space_after = Pt(0)
    cell_style = ParagraphStyle("table-cell", fontName="ArialUnicode", fontSize=8.5,
                                leading=11.5, wordWrap="CJK")
    pdf_rows = [[Paragraph(escape(str(val)), cell_style) for val in row] for row in rows]
    pdf_table = PdfTable(pdf_rows, colWidths=[w * 72 for w in widths] if widths else None,
                         repeatRows=1, hAlign="CENTER")
    pdf_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e7edf2")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("LINEBELOW", (0, 0), (-1, -1), 0.25, colors.HexColor("#cfd8df")),
    ]))
    pdf_table.spaceAfter = 5
    story.append(pdf_table)
    return t


# Only the relevant portions of the student's original screenshots are used.
version_check = crop("00_nmap_version", shot(1, "11.53.15"), (0, 45, 1517, 215))
start = crop("01_noteboard_start", shot(1, "11.58.34"), (0, 75, 1421, 222))
browser_check = crop("01b_browser_check", shot(1, "12.01.12"), (110, 65, 1980, 300))
scan = crop("02_two_ports", shot(1, "12.51.47"))
wire = crop("03_tcp_response", shot(1, "12.54.25"), (0, 76, 2360, 410))
stopped = crop("04_stopped", shot(1, "1.21.15"))
onsite1_scan = crop("04b_onsite1_scan", shot(1, "12.57.56"))
onsite1_wire = crop("04c_onsite1_wire", shot(1, "12.57.50"), (0, 76, 2300, 425))
range_scan = crop("05_16_ports", shot(1, "1.08.57"))
version = crop("06_werkzeug", shot(1, "1.12.16"))
wire_range = crop("07_16_syn_ports", shot(1, "9.40.06"), (0, 72, 1800, 855))
wire_conversations = crop("07a_tcp_conversations", shot(1, "9.41.35"), (480, 30, 2000, 750))
wire_service = crop("07b_service_wire", shot(1, "1.12.08"), (0, 76, 2300, 485))

wifi = crop("08_wifi", shot(2, "2.58.53"), (590, 575, 1875, 1160))
admin = crop("09_admin", shot(2, "3.02.50"), (590, 770, 1875, 1000))
remote = crop("09b_remote_admin", shot(2, "3.00.36"), (590, 385, 1875, 635))
port_forward = crop("10_forward", shot(2, "3.00.02"), (590, 380, 1875, 535))
dmz = crop("10b_dmz", shot(2, "3.00.08"), (590, 385, 1875, 600))
misc = crop("11_upnp", shot(2, "3.03.04"), (590, 710, 1875, 850))
log = crop("12_log", shot(2, "3.02.42"), (590, 385, 1875, 575))
firmware = crop("13_firmware", shot(2, "3.02.57"), (590, 385, 1875, 760))
device_shots = list((CAP / "3").glob("*.png"))
if len(device_shots) != 1:
    raise ValueError(("household device screenshots", device_shots))
device = device_shots[0]
top100 = crop("14_device_top100", device, (0, 460, 1720, 805))
service = crop("15_device_service", device, (0, 795, 1740, 1200))
ai_question = crop("16_ai_question_and_answer", shot(3, "6.23.10"), (690, 380, 2300, 1385))
ai_port88 = crop("17_ai_port_88", shot(3, "6.23.23"), (750, 390, 2250, 690))
ai_port5000 = crop("18_ai_port_5000", shot(3, "6.23.26"), (750, 350, 2250, 610))
ai_port5900 = crop("19_ai_port_5900", shot(3, "6.23.28"), (750, 380, 2250, 690))
ai_security_services = crop("20_ai_security_services", shot(3, "6.24.07"), (690, 390, 2300, 1320))
ai_security_firewall = crop("21_ai_security_firewall", shot(3, "6.24.11"), (690, 460, 2300, 980))
ai_new_question = crop("22_ai_security_question", attachment(1), (750, 225, 2300, 1040))
ai_new_actions = crop("23_ai_security_actions", attachment(2), (750, 330, 2300, 1550))


# Page 1: lab preparation, server run, two-port result and packet evidence.
p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_after = Pt(5)
set_run_font(p.add_run("Nmap/Wireshark 실습과 가정용 네트워크 보안 조사"), 16, True, (20, 35, 51))
story.append(Paragraph("Nmap/Wireshark 실습과 가정용 네트워크 보안 조사", pdfstyles["title"]))
p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
p.paragraph_format.space_after = Pt(9)
set_run_font(p.add_run("소프트웨어학부 20223098 신진욱"), 9.5)
story.append(Paragraph("소프트웨어학부 20223098 신진욱", pdfstyles["author"]))

section("1. 교안 51~57쪽 실행 결과 (1/4)")
para("실습은 macOS에서 진행했다. Nmap 버전은 7.993이었고, Windows용 Npcap 대신 Wireshark의 루프백 인터페이스 lo0에서 로컬 패킷을 확인했다. 이번 대상 주소 127.0.0.1은 내 컴퓨터를 가리킨다.")
figure(version_check, "그림 1. macOS 터미널에서 확인한 Nmap 7.993", 6.1)
sub("NoteBoard 실행과 기본 포트 검사")
para("과제 폴더에서 sh run_app.sh로 NoteBoard를 실행하니 127.0.0.1:5000에서 서버가 시작됐다. 브라우저의 /lab-check 경로에서도 ‘NoteBoard classroom marker’ 응답을 확인했다. 서버를 켜 둔 채 두 포트를 스캔했다.")
figure(start, "그림 1. NoteBoard가 127.0.0.1:5000에서 실행된 화면", 6.4)
figure(browser_check, "그림 1. 브라우저의 /lab-check 응답 확인", 6.4)
para("nmap -sT -Pn -p 5000,5009 127.0.0.1을 실행하니 5000/tcp는 open, 5009/tcp는 closed였다. NoteBoard가 실행 중인 5000번은 연결을 받았고, 5009번은 연결을 거절했다. 결과에 표시된 upnp와 airport-admin은 포트 번호에 붙은 기본 이름이므로 실제 실행 프로그램을 알려 주지는 않는다.")
figure(scan, "그림 2. 서버 실행 중 5000번은 open, 5009번은 closed", 6.4)
sub("Wireshark로 확인한 응답 차이")
para("lo0에서 tcp.port == 5000 || tcp.port == 5009 필터를 적용했다. 5000번은 SYN에 SYN/ACK가 돌아온 뒤 ACK로 연결이 성립했고, 5009번은 SYN에 RST/ACK가 돌아왔다. Nmap의 open/closed 판정과 패킷 흐름이 일치했다. 뒤이어 보이는 5000번 RST/ACK는 연결 정리 과정이다.")
figure(wire, "그림 3. 5000번의 SYN/ACK와 5009번의 RST/ACK (lo0 캡처)", 6.4)

page()

# Page 2: controlled comparisons, range scan and -sV identification.
section("1. 교안 51~57쪽 실행 결과 (2/4)")
sub("서버 종료 후 다시 검사")
para("NoteBoard를 종료하고 두 포트를 다시 검사했다. 이번에는 5000번과 5009번이 모두 closed였다. 서버가 실행 중일 때만 5000번에서 연결을 받았다는 뜻이다.")
figure(stopped, "그림 4. NoteBoard 종료 후 5000번과 5009번이 모두 closed", 6.25)
sub("16개 포트로 범위 확장")
para("nmap -sT -Pn -n -p 4995-5010 127.0.0.1로 범위를 넓혔다. 16개 중 5000번만 open이고 나머지 15개는 closed였다. Wireshark에서도 각 포트로 향한 SYN 요청이 하나씩 보였다. 포트 상태는 요청 자체가 아니라 뒤따른 응답과 Nmap 출력으로 판단했다.")
figure(range_scan, "그림 5. 4995~5010번 검사 결과: 5000번만 open", 6.25)
sub("생성형 AI에 문의한 웹서버 종류 확인 명령")
para("생성형 AI에 웹서버의 실제 종류를 확인할 Nmap 옵션을 물었고, 서비스 버전 탐지 옵션 -sV를 적용했다. 실행한 명령은 nmap -sT -sV -Pn -n -p 5000 127.0.0.1이다. 결과가 ‘http Werkzeug httpd 3.1.9 (Python 3.13.18)’로 나와 5000번의 HTTP 서버를 식별했다. 따라서 앞선 upnp는 실제 웹서버 이름이 아니었다.")
figure(version, "그림 6. -sV로 확인한 Werkzeug HTTP 서버와 Python 버전", 6.25)
para("이 실습의 검사 대상은 내 Mac을 가리키는 127.0.0.1이었다. 뒤에서 다룰 가정 내 iMac 검사와는 대상이 다르다.")

page()

# Page 3: field exercise 1 and the SYN evidence from field exercise 2.
section("1. 교안 51~57쪽 실행 결과 (3/4)")
sub("현장실습 1: -n 옵션을 넣은 재검사")
para("이번에는 -n을 넣어 이름 조회 없이 두 포트를 검사했다. 서버를 다시 켠 상태라 5000번은 open, 5009번은 closed로 나왔다. Wireshark에서는 5000번의 SYN → SYN/ACK → ACK와 5009번의 SYN → RST/ACK를 다시 볼 수 있었다. -n을 넣어도 포트 판정은 같았다.")
figure(onsite1_scan, "그림 1. 현장실습 1의 -n 포함 Nmap 결과", 6.25)
figure(onsite1_wire, "그림 1. 현장실습 1의 Wireshark: 5000번 연결과 5009번 거절", 6.25)

sub("현장실습 2: 16개 포트와 서비스 탐지 패킷")
para("4995~5010번을 검사할 때 tcp.flags.syn == 1 && tcp.flags.ack == 0 필터를 적용했다. 전체 47개 패킷 중 SYN 요청 16개가 보였다. Wireshark에 목적지 포트와 출발 포트 열을 추가하니, 목적지 포트는 4995~5010번으로 각각 다르고 출발 포트도 연결마다 다른 것을 확인할 수 있었다. 5000번에는 SYN/ACK가, 나머지 포트에는 RST/ACK가 돌아와 Nmap의 open/closed 결과와 맞았다.")
figure(wire_range, "그림 1. 포트 열을 추가한 SYN 패킷 목록: 목적지 포트 16개 확인", 6.25)

page()

# Page 4: the TCP Conversations comparison and service scan packets.
section("1. 교안 51~57쪽 실행 결과 (4/4)")
sub("현장실습 2: TCP 대화와 서비스 식별")
para("Statistics의 Conversations 창에서도 TCP 대화가 16개로 표시됐다. 각 행은 127.0.0.1의 서로 다른 출발 포트와 검사 대상 포트 사이의 흐름이다. 5000번 대화는 패킷 6개였고, 닫힌 포트의 대화는 각각 2개였다.")
figure(wire_conversations, "그림 1. Conversations의 TCP 탭: 포트별 대화 16개", 6.25)
para("처음 저장한 서비스 버전 검사 캡처에는 5000번을 향한 TCP 연결 두 건이 보이지만 HTTP 식별 요청과 응답은 남아 있지 않았다.")
figure(wire_service, "그림 1. -sV 실행 때 5000번에서 관찰한 TCP 연결", 6.25)
para("확인을 위해 같은 -sV 명령을 다시 실행하면서 lo0에서 패킷을 추가로 저장했다. 새 캡처에서는 HTTP 요청과 응답을 직접 확인했다. 응답의 Server 값은 앞에서 본 Nmap의 Werkzeug 식별 결과와 일치했다.")
small_table([
    ["프레임", "패킷", "확인한 내용"],
    ["20", "HTTP 요청", "GET /"],
    ["24", "HTTP 응답", "200 OK / Server: Werkzeug/3.1.9 Python/3.13.18"],
], widths=[0.65, 1.15, 4.45])
page()

# Page 4: router security, first two classes of controls.
section("2. 가정용 무선공유기 보안 기능 (1/2)")
para("ipTIME A604M에 관리자 권한으로 접속해 설정을 조사했다. 화면에서 확인한 상태와 기능의 역할을 구분해 적었으며, 설정 변경이나 외부 접속 시험은 하지 않았다.")
sub("① 무선 암호화")
para("5 GHz 무선망은 WPA2PSK + AES였다. WPA2PSK는 공유 비밀번호로 접속 기기를 확인하고, AES는 무선 통신을 암호화해 데이터 노출을 줄인다. 2.4 GHz는 암호화 사용 표시만 확인했으며 세부 방식과 비밀번호 강도는 알 수 없었다.")
sub("② WPS")
para("5 GHz의 WPS는 켜져 있었다. WPS는 버튼이나 PIN으로 새 기기를 간편하게 연결한다. 평소 사용하지 않는 기능이라면 꺼 두는 편이 접속 경로를 줄일 수 있다.")
figure(wifi, "그림 7. 5 GHz 무선망의 WPA2PSK + AES와 WPS 활성화", 6.25)
sub("③ 관리자 계정과 로그인 보호")
para("관리자 암호는 설정을 바꿀 수 있는 사람을 제한한다. 현재 암호가 설정되어 있었고, 세션 방식 로그인은 10분간 사용하지 않으면 자동 로그아웃됐다. 세 번 이상 로그인에 실패하면 보안 문자를 요구해 반복 시도를 어렵게 한다. 암호의 실제 강도는 알 수 없었다.")
figure(admin, "그림 8. 관리자 세션의 자동 로그아웃과 보안 문자 조건", 6.25)
sub("④ 원격 관리자 접근")
para("원격 관리는 집 밖에서 공유기 관리 화면에 접속하는 기능이다. 이 공유기에서는 원격 관리 포트가 설정되지 않아 기능을 사용하지 않는 것으로 보였다. 외부에서 관리 화면에 접속할 일이 없다면 이 상태를 유지하는 편이 좋다.")
figure(remote, "그림 9. 원격 관리 포트 사용 항목이 꺼진 상태", 6.25)

page()

# Page 5: router security, exposure, logs, updates.
section("2. 가정용 무선공유기 보안 기능 (2/2)")
sub("⑤ 포트 포워딩과 DMZ/Twin-IP")
para("포트 포워딩은 공유기의 특정 외부 포트로 들어온 요청을 지정한 내부 기기의 포트로 전달한다. DMZ/Twin-IP는 선택한 내부 기기가 외부 요청을 더 넓게 받을 수 있게 한다. 원격 접속이 필요할 때 쓰지만 내부 기기의 노출 범위가 커질 수 있어 사용 목적을 확인해야 한다. 조사한 수동 포트 포워딩 목록은 비어 있었고 DMZ/Twin-IP도 사용하지 않았다.")
figure(port_forward, "그림 10. 비어 있는 수동 포트 포워딩 목록", 6.25)
figure(dmz, "그림 11. DMZ/Twin-IP 미사용과 UPnP 릴레이 실행", 6.25)
sub("⑥ UPnP")
para("UPnP는 내부 기기가 필요에 따라 공유기에 포트 매핑을 자동으로 요청하는 기능이다. 화면에는 UPnP가 실행 중이라고 표시됐다. 수동 규칙을 만들지 않아도 매핑이 생길 수 있으므로, 수동 목록이 비었다는 사실만으로 외부 연결 경로가 없다고 말할 수는 없다. 실제 자동 매핑 목록과 사용 필요성을 따로 확인할 필요가 있다.")
figure(misc, "그림 12. 공유기의 UPnP 실행 상태", 6.25)
sub("⑦ 시스템 로그")
para("시스템 로그는 공유기에서 일어난 관리자 로그인과 IP 주소 할당 같은 사건을 기록한다. 이상 동작이 의심될 때 이전 기록을 살펴볼 수 있는 기능이다. 조사 화면에는 로그가 켜져 있었고 로그인 및 DHCP 할당 기록이 남아 있었다. 별도 네트워크 감시는 중단 상태여서 로그 기능과 혼동하지 않았다.")
figure(log, "그림 13. 관리자 로그인과 DHCP 할당이 남은 시스템 로그", 6.25)
sub("⑧ 펌웨어 업데이트")
para("펌웨어 업데이트는 공유기 내부 소프트웨어의 오류나 보안 문제를 수정하는 수단이다. 현재 버전은 10.00.0, 만든 날짜는 2017.07.26으로 표시됐다. 화면은 최신 버전을 검색 중이어서 현재 버전이 최신인지 확인되지는 않았다. 보안 수정 여부를 판단하려면 제조사의 해당 모델 배포 내역을 확인해야 한다.")
figure(firmware, "그림 14. 펌웨어 버전과 최신 버전 검색 화면", 6.25)

page()

# Page 6: Nmap on the household iMac and AI recommendations.
section("3. 가정 내 연결 기기의 열린 포트 조사")
para("공유기에 연결된 iMac(192.168.0.23)을 대상으로, 같은 집의 Mac(192.168.0.25)에서 Nmap을 직접 실행했다. 처음 시작한 전체 포트 검사는 오래 걸려 중단했고, 자주 쓰이는 TCP 포트 100개만 검사했다. 전체 65,535개 포트나 UDP까지 조사한 결과는 아니다.")
sub("상위 100개 TCP 포트 검사")
para("명령은 nmap -sT -Pn -n -T4 --top-ports 100 --reason --max-retries 1 --host-timeout 45s 192.168.0.23이다. 88, 5000, 5900번이 SYN/ACK를 받아 open으로 표시됐고, 나머지 97개는 연결 거절로 closed였다. -Pn을 사용했으므로 ‘Host is up’ 문구만으로 별도의 호스트 응답을 입증하지는 않는다.")
figure(top100, "그림 15. iMac의 상위 100개 포트 검사: open 3개, closed 97개", 6.25)
sub("서비스 재검사와 결과의 차이")
para("nmap -sT -sV --version-light -Pn -n -p 88,5000,5900 --reason --host-timeout 60s 192.168.0.23으로 세 포트를 재검사했다. 5000번은 RTSP, 5900번은 Apple remote desktop VNC로 표시됐다. 첫 결과에서 5000번 옆에 나온 upnp는 번호에 따른 기본 이름이었다. 5000번은 과제 문서에서 AirPlay 관련 포트로 설명된 번호다. 다만 이 iMac에서 어떤 프로세스가 해당 포트를 열었는지는 Nmap 결과만으로 확인되지 않는다. 88번은 두 번째 검사에서 응답이 없어 filtered로 바뀌었고, 실제 서비스는 확인되지 않았다.")
figure(service, "그림 16. -sV 결과: 88번 filtered, 5000번 RTSP, 5900번 Apple VNC", 6.25)
sub("생성형 AI의 보안 점검 의견")
para("두 스캔 결과를 생성형 AI에 보여 주고 각 포트에서 확인할 보안 설정을 물었다. 추가로 iMac의 보안을 강화할 방법도 질문했다. 답변에서는 사용하지 않는 화면 공유/원격 관리(5900번)와 AirPlay 수신(5000번)을 끄고, 필요한 경우에는 접속 사용자를 제한하라고 했다. 88번은 실제로 어떤 프로세스가 사용하는지 먼저 확인하라는 의견이었다. 포트 번호와 Nmap의 서비스 추정만으로 그 프로세스를 단정하지는 않았다.")
sub("그 밖의 보안 강화 조언")
para("AI는 macOS 방화벽, 공유기의 포트 포워딩/UPnP/DMZ, 운영체제 업데이트도 점검하라고 했다. 이번에는 설정을 바꾸지 않았으므로 실제 개선 효과를 재검사하지는 않았다. FileVault와 백업에 관한 일반적인 조언도 있었지만, 포트 스캔 결과와 직접 관련된 항목을 중심으로 정리했다.")

page()

# Appendix: only the relevant parts of the student's AI exchange (answers 1, 2, and 5).
section("부록. 생성형 AI 질의/답변 화면 (1/3)")
sub("1. Nmap 검사 결과 분석")
para("Nmap 결과 이미지 두 장을 첨부해 열린 포트의 의미와 88번 포트의 상태 차이를 질문했다. 아래 화면에는 질문과 AI의 검사 결과 정리가 함께 보인다.")
figure(ai_question, "그림 1. Nmap 결과를 첨부한 질문과 AI의 분석 답변", 6.55)
sub("2. 포트별 역할과 확인할 점")
figure(ai_port88, "그림 1. AI 답변 중 88번 포트 설명", 6.55)
figure(ai_port5000, "그림 1. AI 답변 중 5000번 포트 설명", 6.55)
figure(ai_port5900, "그림 1. AI 답변 중 5900번 포트 설명", 6.55)

page()

section("부록. 생성형 AI 질의/답변 화면 (2/3)")
sub("5. 실제 확인할 보안 설정")
para("처음 받은 답변 중 화면 공유/원격 관리, AirPlay 수신, 방화벽과 공유기 설정에 관한 부분을 담았다. 이후 보안 강화 방법을 직접 묻자 AI는 사용하지 않는 공유 기능 비활성화, 88번 포트의 실제 실행 프로세스 확인, 방화벽과 공유기 설정 점검을 다시 권했다. 이는 실행할 수 있는 점검 항목이며, 실제로 설정을 바꾸거나 취약점이 확인됐다는 뜻은 아니다.")
figure(ai_security_services, "그림 1. 5900번과 5000번 포트에 대한 AI의 보안 점검 항목", 6.55)
figure(ai_security_firewall, "그림 1. 방화벽과 공유기에 대한 AI의 보안 점검 항목", 6.55)

page()

section("부록. 생성형 AI 질의/답변 화면 (3/3)")
sub("보안 강화를 위한 추가 질문과 조언")
para("포트 검사 결과를 설명받은 뒤 iMac의 보안 강화 방법을 다시 물었다. AI는 5900번 화면 공유/원격 관리와 5000번 AirPlay 수신 기능을 사용하지 않는다면 비활성화하고, 88번은 실제 사용 프로세스를 확인하라고 권했다. 아래 화면은 질문과 답변의 해당 부분을 보여 준다.")
figure(ai_new_question, "그림 1. iMac 보안 강화 조언을 요청한 질문과 포트별 권고", 5.75)
figure(ai_new_actions, "그림 1. 화면 공유/원격 관리 및 AirPlay 수신에 관한 AI의 조언", 5.35)


# A simple page number improves navigation without changing the requested title block.
footer = sec.footer.paragraphs[0]
footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
set_run_font(footer.add_run("정보보호와 시스템보안  /  "), 8, color=(110, 118, 126))
field = OxmlElement("w:fldSimple")
field.set(qn("w:instr"), "PAGE")
footer._p.append(field)

doc.core_properties.title = "Nmap/Wireshark 실습과 가정용 네트워크 보안 조사"
doc.core_properties.author = "신진욱"
doc.save(OUT)
print(OUT)

def pdf_footer(canvas, pdf_doc):
    canvas.saveState()
    canvas.setFont("ArialUnicode", 8)
    canvas.setFillColor(colors.HexColor("#6e767e"))
    canvas.drawCentredString(A4[0] / 2, 27, f"정보보호와 시스템보안  /  {pdf_doc.page}")
    canvas.restoreState()


pdf_doc = SimpleDocTemplate(
    str(PDF_OUT), pagesize=A4,
    leftMargin=0.67 * 72, rightMargin=0.67 * 72,
    topMargin=0.60 * 72, bottomMargin=0.55 * 72,
    title="Nmap/Wireshark 실습과 가정용 네트워크 보안 조사", author="신진욱",
)
pdf_doc.build(story, onFirstPage=pdf_footer, onLaterPages=pdf_footer)
print(PDF_OUT)
