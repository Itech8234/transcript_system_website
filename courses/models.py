"""
Courses application models - Course management, course types, and credit units.
"""

from django.db import models
from academics.models import Faculty, Department, Programme, AcademicLevel


class CourseType(models.TextChoices):
    """Course type options."""
    CORE = 'core', 'Core'
    ELECTIVE = 'elective', 'Elective'


class Course(models.Model):
    """Course offered by the institution."""
    course_code = models.CharField(max_length=20, unique=True)
    course_title = models.CharField(max_length=200)
    course_description = models.TextField(blank=True)
    credit_units = models.PositiveSmallIntegerField(
        help_text='Credit units for the course',
    )
    department = models.ForeignKey(
        Department,
        on_delete=models.CASCADE,
        related_name='courses',
    )
    programme = models.ForeignKey(
        Programme,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name='courses',
    )
    academic_level = models.ForeignKey(
        AcademicLevel,
        on_delete=models.CASCADE,
        related_name='courses',
    )
    semester = models.ForeignKey(
        'academics.Semester',
        on_delete=models.CASCADE,
        related_name='courses',
    )
    academic_session = models.ForeignKey(
        'academics.AcademicSession',
        on_delete=models.CASCADE,
        related_name='courses',
    )
    course_type = models.CharField(
        max_length=20,
        choices=CourseType.choices,
        default=CourseType.CORE,
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'courses_course'
        verbose_name = 'Course'
        verbose_name_plural = 'Courses'
        unique_together = [
            ['course_code', 'department', 'academic_level', 'semester'],
        ]

    def __str__(self):
        return f'{self.course_code} - {self.course_title}'

    @property
    def is_core(self):
        return self.course_type == self.CourseType.CORE

    @property
    def is_elective(self):
        return self.course_type == self.CourseType.ELECTIVE