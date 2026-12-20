"""
Transcript Generation Engine for Student Transcript Generation Software.

This module provides the transcript generation workflow using ReportLab for PDF generation.
"""

import os
import tempfile
import uuid
from datetime import datetime
from functools import partial
from xml.sax.saxutils import escape as _xml_escape

from django.core.files.base import ContentFile
from django.utils import timezone
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.platypus import (
    SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, KeepTogether, HRFlowable,
)
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas as rl_canvas

from accounts.models import Account
from students.models import StudentProfile
from academics.models import AcademicSession, Semester
from transcripts.models import TranscriptRequest, TranscriptTemplate, TranscriptIssuance, TranscriptVerification
from core.models import InstitutionInfo, InstitutionBranding, SystemSettings


def _esc(value):
    """Escape a value for safe use inside a ReportLab Paragraph and return a string."""
    if value is None:
        return ''
    return _xml_escape(str(value))


def _hex(value, fallback='#0b1220'):
    """Return a ReportLab colour from a hex string, falling back gracefully."""
    try:
        return colors.HexColor(value)
    except Exception:
        return colors.HexColor(fallback)


class _NumberedCanvas(rl_canvas.Canvas):
    """Canvas that renders a consistent page footer with 'Page X of Y'."""

    def __init__(self, *args, footer_left='', **kwargs):
        self._footer_left = footer_left
        self._saved_page_states = []
        super().__init__(*args, **kwargs)

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self._draw_footer(total)
            super().showPage()
        super().save()

    def _draw_footer(self, total):
        width, _ = A4
        self.saveState()
        self.setStrokeColor(colors.HexColor('#dfe5ee'))
        self.setLineWidth(0.6)
        self.line(18 * mm, 15 * mm, width - 18 * mm, 15 * mm)
        self.setFont('Helvetica', 6.8)
        self.setFillColor(colors.HexColor('#7a8494'))
        self.drawString(18 * mm, 10.5 * mm, self._footer_left)
        self.drawRightString(
            width - 18 * mm, 10.5 * mm,
            f'Page {self.getPageNumber()} of {total}',
        )
        self.restoreState()


class TranscriptGenerationError(Exception):
    """Custom exception for transcript generation errors."""
    pass


