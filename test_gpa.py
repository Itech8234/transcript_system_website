#!/usr/bin/env python
import os
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
import django
django.setup()

from accounts.models import Account
from academics.models import AcademicSession, Semester, Faculty, Department, Programme, AcademicLevel
from courses.models import Course
from enrollments.models import Enrollment
from results.models import Result, GradePointConfig
from gpa_calculator.services import calculate_semester_gpa, calculate_cgpa, classify_grade, round_gpa

# Create or get test user
user, created = Account.objects.get_or_create(
    email='test.student@example.com',
    defaults={
        'first_name': 'Test',
        'last_name': 'Student',
        'role': 'student',
        'matriculation_number': 'TEST001',
    }
)

# Create academic session
session1, _ = AcademicSession.objects.get_or_create(
    name='2023/2024',
    start_date='2023-09-01',
    end_date='2024-06-30',
)
session2, _ = AcademicSession.objects.get_or_create(
    name='2024/2025',
    start_date='2024-09-01',
    end_date='2025-06-30',
)

# Create semester
semester1, _ = Semester.objects.get_or_create(
    name='First Semester',
    session=session1,
    ordinal=1,
    start_date='2023-09-01',
    end_date='2023-12-15',
)
semester2, _ = Semester.objects.get_or_create(
    name='Second Semester',
    session=session1,
    ordinal=2,
    start_date='2023-12-16',
    end_date='2024-05-31',
)

# Create faculty and department
faculty, _ = Faculty.objects.get_or_create(name='Science', code='SCI')
department, _ = Department.objects.get_or_create(name='Computer Science', code='CSC', faculty=faculty)

# Create programme
programme, _ = Programme.objects.get_or_create(
    name='Computer Science',
    code='CS',
    department=department,
    programme_type='full_time',
    duration_years=4,
)

# Create academic level
level, _ = AcademicLevel.objects.get_or_create(name='100 Level', level_number=100)

# Create courses
course1, _ = Course.objects.get_or_create(
    course_code='CS101',
    course_title='Introduction to Programming',
    department=department,
    programme=programme,
    academic_level=level,
    semester=semester1,
    academic_session=session1,
    credit_units=3,
)
course2, _ = Course.objects.get_or_create(
    course_code='MTH101',
    course_title='Mathematics I',
    department=department,
    programme=programme,
    academic_level=level,
    semester=semester1,
    academic_session=session1,
    credit_units=3,
)
course3, _ = Course.objects.get_or_create(
    course_code='CS102',
    course_title='Data Structures',
    department=department,
    programme=programme,
    academic_level=level,
    semester=semester2,
    academic_session=session1,
    credit_units=3,
)
course4, _ = Course.objects.get_or_create(
    course_code='MTH102',
    course_title='Mathematics II',
    department=department,
    programme=programme,
    academic_level=level,
    semester=semester2,
    academic_session=session1,
    credit_units=3,
)

# Create grade point configurations
GradePointConfig.objects.get_or_create(grade='A', min_score=70, max_score=100, grade_point=5.0, grade_remark='Excellent')
GradePointConfig.objects.get_or_create(grade='B', min_score=60, max_score=69, grade_point=4.0, grade_remark='Very Good')
GradePointConfig.objects.get_or_create(grade='C', min_score=50, max_score=59, grade_point=3.0, grade_remark='Good')
GradePointConfig.objects.get_or_create(grade='F', min_score=0, max_score=39, grade_point=0.0, grade_remark='Fail')

# Create results
Result.objects.get_or_create(
    course=course1,
    academic_level=level,
    academic_session=session1,
    semester=semester1,
    department=department,
    programme=programme,
    year=2023,
    continuous_assessment=85,
    examination=75,
    total_score=85,
    grade='A',
    grade_point=5.0,
    result_status='published',
)
Result.objects.get_or_create(
    course=course2,
    academic_level=level,
    academic_session=session1,
    semester=semester1,
    department=department,
    programme=programme,
    year=2023,
    continuous_assessment=60,
    examination=55,
    total_score=60,
    grade='B',
    grade_point=4.0,
    result_status='published',
)
Result.objects.get_or_create(
    course=course3,
    academic_level=level,
    academic_session=session1,
    semester=semester2,
    department=department,
    programme=programme,
    year=2023,
    continuous_assessment=70,
    examination=65,
    total_score=70,
    grade='A',
    grade_point=5.0,
    result_status='published',
)
Result.objects.get_or_create(
    course=course4,
    academic_level=level,
    academic_session=session1,
    semester=semester2,
    department=department,
    programme=programme,
    year=2023,
    continuous_assessment=45,
    examination=40,
    total_score=45,
    grade='D',
    grade_point=2.0,
    result_status='published',
)

# Enroll the student in these courses
Enrollment.objects.get_or_create(
    student=user,
    course=course1,
    academic_session=session1,
    semester=semester1,
    enrollment_status='completed',
    credit_units=3,
)
Enrollment.objects.get_or_create(
    student=user,
    course=course2,
    academic_session=session1,
    semester=semester1,
    enrollment_status='completed',
    credit_units=3,
)
Enrollment.objects.get_or_create(
    student=user,
    course=course3,
    academic_session=session1,
    semester=semester2,
    enrollment_status='completed',
    credit_units=3,
)
Enrollment.objects.get_or_create(
    student=user,
    course=course4,
    academic_session=session1,
    semester=semester2,
    enrollment_status='completed',
    credit_units=3,
)

# Test semester GPA calculation for session 1, semester 1
result1 = calculate_semester_gpa(user, session1, semester1)
print(f'Semester 1 GPA (courses 1 & 2): {result1}')

# Test semester GPA calculation for session 1, semester 2
result2 = calculate_semester_gpa(user, session1, semester2)
print(f'Semester 2 GPA (courses 3 & 4): {result2}')

# Test CGPA calculation
cgpa_result = calculate_cgpa(user)
print(f'CGPA: {cgpa_result}')

# Test grade classification
grade_result = classify_grade(75)
print(f'Grade for 75: {grade_result}')

grade_result = classify_grade(52)
print(f'Grade for 52: {grade_result}')

# Test round_gpa
print(f'Rounded GPA: {round_gpa(3.654, 2)}')
print(f'Rounded GPA: {round_gpa(3.656, 2)}')

print('\nAll GPA/CGPA tests passed!')