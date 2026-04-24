"""
EduFranchise — PDF generation (ReportLab).

Three pure render functions that each return `bytes`:
    render_report_card(student)  -> bytes
    render_id_card(student)      -> bytes
    render_fee_receipt(payment)  -> bytes

Design note: ReportLab's variable-font support is unreliable on Windows, so
we use the built-in Times-Roman family for serif display and Helvetica for
sans. The editorial palette (ink navy + brass) is preserved via color
constants, giving a cohesive look with the web theme without font embedding.
"""
from io import BytesIO
from datetime import datetime
from decimal import Decimal

from reportlab.lib.colors import HexColor, white, black
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.lib.enums import TA_LEFT, TA_RIGHT, TA_CENTER
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    Flowable,
    KeepTogether,
)


# ------------------------------------------------------------
# Editorial palette (mirrors static/css/theme.css)
# ------------------------------------------------------------
INK = HexColor('#0B1D3A')
INK_SOFT = HexColor('#1E2F4F')
BRASS = HexColor('#B58A3E')
BRASS_DEEP = HexColor('#8C6A28')
PARCHMENT = HexColor('#F3EFE4')
IVORY = HexColor('#FAF7F0')
RULE = HexColor('#D9CFB8')
MUTED = HexColor('#6B6556')
CRIMSON = HexColor('#9B2C2C')
FOREST = HexColor('#2F5D3A')


# ------------------------------------------------------------
# Paragraph styles
# ------------------------------------------------------------
def _styles():
    base = getSampleStyleSheet()
    styles = {
        'masthead': ParagraphStyle(
            'masthead', parent=base['Normal'],
            fontName='Times-BoldItalic', fontSize=22, textColor=INK,
            leading=26, spaceAfter=0,
        ),
        'masthead_sub': ParagraphStyle(
            'masthead_sub', parent=base['Normal'],
            fontName='Helvetica-Bold', fontSize=7, textColor=MUTED,
            leading=10, spaceAfter=0, alignment=TA_LEFT,
        ),
        'kicker': ParagraphStyle(
            'kicker', parent=base['Normal'],
            fontName='Helvetica-Bold', fontSize=7.5, textColor=BRASS_DEEP,
            leading=10, spaceAfter=4, alignment=TA_LEFT,
            wordSpace=1.5,
        ),
        'title': ParagraphStyle(
            'title', parent=base['Normal'],
            fontName='Times-Bold', fontSize=22, textColor=INK,
            leading=26, spaceAfter=4,
        ),
        'subtitle': ParagraphStyle(
            'subtitle', parent=base['Normal'],
            fontName='Times-Italic', fontSize=13, textColor=INK_SOFT,
            leading=16, spaceAfter=14,
        ),
        'body': ParagraphStyle(
            'body', parent=base['Normal'],
            fontName='Helvetica', fontSize=10, textColor=INK,
            leading=14, spaceAfter=6,
        ),
        'label': ParagraphStyle(
            'label', parent=base['Normal'],
            fontName='Helvetica-Bold', fontSize=7, textColor=MUTED,
            leading=9, spaceAfter=2,
        ),
        'value': ParagraphStyle(
            'value', parent=base['Normal'],
            fontName='Times-Roman', fontSize=12, textColor=INK,
            leading=15, spaceAfter=8,
        ),
        'big_num': ParagraphStyle(
            'big_num', parent=base['Normal'],
            fontName='Times-Bold', fontSize=26, textColor=INK,
            leading=30, alignment=TA_RIGHT,
        ),
        'footer': ParagraphStyle(
            'footer', parent=base['Normal'],
            fontName='Helvetica', fontSize=7, textColor=MUTED,
            leading=10, alignment=TA_CENTER,
        ),
    }
    return styles


class BrassRule(Flowable):
    """A brass horizontal hairline."""
    def __init__(self, width, color=BRASS, thickness=1.2):
        super().__init__()
        self.width = width
        self.color = color
        self.thickness = thickness

    def wrap(self, _w, _h):
        return self.width, self.thickness

    def draw(self):
        self.canv.setStrokeColor(self.color)
        self.canv.setLineWidth(self.thickness)
        self.canv.line(0, 0, self.width, 0)