class TranscriptEngine:
    """Main transcript generation engine using ReportLab for PDF generation."""
    
    DEFAULT_BRANDING = {
        'primary_color': '#0b1220',
        'secondary_color': '#1b2944',
        'accent_color': '#c9a24b',
        'font_family': 'Helvetica',
    }
    
    # Pre-defined styles using ReportLab built-in fonts
    title_style = ParagraphStyle(
        'CustomTitle',
        fontName='Helvetica',
        fontSize=18,
        textColor='#2c3e50',
        alignment=1,  # Center
        spaceAfter=20,
    )
    
    subtitle_style = ParagraphStyle(
        'Subtitle',
        fontName='Helvetica-Bold',
        fontSize=11,
        textColor='#2c3e50',
        alignment=1,  # Center
        spaceAfter=12,
    )
    
    section_style = ParagraphStyle(
        'SectionLabel',
        fontName='Helvetica-Bold',
        fontSize=10,
        textColor='#2c3e50',
        spaceAfter=6,
        fontWeight='bold',
    )
    
    normal_style = ParagraphStyle(
        'Normal',
        fontName='Helvetica',
        fontSize=9,
        leading=12,
        textColor=colors.black,
    )
    
    @staticmethod
    def generate_transcript_reference():
        """Generate a unique transcript reference number."""
        return f"TR-{uuid.uuid4().hex[:8].upper()}"
    
    @staticmethod
    def get_branding():
        """Return the institution branding, falling back to the default palette."""
        branding = InstitutionBranding.objects.first()
        if branding is None:
            return dict(TranscriptEngine.DEFAULT_BRANDING)
        return {
            'primary_color': branding.primary_color or TranscriptEngine.DEFAULT_BRANDING['primary_color'],
            'secondary_color': branding.secondary_color or TranscriptEngine.DEFAULT_BRANDING['secondary_color'],
            'accent_color': branding.accent_color or TranscriptEngine.DEFAULT_BRANDING['accent_color'],
            'font_family': branding.font_family or TranscriptEngine.DEFAULT_BRANDING['font_family'],
        }

    @staticmethod
    def _classify_cgpa(cgpa):
        """Map a 5.0-scale CGPA to a degree classification."""
        try:
            value = float(cgpa)
        except (TypeError, ValueError):
            return '—'
        if value >= 4.5:
            return 'First Class'
        if value >= 3.5:
            return 'Second Class Upper'
        if value >= 2.4:
            return 'Second Class Lower'
        if value >= 1.5:
            return 'Third Class'
        if value > 0:
            return 'Pass'
        return '—'
    
    @staticmethod
    def prepare_transcript_data(transcript_request):
        """
        Prepare all data needed for transcript generation.

        Student academic identity (faculty, department, programme, level,
        session) is resolved from the profile where present, and otherwise
        derived from the courses the student has registered for. This keeps the
        transcript complete even when a profile has not been fully linked.
        """
        from enrollments.models import Enrollment
        from results.models import Result

        request = transcript_request
        student = request.student
        profile = getattr(student, 'student_profile', None)

        enrollment_list = list(
            Enrollment.objects.filter(student=student)
            .exclude(enrollment_status='dropped')
            .select_related(
                'course', 'course__department', 'course__department__faculty',
                'course__programme', 'course__academic_level',
                'academic_session', 'semester',
            )
            .order_by('academic_session__start_date', 'semester__ordinal', 'course__course_code')
        )

        academic_records = []
        semesters_data = {}

        for enrollment in enrollment_list:
            course = enrollment.course
            if course is None:
                continue

            # Results are recorded per course offering; match on the same term.
            result = (
                Result.objects
                .filter(
                    course=course,
                    academic_session=enrollment.academic_session,
                    semester=enrollment.semester,
                )
                .order_by('-id')
                .first()
            )

            grade = enrollment.grade or (result.grade if result else '') or ''
            grade_point = enrollment.grade_point
            if grade_point is None and result is not None:
                grade_point = result.grade_point

            score = result.total_score if result is not None else None

            if result is None and not grade:
                continue

            if not grade and score is not None:
                grade = TranscriptEngine._get_grade_from_score(float(score))
            if grade_point is None:
                if score is not None:
                    grade_point = TranscriptEngine._get_grade_point(float(score))
                else:
                    grade_point = 0.0
            grade_point = float(grade_point)

            credit_units = enrollment.credit_units or course.credit_units or 0

            record = {
                'course': course,
                'course_code': course.course_code,
                'course_title': course.course_title,
                'credit_units': credit_units,
                'score': score,
                'grade': grade,
                'grade_point': grade_point,
            }
            academic_records.append(record)

            session_name = enrollment.academic_session.name if enrollment.academic_session else 'Session'
            semester_name = enrollment.semester.name if enrollment.semester else 'Semester'
            semester_key = f"{session_name} - {semester_name}"

            group = semesters_data.get(semester_key)
            if group is None:
                group = semesters_data[semester_key] = {
                    'session': enrollment.academic_session,
                    'semester': enrollment.semester,
                    'records': [],
                    'total_credits': 0,
                    'earned_credits': 0,
                    'gpa_points': 0.0,
                    'semester_gpa': 0.0,
                }
            group['records'].append(record)
            group['total_credits'] += credit_units
            if grade_point > 0:
                group['earned_credits'] += credit_units
                group['gpa_points'] += grade_point * credit_units

        # Semester GPAs and CGPA.
        semester_gpas = {}
        cumulative_gp_points = 0.0
        cumulative_credits = 0
        for semester_key, group in semesters_data.items():
            if group['total_credits'] > 0:
                group['semester_gpa'] = round(group['gpa_points'] / group['total_credits'], 2)
                semester_gpas[semester_key] = group['semester_gpa']
                cumulative_gp_points += group['gpa_points']
                cumulative_credits += group['total_credits']

        cumulative_cgpa = (
            round(cumulative_gp_points / cumulative_credits, 2)
            if cumulative_credits else 0.0
        )

        # Resolve academic identity, deriving from the student's courses when
        # the profile links are empty.
        derived_department = derived_faculty = derived_programme = None
        derived_level = derived_session = derived_semester = None
        for enrollment in enrollment_list:
            course = enrollment.course
            if course is None:
                continue
            if derived_department is None and course.department is not None:
                derived_department = course.department
                derived_faculty = course.department.faculty
            if derived_programme is None and course.programme is not None:
                derived_programme = course.programme
            if derived_level is None and course.academic_level is not None:
                derived_level = course.academic_level
            if derived_session is None and enrollment.academic_session is not None:
                derived_session = enrollment.academic_session
            if derived_semester is None and enrollment.semester is not None:
                derived_semester = enrollment.semester

        faculty = (getattr(profile, 'faculty', None) if profile else None) or derived_faculty
        department = (getattr(profile, 'department', None) if profile else None) or derived_department
        programme = (getattr(profile, 'programme', None) if profile else None) or derived_programme
        academic_level = (getattr(profile, 'academic_level', None) if profile else None) or derived_level
        academic_session = (getattr(profile, 'current_academic_session', None) if profile else None) or derived_session
        current_semester = (getattr(profile, 'current_semester', None) if profile else None) or derived_semester

        matriculation_number = (
            (profile.matriculation_number if profile and profile.matriculation_number else None)
            or student.matriculation_number
            or '—'
        )

        # Make the resolved links visible to the HTML preview without persisting.
        if profile is not None:
            if not profile.faculty_id:
                profile.faculty = faculty
            if not profile.department_id:
                profile.department = department
            if not profile.programme_id:
                profile.programme = programme
            if not profile.academic_level_id:
                profile.academic_level = academic_level
            if not profile.current_academic_session_id:
                profile.current_academic_session = academic_session
            if not profile.current_semester_id:
                profile.current_semester = current_semester

        institution = InstitutionInfo.objects.first()
        branding = TranscriptEngine.get_branding()

        reference_number = (
            transcript_request.transcript_reference
            or TranscriptEngine.generate_transcript_reference()
        )

        return {
            'institution': institution,
            'branding': branding,
            'student': student,
            'profile': profile,
            'academic_records': academic_records,
            'semesters_data': semesters_data,
            'semester_gpas': semester_gpas,
            'cumulative_cgpa': cumulative_cgpa,
            'classification': TranscriptEngine._classify_cgpa(cumulative_cgpa),
            'total_credits_registered': cumulative_credits,
            'total_credits_earned': sum(s['earned_credits'] for s in semesters_data.values()),
            'transcript': request,
            'reference_number': reference_number,
            'matriculation_number': matriculation_number,
            'faculty': faculty,
            'department': department,
            'programme': programme,
            'academic_level': academic_level,
            'academic_session': academic_session,
            'current_semester': current_semester,
            'admission_year': getattr(profile, 'admission_year', None),
            'graduation_year': getattr(profile, 'graduation_year', None),
            'student_status': (
                profile.get_student_status_display() if profile else 'Active'
            ),
        }
    
    @staticmethod
    def _get_grade_from_score(score):
        """Convert score to grade letter."""
        if score >= 70:
            return 'A'
        elif score >= 60:
            return 'B'
        elif score >= 50:
            return 'C'
        elif score >= 45:
            return 'D'
        elif score >= 40:
            return 'E'
        else:
            return 'F'
    
    @staticmethod
    def _get_grade_point(score):
        """Convert score to grade point."""
        if score >= 70:
            return 5.0
        elif score >= 60:
            return 4.0
        elif score >= 50:
            return 3.0
        elif score >= 45:
            return 2.0
        elif score >= 40:
            return 1.0
        else:
            return 0.0
    
    @staticmethod
    def generate_pdf(transcript_request, template_data=None):
        """
        Generate a modern, styled PDF transcript using ReportLab.

        Args:
            transcript_request: TranscriptRequest instance
            template_data: dict with template data, or None to generate

        Returns:
            dict with generation status and PDF file path
        """
        try:
            if template_data is None:
                template_data = TranscriptEngine.prepare_transcript_data(transcript_request)

            branding = template_data.get('branding') or TranscriptEngine.get_branding()
            primary = _hex(branding.get('primary_color'), '#0b1220')
            accent = _hex(branding.get('accent_color'), '#c9a24b')

            ink = colors.HexColor('#0b1220')
            body_text = colors.HexColor('#33415c')
            muted = colors.HexColor('#6b7480')
            line = colors.HexColor('#e2e8f0')
            soft = colors.HexColor('#f5f7fb')
            soft_row = colors.HexColor('#f7f9fc')
            th_bg = colors.HexColor('#eef2f8')

            reference_plain = str(template_data.get('reference_number', '') or '')
            reference = _esc(reference_plain)
            verification_code = f'VER-{reference_plain}'
            institution = template_data.get('institution')
            institution_name = (institution.name if institution else 'Academic Institution') or 'Academic Institution'
            institution_address = (institution.address if institution and institution.address else '')
            contact_parts = []
            if institution:
                if institution.email:
                    contact_parts.append(institution.email)
                if institution.phone:
                    contact_parts.append(institution.phone)
                if institution.website:
                    contact_parts.append(institution.website)
            contact_line = '  ·  '.join(contact_parts)

            student = template_data['student']
            student_name = student.get_full_name() or student.email
            matric = template_data.get('matriculation_number') or '—'
            faculty = template_data.get('faculty')
            department = template_data.get('department')
            programme = template_data.get('programme')
            level = template_data.get('academic_level')
            academic_session = template_data.get('academic_session')
            admission_year = template_data.get('admission_year')
            graduation_year = template_data.get('graduation_year')
            student_status = template_data.get('student_status') or 'Active'

            def name_of(obj):
                return obj.name if obj is not None else '—'

            def safe(value, default='—'):
                return default if value in (None, '') else str(value)

            def fmt_score(value):
                if value is None:
                    return '—'
                try:
                    num = float(value)
                except (TypeError, ValueError):
                    return _esc(value)
                return str(int(num)) if num == int(num) else f'{num:.1f}'

            def fmt_gp(value):
                try:
                    return f'{float(value):.2f}'
                except (TypeError, ValueError):
                    return '—'

            page_w, page_h = A4
            margin = 18 * mm
            content_w = page_w - (2 * margin)
            band_h = 20 * mm

            # Typography -------------------------------------------------
            st_kicker = ParagraphStyle('kicker', fontName='Helvetica-Bold', fontSize=7,
                                       textColor=muted, alignment=TA_CENTER, leading=10, spaceBefore=1)
            st_name = ParagraphStyle('name', fontName='Helvetica-Bold', fontSize=19,
                                     textColor=primary, alignment=TA_CENTER, leading=23,
                                     spaceBefore=3, spaceAfter=1)
            st_sub = ParagraphStyle('subline', fontName='Helvetica', fontSize=8,
                                    textColor=muted, alignment=TA_CENTER, leading=11)
            st_label = ParagraphStyle('label', fontName='Helvetica-Bold', fontSize=6.4,
                                      textColor=muted, leading=8, spaceAfter=1)
            st_value = ParagraphStyle('value', fontName='Helvetica-Bold', fontSize=8.6,
                                      textColor=ink, leading=11)
            st_section = ParagraphStyle('section', fontName='Helvetica-Bold', fontSize=8.4,
                                        textColor=primary, leading=11)
            st_sem = ParagraphStyle('sem', fontName='Helvetica-Bold', fontSize=8.6,
                                    textColor=colors.white, leading=11)
            st_th = ParagraphStyle('th', fontName='Helvetica-Bold', fontSize=6.6,
                                   textColor=colors.HexColor('#42506b'), leading=8)
            st_cell = ParagraphStyle('cell', fontName='Helvetica', fontSize=7.7,
                                     textColor=body_text, leading=9.6)
            st_cell_code = ParagraphStyle('cellcode', fontName='Helvetica-Bold', fontSize=7.7,
                                          textColor=ink, leading=9.6)
            st_cell_grade = ParagraphStyle('cellgrade', fontName='Helvetica-Bold', fontSize=8,
                                           textColor=ink, alignment=TA_CENTER, leading=10)
            st_cell_num = ParagraphStyle('cellnum', fontName='Helvetica', fontSize=7.7,
                                         textColor=body_text, alignment=TA_CENTER, leading=9.6)
            st_gpa_lbl = ParagraphStyle('gpalbl', fontName='Helvetica-Bold', fontSize=7.7,
                                        textColor=ink, alignment=TA_RIGHT, leading=10)
            st_gpa_val = ParagraphStyle('gpaval', fontName='Helvetica-Bold', fontSize=8.4,
                                        textColor=primary, alignment=TA_CENTER, leading=10)
            st_stat_lbl = ParagraphStyle('statlbl', fontName='Helvetica', fontSize=6.3,
                                         textColor=muted, alignment=TA_CENTER, leading=8)
            st_body = ParagraphStyle('body', fontName='Helvetica', fontSize=7.8,
                                     textColor=body_text, leading=10.6)
            st_small = ParagraphStyle('small', fontName='Helvetica', fontSize=6.8,
                                      textColor=muted, leading=9)
            st_small_right = ParagraphStyle('smallright', parent=st_small, alignment=TA_RIGHT)
            st_note = ParagraphStyle('note', fontName='Helvetica-Oblique', fontSize=6.4,
                                     textColor=muted, alignment=TA_CENTER, leading=9)

            def section_bar(text):
                bar = Table([[Paragraph(_esc(text).upper(), st_section)]], colWidths=[content_w])
                bar.setStyle(TableStyle([
                    ('BACKGROUND', (0, 0), (-1, -1), soft),
                    ('LINEBEFORE', (0, 0), (0, -1), 2.4, accent),
                    ('LEFTPADDING', (0, 0), (-1, -1), 9),
                    ('TOPPADDING', (0, 0), (-1, -1), 5.5),
                    ('BOTTOMPADDING', (0, 0), (-1, -1), 5.5),
                    ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                ]))
                return bar

            def info_row(l1, v1, l2, v2):
                return [
                    Paragraph(_esc(l1).upper(), st_label), Paragraph(_esc(v1), st_value),
                    Paragraph(_esc(l2).upper(), st_label), Paragraph(_esc(v2), st_value),
                ]

            # Page header painted on every page -------------------------
            def draw_header(canv, doc):
                canv.saveState()
                canv.setFillColor(primary)
                canv.rect(0, page_h - band_h, page_w, band_h, stroke=0, fill=1)
                canv.setFillColor(accent)
                canv.rect(0, page_h - band_h, page_w, 1.6 * mm, stroke=0, fill=1)

                text_x = 18 * mm
                logo = getattr(institution, 'logo', None) if institution else None
                if logo:
                    try:
                        logo_path = logo.path
                        if os.path.exists(logo_path):
                            size = band_h - (6 * mm)
                            canv.drawImage(
                                logo_path, 16 * mm, page_h - band_h + 3 * mm,
                                width=size, height=size,
                                preserveAspectRatio=True, mask='auto',
                            )
                            text_x = 16 * mm + size + 4 * mm
                    except Exception:
                        pass

                canv.setFillColor(colors.white)
                canv.setFont('Helvetica-Bold', 14)
                canv.drawString(text_x, page_h - 10.5 * mm, institution_name[:64])
                canv.setFont('Helvetica', 6.8)
                canv.setFillColor(colors.HexColor('#c9d2e0'))
                sub = institution_address or contact_line or 'Official academic record'
                canv.drawString(text_x, page_h - 15.5 * mm, sub[:90])

                canv.setFont('Helvetica-Bold', 7)
                canv.setFillColor(accent)
                canv.drawRightString(page_w - 18 * mm, page_h - 8.5 * mm, 'OFFICIAL TRANSCRIPT')
                canv.setFont('Helvetica', 7)
                canv.setFillColor(colors.HexColor('#c9d2e0'))
                canv.drawRightString(page_w - 18 * mm, page_h - 13 * mm, 'Reference')
                canv.setFont('Helvetica-Bold', 8)
                canv.setFillColor(colors.white)
                canv.drawRightString(page_w - 18 * mm, page_h - 17 * mm, reference_plain)
                canv.restoreState()

            pdf_path = os.path.join(
                tempfile.gettempdir(),
                f"transcript_{transcript_request.transcript_reference or 'unknown'}_{uuid.uuid4().hex[:6]}.pdf",
            )
            doc = SimpleDocTemplate(
                pdf_path,
                pagesize=A4,
                rightMargin=margin,
                leftMargin=margin,
                topMargin=band_h + 8 * mm,
                bottomMargin=18 * mm,
                title=f'Academic Transcript — {student_name}',
                author=institution_name,
            )

            story = []
            story.append(Spacer(1, 1 * mm))
            story.append(Paragraph('ACADEMIC TRANSCRIPT', st_kicker))
            story.append(Paragraph(_esc(student_name.upper()), st_name))
            story.append(Paragraph(f'Matriculation No. {_esc(matric)}', st_sub))
            story.append(Spacer(1, 4 * mm))

            # Student information card ----------------------------------
            info = Table([
                info_row('Faculty', name_of(faculty), 'Department', name_of(department)),
                info_row('Programme', name_of(programme), 'Academic level', name_of(level)),
                info_row('Academic session', name_of(academic_session), 'Admission year', safe(admission_year)),
                info_row('Student status', student_status, 'Graduation year', safe(graduation_year, 'Pending')),
            ], colWidths=[27 * mm, 60 * mm, 27 * mm, 60 * mm])
            info.setStyle(TableStyle([
                ('BOX', (0, 0), (-1, -1), 0.6, line),
                ('LINEBELOW', (0, 0), (-1, -2), 0.5, line),
                ('LINEAFTER', (1, 0), (1, -1), 0.5, line),
                ('BACKGROUND', (0, 0), (0, -1), soft),
                ('BACKGROUND', (2, 0), (2, -1), soft),
                ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                ('LEFTPADDING', (0, 0), (-1, -1), 7),
                ('RIGHTPADDING', (0, 0), (-1, -1), 7),
                ('TOPPADDING', (0, 0), (-1, -1), 4.5),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 4.5),
            ]))
            story.append(info)
            story.append(Spacer(1, 6 * mm))

            # Academic record -------------------------------------------
            story.append(section_bar('Academic record'))
            story.append(Spacer(1, 3 * mm))

            semesters = list(template_data.get('semesters_data', {}).items())
            if semesters:
                for semester_key, group in semesters:
                    session = group.get('session')
                    semester = group.get('semester')
                    heading = ' — '.join(filter(None, [
                        session.name if session else '',
                        semester.name if semester else semester_key,
                    ]))
                    rows = [
                        [Paragraph(_esc(heading), st_sem), '', '', '', '', ''],
                        [
                            Paragraph('CODE', st_th), Paragraph('COURSE TITLE', st_th),
                            Paragraph('UNITS', st_th), Paragraph('SCORE', st_th),
                            Paragraph('GRADE', st_th), Paragraph('POINTS', st_th),
                        ],
                    ]
                    for record in group.get('records', []):
                        rows.append([
                            Paragraph(_esc(record['course_code']), st_cell_code),
                            Paragraph(_esc(record['course_title']), st_cell),
                            Paragraph(str(record['credit_units']), st_cell_num),
                            Paragraph(fmt_score(record['score']), st_cell_num),
                            Paragraph(_esc(record['grade'] or '—'), st_cell_grade),
                            Paragraph(fmt_gp(record['grade_point']), st_cell_num),
                        ])
                    gpa_index = len(rows)
                    rows.append([
                        Paragraph('Semester GPA', st_gpa_lbl), '', '', '', '',
                        Paragraph(fmt_gp(group.get('semester_gpa', 0)), st_gpa_val),
                    ])

                    table = Table(
                        rows,
                        colWidths=[22 * mm, 88 * mm, 14 * mm, 18 * mm, 16 * mm, 16 * mm],
                        repeatRows=2,
                    )
                    table.setStyle(TableStyle([
                        ('SPAN', (0, 0), (-1, 0)),
                        ('SPAN', (0, gpa_index), (4, gpa_index)),
                        ('BACKGROUND', (0, 0), (-1, 0), primary),
                        ('BACKGROUND', (0, 1), (-1, 1), th_bg),
                        ('BACKGROUND', (0, gpa_index), (-1, gpa_index), soft),
                        ('LINEABOVE', (0, gpa_index), (-1, gpa_index), 0.6, line),
                        ('ROWBACKGROUNDS', (0, 2), (-1, gpa_index - 1), [colors.white, soft_row]),
                        ('BOX', (0, 0), (-1, -1), 0.6, line),
                        ('LINEBELOW', (0, 1), (-1, gpa_index), 0.5, line),
                        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                        ('ALIGN', (2, 2), (-1, -1), 'CENTER'),
                        ('LEFTPADDING', (0, 0), (-1, -1), 6),
                        ('RIGHTPADDING', (0, 0), (-1, -1), 6),
                        ('TOPPADDING', (0, 0), (-1, 0), 6),
                        ('BOTTOMPADDING', (0, 0), (-1, 0), 6),
                        ('TOPPADDING', (0, 1), (-1, -1), 4),
                        ('BOTTOMPADDING', (0, 1), (-1, -1), 4),
                    ]))
                    story.append(table)
                    story.append(Spacer(1, 3 * mm))
            else:
                story.append(Paragraph(
                    'No completed course results are available for this transcript.',
                    st_small,
                ))
                story.append(Spacer(1, 3 * mm))

            # Performance summary ---------------------------------------
            story.append(Spacer(1, 1 * mm))
            story.append(section_bar('Performance summary'))
            story.append(Spacer(1, 3 * mm))

            summary_cells = [
                (f"{template_data.get('cumulative_cgpa', 0):.2f}", 'CUMULATIVE CGPA'),
                (str(template_data.get('total_credits_earned', 0)), 'CREDITS EARNED'),
                (str(len(template_data.get('academic_records', []))), 'COURSES COMPLETED'),
                (str(template_data.get('total_credits_registered', 0)), 'CREDITS REGISTERED'),
            ]
            primary_hex = branding.get('primary_color', '#0b1220')
            stat_row = [[
                Paragraph(
                    f'<font size="16" color="{primary_hex}"><b>{_esc(value)}</b></font><br/>{_esc(label)}',
                    st_stat_lbl,
                )
                for value, label in summary_cells
            ]]
            stats = Table(stat_row, colWidths=[content_w / 4] * 4)
            stats.setStyle(TableStyle([
                ('BOX', (0, 0), (-1, -1), 0.6, line),
                ('INNERGRID', (0, 0), (-1, -1), 0.5, line),
                ('BACKGROUND', (0, 0), (-1, -1), soft),
                ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('TOPPADDING', (0, 0), (-1, -1), 8),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
            ]))
            story.append(stats)
            story.append(Spacer(1, 2.5 * mm))
            story.append(Paragraph(
                f'<b>Classification:</b> {_esc(template_data.get("classification", "—"))}',
                st_body,
            ))
            story.append(Spacer(1, 6 * mm))

            # Certification & verification ------------------------------
            story.append(section_bar('Certification & verification'))
            story.append(Spacer(1, 3 * mm))
            verify_bits = [
                f'This official transcript of <b>{_esc(student_name)}</b> was generated electronically by '
                f'{_esc(institution_name)}.',
                f'Verify authenticity using reference <b>{reference}</b> '
                f'(verification code <b>{_esc(verification_code)}</b>) at the registry verification service.',
            ]
            if contact_line:
                verify_bits.append(_esc(contact_line))
            story.append(Paragraph('<br/>'.join(verify_bits), st_body))
            story.append(Spacer(1, 9 * mm))

            issued_date = timezone.localdate().strftime('%d %B %Y')
            signature = Table([
                ['', ''],
                [
                    Paragraph('Registrar / Records Officer', st_small),
                    Paragraph(f'Issued {issued_date}', st_small_right),
                ],
            ], colWidths=[content_w * 0.55, content_w * 0.45])
            signature.setStyle(TableStyle([
                ('LINEBELOW', (0, 0), (0, 0), 0.8, colors.HexColor('#9aa6b8')),
                ('LINEBELOW', (1, 0), (1, 0), 0.8, colors.HexColor('#9aa6b8')),
                ('TOPPADDING', (0, 0), (-1, 0), 20),
                ('TOPPADDING', (0, 1), (-1, 1), 3),
                ('LEFTPADDING', (0, 0), (-1, -1), 0),
                ('RIGHTPADDING', (0, 0), (-1, -1), 0),
            ]))
            story.append(signature)
            story.append(Spacer(1, 6 * mm))
            story.append(HRFlowable(width='100%', thickness=0.6, color=line, spaceBefore=0, spaceAfter=4))
            story.append(Paragraph(
                'This document is issued for official use only and must not be altered or distributed '
                'without authorisation from the registry.',
                st_note,
            ))

            footer_left = f'{institution_name}  ·  Transcript {reference_plain}'
            canvas_factory = partial(_NumberedCanvas, footer_left=footer_left)
            doc.build(
                story,
                onFirstPage=draw_header,
                onLaterPages=draw_header,
                canvasmaker=canvas_factory,
            )

            with open(pdf_path, 'rb') as handle:
                pdf_bytes = handle.read()

            pdf_name = f"transcript_{template_data['reference_number']}_{datetime.now().strftime('%Y%m%d')}.pdf"
            pdf_file = ContentFile(pdf_bytes)
            pdf_file.name = pdf_name

            if os.path.exists(pdf_path):
                os.remove(pdf_path)

            return {
                'success': True,
                'pdf_file': pdf_file,
                'pdf_name': pdf_name,
                'message': 'PDF generated successfully',
            }

        except Exception as e:
            import traceback
            traceback.print_exc()
            if 'pdf_path' in dir() and os.path.exists(pdf_path):
                try:
                    os.remove(pdf_path)
                except Exception:
                    pass
            return {
                'success': False,
                'error': str(e),
                'message': f'PDF generation failed: {str(e)}',
            }

    @staticmethod
    def issue_transcript(transcript_request, issued_by=None):
        """
        Issue a transcript - complete the full workflow.
        
        Args:
            transcript_request: TranscriptRequest instance
            issued_by: Account instance who is issuing the transcript
            
        Returns:
            dict with issuance status and details
        """
        try:
            # Validate request status
            if transcript_request.status != 'approved':
                return {
                    'success': False,
                    'error': 'Transcript request must be in "approved" status to be issued',
                    'message': 'Invalid request status',
                }
            
            # Lock in a single reference number so the PDF, issuance and verification agree.
            reference_number = (
                transcript_request.transcript_reference
                or TranscriptEngine.generate_transcript_reference()
            )
            if transcript_request.transcript_reference != reference_number:
                transcript_request.transcript_reference = reference_number
                transcript_request.save(update_fields=['transcript_reference'])

            # Prepare transcript data
            template_data = TranscriptEngine.prepare_transcript_data(transcript_request)
            
            # Generate PDF
            pdf_result = TranscriptEngine.generate_pdf(transcript_request, template_data)
            
            if not pdf_result['success']:
                return {
                    'success': False,
                    'error': pdf_result.get('error', 'PDF generation failed'),
                    'message': 'Failed to generate PDF',
                }
            
            # Create transcript issuance record
            from transcripts.models import TranscriptIssuance, TranscriptVerification
            
            issuance = TranscriptIssuance.objects.create(
                transcript_request=transcript_request,
                issued_to=transcript_request.student,
                issued_by=issued_by,
                issue_date=timezone.now(),
                transcript_reference=reference_number,
                pdf_file=pdf_result['pdf_file'],
                status='issued',
                original_reference=transcript_request.transcript_reference,
            )
            
            # Update transcript request status
            transcript_request.status = 'completed'
            transcript_request.decision_date = timezone.now()
            transcript_request.processed_by = issued_by
            transcript_request.transcript_reference = reference_number
            transcript_request.pdf_file = issuance.pdf_file.name
            transcript_request.pdf_generated_at = timezone.now()
            transcript_request.save()
            
            # Create verification record
            verification = TranscriptVerification.objects.create(
                transcript_issuance=issuance,
                verified_by=issued_by,
                verification_status=True,
                verification_code=f"VER-{reference_number}",
            )
            
            # Record audit log
            TranscriptEngine._record_audit_log(
                issued_by,
                'transcript_generate',
                'transcript_request',
                str(transcript_request.pk),
                {
                    'request_id': str(transcript_request.pk),
                    'student': transcript_request.student.get_full_name(),
                    'reference_number': reference_number,
                }
            )
            
            return {
                'success': True,
                'issuance': issuance,
                'verification': verification,
                'pdf_name': pdf_result['pdf_name'],
                'reference_number': reference_number,
                'message': 'Transcript issued successfully',
            }
            
        except Exception as e:
            import traceback
            traceback.print_exc()
            return {
                'success': False,
                'error': str(e),
                'message': f'Transcript issuance failed: {str(e)}',
            }
    
    @staticmethod
    def _record_audit_log(user, action, entity_type, entity_id, context=None):
        """Record an audit log entry."""
        from audit.models import AuditLog
        
        ip_address = None
        if hasattr(user, 'last_ip_address') and user.last_ip_address:
            ip_address = user.last_ip_address
        
        AuditLog.objects.create(
            user=user,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            description=f'{action} - {entity_type} (ID: {entity_id})',
            old_values='',
            new_values='',
        )