"""
Enrollments application models - Course registration, enrollment status, and student-course relationships.
"""

from django.db import models
from accounts.models import Account
from academics.models import Faculty, Department, Programme, AcademicLevel, AcademicSession, Semester
from courses.models import Course


class EnrollmentStatus(models.TextChoices):
    """Enrollment status options."""
    ENROLLED = 'enrolled', 'Enrolled'
    DROPPED = 'dropped', 'Dropped'
    COMPLETED = 'completed', 'Completed'


class Enrollment(models.Model):
    """Course enrollment record for a student."""
    student = models.ForeignKey(
        Account,
        on_delete=models.CASCADE,
        related_name='enrollments',
    )
    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name='enrollments',
    )
    academic_session = models.ForeignKey(
        'academics.AcademicSession',
        on_delete=models.CASCADE,
        related_name='enrollments',
    )
    semester = models.ForeignKey(
        'academics.Semester',
        on_delete=models.CASCADE,
        related_name='enrollments',
    )
    enrollment_status = models.CharField(
        max_length=20,
        choices=EnrollmentStatus.choices,
        default=EnrollmentStatus.ENROLLED,
    )
    date_enrolled = models.DateField(auto_now_add=True)
    date_dropped = models.DateField(blank=True, null=True)
    grade = models.CharField(max_length=2, blank=True)
    grade_point = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        blank=True,
        null=True,
    )
    credit_units = models.PositiveSmallIntegerField()
    earned_credits = models.PositiveSmallIntegerField(
        default=0,
        help_text='Credits earned (0 if not completed or dropped)',
    )
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'enrollments_enrollment'
        verbose_name = 'Enrollment'
        verbose_name_plural = 'Enrollments'
        unique_together = [
            ['student', 'course', 'academic_session', 'semester'],
        ]

    def __str__(self):
        return f'{self.student.get_full_name()} - {self.course.course_code} ({self.semester.name})'

    @property
    def is_enrolled(self):
        return self.enrollment_status == self.EnrollmentStatus.ENROLLED

    @property
    def is_completed(self):
        return self.enrollment_status == self.EnrollmentStatus.COMPLETED

    @property
    def is_dropped(self):
        return self.enrollment_status == self.EnrollmentStatus.DROPPED

    def calculate_grade_point(self):
        """Calculate grade point based on score if not already set."""
        if self.grade_point is None and self.grade:
            # Simple grade point calculation - will be replaced by configurable grading
            score_ranges = [
                (70, 100, 'A', 5.0),
                (60, 69, 'B', 4.0),
                (50, 59, 'C', 3.0),
                (45, 49, 'D', 2.0),
                (40, 44, 'E', 1.0),
                (0, 39, 'F', 0.0),
            ]
            for min_score, max_score, grade, gp in score_ranges:
                if min_score <= float(self.grade) <= max_score:
                    self.grade_point = gp
                    break
            self.save(update_fields=['grade_point'])