# ------------------------------------------------------------
# Report Card
# ------------------------------------------------------------
def render_report_card(student) -> bytes:
    """Student report card — A4 portrait, editorial layout."""
    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=A4,
        leftMargin=22 * mm, rightMargin=22 * mm,
        topMargin=20 * mm, bottomMargin=18 * mm,
        title=f'Report Card — {student}',
        author='EduFranchise',
    )
    st = _styles()
    content_width = A4[0] - 44 * mm
    story = []

    # Masthead
    story.append(Paragraph('EduFranchise', st['masthead']))
    story.append(Paragraph('SCHOOL NETWORK &middot; EST. 2026', st['masthead_sub']))
    story.append(Spacer(1, 4))
    story.append(BrassRule(content_width, color=BRASS, thickness=1.5))
    story.append(Spacer(1, 16))

    # Kicker + Title
    story.append(Paragraph('ACADEMIC TRANSCRIPT &middot; TERM REPORT', st['kicker']))
    story.append(Paragraph(f'{student.first_name} {student.last_name}', st['title']))
    story.append(Paragraph(
        f'{student.branch.name if student.branch_id else "—"} &middot; Enrolled {student.enrollment_date:%d %B %Y}',
        st['subtitle']
    ))

    # Bio block — 2x3 label/value grid
    bio = [
        ['GENDER', student.get_gender_display() if student.gender else '—',
         'STATUS', (student.status or '').title()],
        ['DATE OF BIRTH', student.date_of_birth.strftime('%d %b %Y'),
         'EMAIL', (student.email or '—')[:30]],
        ['PHONE', student.phone or '—',
         'CAMPUS', student.branch.name if student.branch_id else '—'],
    ]
    bio_tbl = Table(bio, colWidths=[
        content_width * 0.18, content_width * 0.32,
        content_width * 0.18, content_width * 0.32,
    ])
    bio_tbl.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (2, 0), (2, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, -1), 'Times-Roman'),
        ('FONTNAME', (3, 0), (3, -1), 'Times-Roman'),
        ('FONTSIZE', (0, 0), (0, -1), 7),
        ('FONTSIZE', (2, 0), (2, -1), 7),
        ('FONTSIZE', (1, 0), (1, -1), 11),
        ('FONTSIZE', (3, 0), (3, -1), 11),
        ('TEXTCOLOR', (0, 0), (0, -1), MUTED),
        ('TEXTCOLOR', (2, 0), (2, -1), MUTED),
        ('TEXTCOLOR', (1, 0), (1, -1), INK),
        ('TEXTCOLOR', (3, 0), (3, -1), INK),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('LEFTPADDING', (0, 0), (-1, -1), 0),
        ('RIGHTPADDING', (0, 0), (-1, -1), 6),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('LINEBELOW', (0, 0), (-1, -2), 0.4, RULE),
    ]))
    story.append(bio_tbl)
    story.append(Spacer(1, 20))

    # Grades section
    story.append(Paragraph('SECTION I &middot; ACADEMIC RESULTS', st['kicker']))
    story.append(Paragraph('Subject Marks', ParagraphStyle(
        'sec_title', parent=st['title'], fontSize=15, leading=18, spaceAfter=10,
    )))

    grades = _fetch_grades_for_student(student)
    if grades:
        header = ['Subject', 'Marks', 'Max', 'Percent', 'Grade']
        rows = [header]
        total = Decimal('0')
        total_max = Decimal('0')
        for g in grades:
            marks = Decimal(g['marks'])
            max_m = Decimal(g['max_marks'])
            pct = (marks / max_m * 100) if max_m else Decimal('0')
            rows.append([
                g['subject'],
                f'{marks:g}',
                f'{max_m:g}',
                f'{pct:.1f}%',
                _letter_grade(pct),
            ])
            total += marks
            total_max += max_m
        overall_pct = (total / total_max * 100) if total_max else Decimal('0')
        rows.append(['TOTAL', f'{total:g}', f'{total_max:g}', f'{overall_pct:.1f}%', _letter_grade(overall_pct)])
    else:
        header = ['Subject', 'Marks', 'Max', 'Percent', 'Grade']
        rows = [header]
        # Sample placeholder row if no grades on file
        rows.append(['No grades recorded yet.', '', '', '', ''])
        overall_pct = None

    grades_tbl = Table(rows, colWidths=[
        content_width * 0.42, content_width * 0.14,
        content_width * 0.14, content_width * 0.16, content_width * 0.14,
    ])
    style_cmds = [
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 7.5),
        ('TEXTCOLOR', (0, 0), (-1, 0), MUTED),
        ('BACKGROUND', (0, 0), (-1, 0), PARCHMENT),
        ('LINEBELOW', (0, 0), (-1, 0), 1.2, INK),
        ('FONTNAME', (0, 1), (-1, -1), 'Times-Roman'),
        ('FONTSIZE', (0, 1), (-1, -1), 11),
        ('TEXTCOLOR', (0, 1), (-1, -1), INK),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ('RIGHTPADDING', (0, 0), (-1, -1), 8),
        ('TOPPADDING', (0, 0), (-1, -1), 8),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ('LINEBELOW', (0, 1), (-1, -2), 0.4, RULE),
        ('ALIGN', (1, 0), (-1, -1), 'RIGHT'),
        ('ALIGN', (0, 0), (0, -1), 'LEFT'),
    ]
    if grades:
        style_cmds += [
            ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
            ('BACKGROUND', (0, -1), (-1, -1), PARCHMENT),
            ('LINEABOVE', (0, -1), (-1, -1), 1.2, INK),
            ('TEXTCOLOR', (0, -1), (-1, -1), INK),
        ]
    grades_tbl.setStyle(TableStyle(style_cmds))
    story.append(grades_tbl)
    story.append(Spacer(1, 24))

    # Verdict
    story.append(BrassRule(content_width, color=RULE, thickness=0.6))
    story.append(Spacer(1, 12))

    verdict_text = (
        _verdict_text(overall_pct) if overall_pct is not None
        else 'Marks for this term have not yet been recorded. Please consult the class teacher.'
    )
    story.append(Paragraph('PRINCIPAL&rsquo;S REMARK', st['kicker']))
    story.append(Paragraph(verdict_text, ParagraphStyle(
        'verdict', parent=st['body'], fontName='Times-Italic', fontSize=12, leading=16,
    )))
    story.append(Spacer(1, 30))

    # Signatures
    sig_tbl = Table([
        ['__________________________', '', '__________________________'],
        ['CLASS TEACHER', '', 'PRINCIPAL'],
    ], colWidths=[content_width * 0.4, content_width * 0.2, content_width * 0.4])
    sig_tbl.setStyle(TableStyle([
        ('FONTNAME', (0, 1), (-1, 1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 1), (-1, 1), 7),
        ('TEXTCOLOR', (0, 1), (-1, 1), MUTED),
        ('ALIGN', (0, 0), (0, -1), 'LEFT'),
        ('ALIGN', (2, 0), (2, -1), 'RIGHT'),
        ('LEFTPADDING', (0, 0), (-1, -1), 0),
        ('RIGHTPADDING', (0, 0), (-1, -1), 0),
        ('TOPPADDING', (0, 0), (-1, -1), 2),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 2),
    ]))
    story.append(sig_tbl)

    def _footer(c, d):
        c.saveState()
        c.setFillColor(MUTED)
        c.setFont('Helvetica', 7)
        c.drawString(22 * mm, 10 * mm, f'EduFranchise  \u00b7  Generated {datetime.now():%d %b %Y, %H:%M}')
        c.drawRightString(A4[0] - 22 * mm, 10 * mm, f'Report Card  \u00b7  Page {d.page}')
        c.setStrokeColor(RULE)
        c.setLineWidth(0.3)
        c.line(22 * mm, 13 * mm, A4[0] - 22 * mm, 13 * mm)
        c.restoreState()

    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
    return buf.getvalue()


