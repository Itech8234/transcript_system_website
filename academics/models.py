"""
Academic application models - Faculties, Departments, Programmes, Academic Sessions, and Semesters.
"""

from django.db import models
from core.models import InstitutionInfo, DashboardStatistics, RecentActivity, InstitutionBranding, SystemSettings


class AcademicLevel(models.Model):
    """Academic level (e.g., 100 level, 200 level, Year 1, Year 2)."""
    name = models.CharField(max_length=50, unique=True)
    level_number = models.PositiveIntegerField(unique=True)
    description = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'academic_levels'
        verbose_name = 'Academic Level'
        verbose_name_plural = 'Academic Levels'

    def __str__(self):
        return self.name


class Faculty(models.Model):
    """Institute faculty or school."""
    name = models.CharField(max_length=200, unique=True)
    code = models.CharField(max_length=20, unique=True, blank=True)
    description = models.CharField(max_length=300, blank=True)
    institution = models.ForeignKey(
        InstitutionInfo,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'faculties'
        verbose_name = 'Faculty'
        verbose_name_plural = 'Faculties'

    def __str__(self):
        return self.name


class Department(models.Model):
    """Department within a faculty."""
    name = models.CharField(max_length=200, unique=True)
    code = models.CharField(max_length=20, unique=True, blank=True)
    faculty = models.ForeignKey(
        Faculty,
        on_delete=models.SET_NULL,
        related_name='departments',
        null=True,
    )
    description = models.CharField(max_length=300, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'departments'
        verbose_name = 'Department'
        verbose_name_plural = 'Departments'

    def __str__(self):
        return f'{self.name} ({self.faculty.name if self.faculty else "No Faculty"})'


class ProgrammeType(models.TextChoices):
    """Programme type options."""
    FULL_TIME = 'full_time', 'Full Time'
    PART_TIME = 'part_time', 'Part Time'
    DISTANCE_LEARNING = 'distance_learning', 'Distance Learning'


class Programme(models.Model):
    """Academic programme (e.g., Computer Science, Business Administration)."""
    name = models.CharField(max_length=200, unique=True)
    code = models.CharField(max_length=20, unique=True, blank=True)
    department = models.ForeignKey(
        Department,
        on_delete=models.SET_NULL,
        related_name='programmes',
        null=True,
    )
    programme_type = models.CharField(
        max_length=20,
        choices=ProgrammeType.choices,
        default=ProgrammeType.FULL_TIME,
    )
    duration_years = models.PositiveIntegerField(
        help_text='Programme duration in years',
    )
    admission_requirements = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'programmes'
        verbose_name = 'Programme'
        verbose_name_plural = 'Programmes'

    def __str__(self):
        dept_name = self.department.name if self.department else "No Department"
        return f'{self.name} - {dept_name}'


class AcademicSession(models.Model):
    """Academic session (e.g., 2023/2024, 2024/2025)."""
    name = models.CharField(max_length=20, unique=True)
    start_date = models.DateField()
    end_date = models.DateField()
    is_active = models.BooleanField(
        default=False,
        help_text='Designate as the current active session',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'academic_sessions'
        verbose_name = 'Academic Session'
        verbose_name_plural = 'Academic Sessions'

    def __str__(self):
        return self.name

    @property
    def is_current(self):
        from django.utils import timezone
        now = timezone.now().date()
        return self.start_date <= now <= self.end_date


class Semester(models.Model):
    """Semester within an academic session."""
    name = models.CharField(max_length=20, unique=True)  # 'First Semester', 'Second Semester', etc.
    session = models.ForeignKey(
        AcademicSession,
        on_delete=models.SET_NULL,
        related_name='semesters',
        null=True,
    )
    ordinal = models.PositiveSmallIntegerField(
        help_text='Semester order (1, 2, 3, etc.)',
    )
    start_date = models.DateField()
    end_date = models.DateField()
    is_active = models.BooleanField(
        default=False,
        help_text='Designate as the current active semester',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'semesters'
        verbose_name = 'Semester'
        verbose_name_plural = 'Semesters'

    def __str__(self):
        return f'{self.name} - {self.session.name}'

    @property
    def is_current(self):
        from django.utils import timezone
        now = timezone.now().date()
        return self.start_date <= now <= self.end_date