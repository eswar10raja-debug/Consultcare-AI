# services/pdf_service.py
# Generate prescription PDF using ReportLab

import io
from datetime import datetime
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Table, TableStyle, Spacer, HRFlowable
from reportlab.lib.enums import TA_CENTER


def generate_prescription_pdf(prescription_data):
    """
    Generate a professional prescription PDF.
    Returns bytes buffer.
    """
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=20*mm,
        leftMargin=20*mm,
        topMargin=15*mm,
        bottomMargin=15*mm
    )

    # Color palette
    TEAL = colors.HexColor('#0891b2')
    DARK = colors.HexColor('#0f172a')
    LIGHT_BG = colors.HexColor('#f0f9ff')
    GRAY = colors.HexColor('#64748b')
    WHITE = colors.white

    styles = getSampleStyleSheet()

    # Custom styles
    title_style = ParagraphStyle(
        'Title', parent=styles['Normal'],
        fontSize=22, fontName='Helvetica-Bold',
        textColor=WHITE, alignment=TA_CENTER, spaceAfter=2
    )
    subtitle_style = ParagraphStyle(
        'Subtitle', parent=styles['Normal'],
        fontSize=10, fontName='Helvetica',
        textColor=colors.HexColor('#bae6fd'), alignment=TA_CENTER
    )
    label_style = ParagraphStyle(
        'Label', parent=styles['Normal'],
        fontSize=9, fontName='Helvetica-Bold',
        textColor=GRAY
    )
    value_style = ParagraphStyle(
        'Value', parent=styles['Normal'],
        fontSize=10, fontName='Helvetica',
        textColor=DARK
    )
    section_header = ParagraphStyle(
        'SectionHeader', parent=styles['Normal'],
        fontSize=12, fontName='Helvetica-Bold',
        textColor=TEAL, spaceBefore=8, spaceAfter=4
    )
    normal_style = ParagraphStyle(
        'Normal2', parent=styles['Normal'],
        fontSize=10, fontName='Helvetica',
        textColor=DARK
    )
    footer_style = ParagraphStyle(
        'Footer', parent=styles['Normal'],
        fontSize=8, fontName='Helvetica-Oblique',
        textColor=GRAY, alignment=TA_CENTER
    )

    story = []

    # ── HEADER BANNER ──────────────────────────────────────
    header_data = [[
        Paragraph("ConsultCare Medical Center", title_style),
    ]]
    sub_data = [[
        Paragraph("Digital Prescription | Comprehensive Healthcare Platform", subtitle_style)
    ]]

    header_table = Table(header_data, colWidths=[170*mm])
    header_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), TEAL),
        ('PADDING', (0, 0), (-1, -1), 12),
        ('ROUNDEDCORNERS', [8]),
    ]))
    story.append(header_table)

    sub_table = Table(sub_data, colWidths=[170*mm])
    sub_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#0e7490')),
        ('PADDING', (0, 0), (-1, -1), 6),
    ]))
    story.append(sub_table)
    story.append(Spacer(1, 8*mm))

    # ── PRESCRIPTION INFO ───────────────────────────────────
    rx_date = prescription_data.get('date', datetime.now().strftime('%d %B %Y'))
    if hasattr(rx_date, 'strftime'):
        rx_date = rx_date.strftime('%d %B %Y')

    info_data = [
        [
            Paragraph("PRESCRIPTION NO:", label_style),
            Paragraph(prescription_data.get('prescription_id', 'RX-2024-001'), value_style),
            Paragraph("DATE:", label_style),
            Paragraph(str(rx_date), value_style)
        ]
    ]
    info_table = Table(info_data, colWidths=[35*mm, 55*mm, 20*mm, 60*mm])
    info_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), LIGHT_BG),
        ('PADDING', (0, 0), (-1, -1), 8),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#bae6fd')),
    ]))
    story.append(info_table)
    story.append(Spacer(1, 6*mm))

    # ── PATIENT & DOCTOR INFO ───────────────────────────────
    story.append(Paragraph("Patient & Doctor Information", section_header))

    pd_data = [
        [
            Paragraph("Patient Name", label_style),
            Paragraph(prescription_data.get('patient_name', 'N/A'), value_style),
            Paragraph("Doctor Name", label_style),
            Paragraph(f"Dr. {prescription_data.get('doctor_name', 'N/A')}", value_style)
        ],
        [
            Paragraph("Patient ID", label_style),
            Paragraph(prescription_data.get('patient_id', 'N/A'), value_style),
            Paragraph("Diagnosis", label_style),
            Paragraph(prescription_data.get('disease', 'N/A'), value_style)
        ]
    ]
    pd_table = Table(pd_data, colWidths=[35*mm, 55*mm, 30*mm, 50*mm])
    pd_table.setStyle(TableStyle([
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
        ('PADDING', (0, 0), (-1, -1), 8),
        ('ROWBACKGROUNDS', (0, 0), (-1, -1), [WHITE, LIGHT_BG]),
    ]))
    story.append(pd_table)
    story.append(Spacer(1, 6*mm))

    # ── SYMPTOMS ─────────────────────────────────────────────
    symptoms = prescription_data.get('symptoms', [])
    if symptoms:
        story.append(Paragraph("Presenting Symptoms", section_header))
        symptom_text = " • ".join([s.replace('_', ' ').title() for s in symptoms])
        story.append(Paragraph(f"• {symptom_text}", normal_style))
        story.append(Spacer(1, 4*mm))

    # ── MEDICINES TABLE ───────────────────────────────────────
    story.append(Paragraph("Prescribed Medicines", section_header))

    med_header = [
        Paragraph("Medicine Name", ParagraphStyle('MH', parent=styles['Normal'],
            fontSize=10, fontName='Helvetica-Bold', textColor=WHITE)),
        Paragraph("Dosage", ParagraphStyle('MH', parent=styles['Normal'],
            fontSize=10, fontName='Helvetica-Bold', textColor=WHITE)),
        Paragraph("Duration", ParagraphStyle('MH', parent=styles['Normal'],
            fontSize=10, fontName='Helvetica-Bold', textColor=WHITE)),
        Paragraph("Instructions", ParagraphStyle('MH', parent=styles['Normal'],
            fontSize=10, fontName='Helvetica-Bold', textColor=WHITE)),
    ]

    med_rows = [med_header]
    medicines = prescription_data.get('medicines', [])
    for i, med in enumerate(medicines):
        row_bg = WHITE if i % 2 == 0 else LIGHT_BG
        med_rows.append([
            Paragraph(med.get('name', ''), normal_style),
            Paragraph(med.get('dosage', ''), normal_style),
            Paragraph(med.get('duration', ''), normal_style),
            Paragraph(med.get('instructions', ''), normal_style),
        ])

    med_table = Table(med_rows, colWidths=[60*mm, 35*mm, 35*mm, 40*mm])
    med_style = [
        ('BACKGROUND', (0, 0), (-1, 0), TEAL),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
        ('PADDING', (0, 0), (-1, -1), 8),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
    ]
    for i in range(1, len(med_rows)):
        if i % 2 == 0:
            med_style.append(('BACKGROUND', (0, i), (-1, i), LIGHT_BG))
    med_table.setStyle(TableStyle(med_style))
    story.append(med_table)
    story.append(Spacer(1, 6*mm))

    # ── GENERAL INSTRUCTIONS ─────────────────────────────────
    instructions = prescription_data.get('general_instructions', '')
    if instructions:
        story.append(Paragraph("General Instructions", section_header))
        story.append(Paragraph(instructions, normal_style))
        story.append(Spacer(1, 8*mm))

    # ── SIGNATURE & FOOTER ────────────────────────────────────
    story.append(HRFlowable(width="100%", thickness=1, color=TEAL))
    story.append(Spacer(1, 4*mm))

    sig_data = [[
        Paragraph("Patient's Signature", label_style),
        Paragraph("", label_style),
        Paragraph("Doctor's Signature", label_style)
    ]]
    sig_table = Table(sig_data, colWidths=[60*mm, 50*mm, 60*mm])
    sig_table.setStyle(TableStyle([('PADDING', (0, 0), (-1, -1), 8)]))
    story.append(sig_table)

    story.append(Spacer(1, 12*mm))

    footer_data = [[
        Paragraph("____________________", label_style),
        Paragraph("", label_style),
        Paragraph("____________________", label_style)
    ]]
    footer_table = Table(footer_data, colWidths=[60*mm, 50*mm, 60*mm])
    story.append(footer_table)

    story.append(Spacer(1, 6*mm))
    story.append(Paragraph(
        "This prescription is digitally generated by ConsultCare Platform. "
        "Valid only when signed by the consulting doctor. "
        "For emergencies, please contact your nearest hospital.",
        footer_style
    ))

    doc.build(story)
    buffer.seek(0)
    return buffer