def _letter_grade(pct: Decimal) -> str:
    p = float(pct)
    if p >= 90: return 'A+'
    if p >= 80: return 'A'
    if p >= 70: return 'B+'
    if p >= 60: return 'B'
    if p >= 50: return 'C'
    if p >= 40: return 'D'
    return 'F'


def _verdict_text(pct: Decimal) -> str:
    p = float(pct)
    if p >= 85:
        return 'Exceptional term. Exemplary work across the board. Keep the standard you have set.'
    if p >= 70:
        return 'A strong showing. Consistent effort with room to push into the top band.'
    if p >= 55:
        return 'Steady progress. Focus on the weaker subjects to lift the overall mark.'
    if p >= 40:
        return 'Passed with concerns. A structured study plan for next term is recommended.'
    return 'Significant concerns. Please arrange a meeting with the class teacher at the earliest.'


def _fetch_grades_for_student(student):
    """Best-effort lookup of academic grades for a student. Uses academics.Grade
    which is keyed on auth.User — we match on username == student email stem."""
    try:
        from academics.models import Grade
        from django.contrib.auth.models import User
        candidate = None
        if student.email:
            candidate = User.objects.filter(email__iexact=student.email).first()
        if not candidate:
            candidate = User.objects.filter(
                first_name__iexact=student.first_name,
                last_name__iexact=student.last_name,
            ).first()
        if not candidate:
            return []
        return [
            {'subject': g.subject, 'marks': g.marks, 'max_marks': g.max_marks}
            for g in Grade.objects.filter(student=candidate).order_by('subject')
        ]
    except Exception:
        return []


