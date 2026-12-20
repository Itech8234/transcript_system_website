"""
GPA and CGPA Calculation Engine for Student Transcript Generation Software.

This module provides reusable, configurable GPA and CGPA calculation services
that can be used across the application for academic record processing.
"""

from django.db.models import Q
from decimal import Decimal, ROUND_HALF_UP


def classify_grade(score, grade_configs=None):
    """
    Convert a numerical score to a grade letter based on configurable grade ranges.
    
    Args:
        score: Numerical score (0-100)
        grade_configs: Dict of grade configs {grade: {min_score, max_score, grade_point, grade_remark}}, optional
        
    Returns:
        dict with grade, grade_point, grade_remark
    """
    if grade_configs is None:
        grade_configs = {
            'A': {'min_score': 70, 'max_score': 100, 'grade_point': 5.0, 'grade_remark': 'Excellent'},
            'B': {'min_score': 60, 'max_score': 69, 'grade_point': 4.0, 'grade_remark': 'Very Good'},
            'C': {'min_score': 50, 'max_score': 59, 'grade_point': 3.0, 'grade_remark': 'Good'},
            'D': {'min_score': 45, 'max_score': 49, 'grade_point': 2.0, 'grade_remark': 'Pass'},
            'E': {'min_score': 40, 'max_score': 44, 'grade_point': 1.0, 'grade_remark': 'Pass'},
            'F': {'min_score': 0, 'max_score': 39, 'grade_point': 0.0, 'grade_remark': 'Fail'},
        }
    
    # Sort by min_score descending to find the matching grade
    sorted_grades = sorted(grade_configs.items(), key=lambda x: x[1]['min_score'], reverse=True)
    
    for grade, config in sorted_grades:
        if config['min_score'] <= score <= config['max_score']:
            return {
                'grade': grade,
                'grade_point': config['grade_point'],
                'grade_remark': config['grade_remark'],
            }
    
    # If no match (score outside all ranges), return F
    return {
        'grade': 'F',
        'grade_point': 0.0,
        'grade_remark': 'Fail',
    }


def round_gpa(value, precision=2):
    """
    Round a GPA/CGPA value to specified precision.
    
    Args:
        value: GPA/CGPA value
        precision: Number of decimal places
        
    Returns:
        Rounded GPA value
    """
    if value is None:
        return 0.0
    quantize_str = Decimal('0.' + '0' * precision) if precision > 0 else Decimal('1')
    return float(Decimal(str(value)).quantize(quantize_str, rounding=ROUND_HALF_UP))


def calculate_semester_gpa(student, academic_session, semester):
    """
    Calculate semester GPA for a student in a given session/semester.
    
    GPA = Sum of (Course Credit Units × Course Grade Points) / Sum of Course Credit Units
    
    Args:
        student: Account instance (the student)
        academic_session: AcademicSession instance
        semester: Semester instance
        
    Returns:
        dict with semester_gpa, total_credits_registered, total_credits_earned, course_count
    """
    from enrollments.models import Enrollment
    from results.models import Result, GradePointConfig
    from courses.models import Course
    
    # Get courses for this semester
    courses = Course.objects.filter(
        semester=semester,
        academic_session=academic_session,
    )
    
    # Get enrollments for this student in these courses
    enrollments = Enrollment.objects.filter(
        student=student,
        course__in=courses,
    ).select_related('course')
    
    # Get grade point configuration
    grade_configs = {config.grade: config.grade_point for config in GradePointConfig.objects.all()}
    
    # Calculate weighted sum and total credits
    total_weighted_points = Decimal('0')
    total_credits = Decimal('0')
    earned_credits = Decimal('0')
    course_count = 0
    
    for enrollment in enrollments:
        # Get the result for this enrollment
        try:
            result = Result.objects.get(
                course=enrollment.course,
                academic_level=enrollment.course.academic_level,
                academic_session=enrollment.course.academic_session,
                semester=enrollment.semester,
                department=enrollment.course.department,
                programme=enrollment.course.programme,
            )
        except Result.DoesNotExist:
            continue
        
        # Get grade point
        grade_point = None
        if result.grade_point is not None:
            grade_point = Decimal(str(result.grade_point))
        elif result.grade and result.grade in grade_configs:
            grade_point = grade_configs[result.grade]
        elif enrollment.grade_point is not None:
            grade_point = Decimal(str(enrollment.grade_point))
        
        if grade_point is None:
            continue
        
        credit_units = Decimal(str(enrollment.credit_units))
        
        total_weighted_points += grade_point * credit_units
        total_credits += credit_units
        
        # Check if the course was passed (grade point > 0)
        if grade_point and grade_point > 0:
            earned_credits += credit_units
        
        course_count += 1
    
    # Calculate GPA
    if total_credits == 0:
        semester_gpa = Decimal('0')
    else:
        semester_gpa = (total_weighted_points / total_credits).quantize(
            Decimal('0.01'), rounding=ROUND_HALF_UP
        )
    
    return {
        'semester_gpa': float(semester_gpa) if semester_gpa else 0.0,
        'total_credits_registered': int(total_credits),
        'total_credits_earned': int(earned_credits),
        'course_count': course_count,
    }