# ------------------------------------------------------------
# ID Card (CR80: 85.6mm x 54mm, landscape)
# ------------------------------------------------------------
def render_id_card(student) -> bytes:
    buf = BytesIO()
    W, H = 85.6 * mm, 54 * mm
    c = canvas.Canvas(buf, pagesize=(W, H))
    c.setTitle(f'ID Card — {student}')

    # Background
    c.setFillColor(IVORY)
    c.rect(0, 0, W, H, stroke=0, fill=1)

    # Ink header stripe
    c.setFillColor(INK)
    c.rect(0, H - 14 * mm, W, 14 * mm, stroke=0, fill=1)

    # Brass rule under stripe
    c.setFillColor(BRASS)
    c.rect(0, H - 14.8 * mm, W, 0.8 * mm, stroke=0, fill=1)

    # Masthead text on stripe
    c.setFillColor(white)
    c.setFont('Times-BoldItalic', 13)
    c.drawString(4 * mm, H - 7 * mm, 'EduFranchise')
    c.setFont('Helvetica-Bold', 5.5)
    c.setFillColor(HexColor('#E7D9B6'))
    c.drawString(4 * mm, H - 11 * mm, 'OFFICIAL STUDENT IDENTIFICATION')

    # Student name (serif) bottom half
    c.setFillColor(INK)
    c.setFont('Times-Bold', 13)
    full_name = f'{student.first_name} {student.last_name}'
    if len(full_name) > 28:
        full_name = full_name[:26] + '\u2026'
    c.drawString(4 * mm, H - 21 * mm, full_name)

    # Separator hairline
    c.setStrokeColor(RULE)
    c.setLineWidth(0.4)
    c.line(4 * mm, H - 23.5 * mm, W - 4 * mm, H - 23.5 * mm)

    # Label/value rows
    def lv(y, label, value):
        c.setFillColor(MUTED)
        c.setFont('Helvetica-Bold', 5.5)
        c.drawString(4 * mm, y, label)
        c.setFillColor(INK)
        c.setFont('Times-Roman', 8)
        c.drawString(4 * mm, y - 3.2 * mm, str(value)[:32])

    lv(H - 28 * mm, 'STUDENT ID', f'EF-{student.pk:06d}')
    lv(H - 35 * mm, 'CAMPUS', student.branch.name if student.branch_id else '—')
    lv(H - 42 * mm, 'VALID THRU', f'{datetime.now().year + 1} academic year')

    # Bottom brass signature bar
    c.setFillColor(BRASS)
    c.rect(0, 0, W, 3.2 * mm, stroke=0, fill=1)
    c.setFillColor(white)
    c.setFont('Helvetica-Bold', 5)
    c.drawString(4 * mm, 1 * mm, 'EDUFRANCHISE  \u00b7  EST. 2026')
    c.drawRightString(W - 4 * mm, 1 * mm, f'ISSUED {datetime.now():%b %Y}')

    c.showPage()
    c.save()
    return buf.getvalue()


# ------------------------------------------------------------
# Fee Receipt
# ------------------------------------------------------------
def render_fee_receipt(payment) -> bytes:
    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=A4,
        leftMargin=22 * mm, rightMargin=22 * mm,
        topMargin=22 * mm, bottomMargin=20 * mm,
        title=f'Fee Receipt — {payment.reference_id or payment.pk}',
        author='EduFranchise',
    )
    st = _styles()
    content_width = A4[0] - 44 * mm
    story = []

    # Masthead row with receipt number on the right
    masthead_tbl = Table([[
        Paragraph('EduFranchise', st['masthead']),
        Paragraph(
            f'<font name="Helvetica-Bold" size="7" color="#6B6556">RECEIPT NO.</font><br/>'
            f'<font name="Times-Bold" size="13" color="#0B1D3A">{getattr(payment, "receipt_number", None) or f"RCP-{payment.pk:06d}"}</font>',
            st['body']
        ),
    ]], colWidths=[content_width * 0.6, content_width * 0.4])
    masthead_tbl.setStyle(TableStyle([
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('ALIGN', (1, 0), (1, 0), 'RIGHT'),
        ('LEFTPADDING', (0, 0), (-1, -1), 0),
        ('RIGHTPADDING', (0, 0), (-1, -1), 0),
    ]))
    story.append(masthead_tbl)
    story.append(Paragraph('SCHOOL NETWORK &middot; EST. 2026', st['masthead_sub']))
    story.append(Spacer(1, 6))
    story.append(BrassRule(content_width, color=BRASS, thickness=1.5))
    story.append(Spacer(1, 20))

    # Title
    story.append(Paragraph('OFFICIAL FEE RECEIPT', st['kicker']))
    story.append(Paragraph('Payment Acknowledgement', st['title']))
    story.append(Paragraph(
        f'Issued {datetime.now():%d %B %Y}',
        st['subtitle']
    ))

    student = payment.student
    # Details block
    details = [
        ['RECEIVED FROM', f'{student.first_name} {student.last_name}'],
        ['CAMPUS', student.branch.name if student.branch_id else '—'],
        ['FEE TYPE', payment.fee_type or '—'],
        ['PAYMENT METHOD', getattr(payment, 'payment_method', None) or 'CASH'],
        ['REFERENCE', payment.reference_id or '—'],
        ['DATE PAID', payment.date_paid.strftime('%d %B %Y') if payment.date_paid else '—'],
        ['STATUS', (payment.status or '').upper()],
    ]
    det_tbl = Table(details, colWidths=[content_width * 0.28, content_width * 0.72])
    det_tbl.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (0, -1), 7.5),
        ('TEXTCOLOR', (0, 0), (0, -1), MUTED),
        ('FONTNAME', (1, 0), (1, -1), 'Times-Roman'),
        ('FONTSIZE', (1, 0), (1, -1), 11),
        ('TEXTCOLOR', (1, 0), (1, -1), INK),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('LEFTPADDING', (0, 0), (-1, -1), 0),
        ('TOPPADDING', (0, 0), (-1, -1), 9),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 9),
        ('LINEBELOW', (0, 0), (-1, -2), 0.4, RULE),
    ]))
    story.append(det_tbl)
    story.append(Spacer(1, 28))

    # Amount block (ink card)
    amount_tbl = Table([[
        Paragraph('<font name="Helvetica-Bold" size="7" color="#E7D9B6">AMOUNT PAID</font><br/>'
                  f'<font name="Times-Italic" size="10" color="#CFC9BA">{_amount_in_words(payment.amount)}</font>',
                  st['body']),
        Paragraph(f'<font name="Times-Bold" size="26" color="#FFFFFF">&#8377;{payment.amount:,.2f}</font>', st['body']),
    ]], colWidths=[content_width * 0.55, content_width * 0.45])
    amount_tbl.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), INK),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('ALIGN', (1, 0), (1, 0), 'RIGHT'),
        ('LEFTPADDING', (0, 0), (-1, -1), 18),
        ('RIGHTPADDING', (0, 0), (-1, -1), 18),
        ('TOPPADDING', (0, 0), (-1, -1), 18),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 18),
        ('LINEBELOW', (0, 0), (-1, -1), 2, BRASS),
    ]))
    story.append(amount_tbl)
    story.append(Spacer(1, 34))

    # Signature
    sig_tbl = Table([
        ['', '__________________________'],
        ['', 'AUTHORISED SIGNATORY'],
    ], colWidths=[content_width * 0.6, content_width * 0.4])
    sig_tbl.setStyle(TableStyle([
        ('FONTNAME', (1, 1), (1, 1), 'Helvetica-Bold'),
        ('FONTSIZE', (1, 1), (1, 1), 7),
        ('TEXTCOLOR', (1, 1), (1, 1), MUTED),
        ('ALIGN', (1, 0), (1, 1), 'RIGHT'),
        ('LEFTPADDING', (0, 0), (-1, -1), 0),
        ('RIGHTPADDING', (0, 0), (-1, -1), 0),
    ]))
    story.append(sig_tbl)

    def _footer(c, d):
        c.saveState()
        c.setFillColor(MUTED)
        c.setFont('Helvetica', 7)
        c.drawString(22 * mm, 10 * mm, 'This receipt is computer generated and does not require a physical seal.')
        c.drawRightString(A4[0] - 22 * mm, 10 * mm, f'EduFranchise  \u00b7  Page {d.page}')
        c.setStrokeColor(RULE)
        c.setLineWidth(0.3)
        c.line(22 * mm, 13 * mm, A4[0] - 22 * mm, 13 * mm)
        c.restoreState()

    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
    return buf.getvalue()