def calculate_cgpa(student, start_session=None, end_session=None):
    """
    Calculate cumulative GPA (CGPA) for a student across all applicable semesters.
    
    CGPA = Sum of all applicable (Course Credit Units × Course Grade Points) 
           across applicable semesters / Sum of all applicable Course Credit Units
    
    Args:
        student: Account instance (the student)
        start_session: Optional AcademicSession start filter
        end_session: Optional AcademicSession end filter
        
    Returns:
        dict with cumulative_gpa, total_credits_registered, total_credits_earned
    """
    from enrollments.models import Enrollment
    from results.models import Result, GradePointConfig
    from academics.models import AcademicSession, Semester
    from courses.models import Course
    
    # Get all semesters for the student
    if start_session or end_session:
        from django.db.models import Q as DjangoQ
        sessions = AcademicSession.objects.filter(
            DjangoQ(start_date__gte=start_session.start_date) if start_session else DjangoQ(),
            DjangoQ(end_date__lte=end_session.end_date) if end_session else DjangoQ(),
        )
    else:
        sessions = AcademicSession.objects.all()
    
    # Get all courses across all semesters
    all_courses = Course.objects.none()
    for session in sessions:
        session_courses = Course.objects.filter(academic_session=session)
        all_courses = all_courses | session_courses
    
    # Get enrollments for this student in these courses
    enrollments = Enrollment.objects.filter(
        student=student,
        course__in=all_courses,
    ).select_related('course')
    
    # Get grade point configuration
    grade_configs = {config.grade: config.grade_point for config in GradePointConfig.objects.all()}
    
    # Calculate weighted sum and total credits across all semesters
    total_weighted_points = Decimal('0')
    total_credits = Decimal('0')
    earned_credits = Decimal('0')
    
    for enrollment in enrollments:
        # Get the result for this enrollment
        try:
            result = Result.objects.get(
                course=enrollment.course,
                academic_level=enrollment.course.academic_level,
                academic_session=enrollment.course.academic_session,
                semester=enrollment.semester,
                department=enrollment.course.department,
                programme=enrollment.course.programme,
            )
        except Result.DoesNotExist:
            continue
        
        # Get grade point
        grade_point = None
        if result.grade_point is not None:
            grade_point = Decimal(str(result.grade_point))
        elif result.grade and result.grade in grade_configs:
            grade_point = grade_configs[result.grade]
        elif enrollment.grade_point is not None:
            grade_point = Decimal(str(enrollment.grade_point))
        
        if grade_point is None:
            continue
        
        credit_units = Decimal(str(enrollment.credit_units))
        
        total_weighted_points += grade_point * credit_units
        total_credits += credit_units
        
        # Check if the course was passed (grade point > 0)
        if grade_point and grade_point > 0:
            earned_credits += credit_units
    
    # Calculate CGPA
    if total_credits == 0:
        cumulative_gpa = Decimal('0')
    else:
        cumulative_gpa = (total_weighted_points / total_credits).quantize(
            Decimal('0.01'), rounding=ROUND_HALF_UP
        )
    
    return {
        'cumulative_gpa': float(cumulative_gpa) if cumulative_gpa else 0.0,
        'total_credits_registered': int(total_credits),
        'total_credits_earned': int(earned_credits),
    }


def classify_repeated_course(student, course, exclude_enrollment=None):
    """
    Calculate GPA/CGPA adjustment for repeated courses according to institutional rules.
    
    Handles the case where a student repeats a course. Default rule: latest attempt only.
    
    Args:
        student: Account instance
        course: Course instance being repeated
        exclude_enrollment: Optional Enrollment instance to exclude (the original attempt)
        
    Returns:
        dict with adjustment details
    """
    from enrollments.models import Enrollment
    from results.models import Result, GradePointConfig
    
    # Get all attempts at this course by this student
    all_enrollments = Enrollment.objects.filter(
        student=student,
        course=course,
    ).order_by('date_enrolled')
    
    if all_enrollments.count() <= 1:
        return {
            'adjustment_type': 'none',
            'old_grade_point': None,
            'new_grade_point': None,
            'impact': 'no_repeat',
        }
    
    # Get grade point configuration
    grade_configs = {config.grade: config.grade_point for config in GradePointConfig.objects.all()}
    
    grade_points = []
    for enrollment in all_enrollments:
        try:
            result = Result.objects.get(
                course=enrollment.course,
                academic_level=enrollment.course.academic_level,
                academic_session=enrollment.course.academic_session,
                semester=enrollment.semester,
                department=enrollment.course.department,
                programme=enrollment.course.programme,
            )
            grade_point = None
            if result.grade_point is not None:
                grade_point = Decimal(str(result.grade_point))
            elif result.grade and result.grade in grade_configs:
                grade_point = grade_configs[result.grade]
            grade_points.append((enrollment, grade_point))
        except Result.DoesNotExist:
            grade_points.append((enrollment, None))
    
    # Default: use latest attempt only
    latest_enrollment = all_enrollments.last()
    latest_grade_point = grade_points[-1][1] if grade_points else None
    
    return {
        'adjustment_type': 'latest_attempt',
        'all_attempts': len(all_enrollments),
        'oldest_grade_point': grade_points[0][1] if grade_points else None,
        'latest_grade_point': latest_grade_point,
        'impact': f'Using latest attempt ({latest_grade_point}) out of {len(all_enrollments)} attempts',
    }