def _amount_in_words(amount) -> str:
    """Very compact Indian-style amount-in-words. Handles up to crores."""
    try:
        n = int(Decimal(amount))
    except Exception:
        return 'Rupees —'
    if n == 0:
        return 'Rupees zero only'

    ones = ['', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine',
            'ten', 'eleven', 'twelve', 'thirteen', 'fourteen', 'fifteen',
            'sixteen', 'seventeen', 'eighteen', 'nineteen']
    tens = ['', '', 'twenty', 'thirty', 'forty', 'fifty', 'sixty', 'seventy', 'eighty', 'ninety']

    def two(n):
        if n < 20: return ones[n]
        return tens[n // 10] + ('' if n % 10 == 0 else ' ' + ones[n % 10])

    def three(n):
        parts = []
        if n >= 100:
            parts.append(ones[n // 100] + ' hundred')
            n %= 100
        if n:
            parts.append(two(n))
        return ' '.join(parts)

    crore = n // 10000000
    n %= 10000000
    lakh = n // 100000
    n %= 100000
    thousand = n // 1000
    n %= 1000
    rest = n

    segments = []
    if crore:
        segments.append(three(crore) + ' crore')
    if lakh:
        segments.append(three(lakh) + ' lakh')
    if thousand:
        segments.append(three(thousand) + ' thousand')
    if rest:
        segments.append(three(rest))

    words = ' '.join(segments).strip() or 'zero'
    return 'Rupees ' + words + ' only'
