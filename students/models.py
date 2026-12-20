"""
Students application models - Student management, profiles, and academic records.
"""

from django.db import models
from accounts.models import Account, StudentAccount
from academics.models import Faculty, Department, Programme, AcademicLevel, AcademicSession, Semester


class StudentStatus(models.TextChoices):
    """Student status options."""
    ACTIVE = 'active', 'Active'
    GRADUATED = 'graduated', 'Graduated'
    SUSPENDED = 'suspended', 'Suspended'
    WITHDRAWN = 'withdrawn', 'Withdrawn'
    DEACTIVATED = 'deactivated', 'Deactivated'


class Gender(models.TextChoices):
    """Gender options."""
    MALE = 'male', 'Male'
    FEMALE = 'female', 'Female'
    OTHER = 'other', 'Other'
    PREFER_NOT_TO_SAY = 'prefer_not_to_say', 'Prefer not to say'


class StudentProfile(models.Model):
    """Extended student profile with personal and academic information."""
    user = models.OneToOneField(
        Account,
        on_delete=models.CASCADE,
        related_name='student_profile',
    )
    student_account = models.OneToOneField(
        StudentAccount,
        on_delete=models.CASCADE,
        related_name='profile',
    )
    matriculation_number = models.CharField(
        max_length=20,
        unique=True,
    )
    faculty = models.ForeignKey(
        Faculty,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
    )
    department = models.ForeignKey(
        Department,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
    )
    programme = models.ForeignKey(
        Programme,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
    )
    admission_year = models.PositiveIntegerField()
    academic_level = models.ForeignKey(
        AcademicLevel,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
    )
    current_academic_session = models.ForeignKey(
        AcademicSession,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
    )
    current_semester = models.ForeignKey(
        Semester,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
    )
    date_of_birth = models.DateField(blank=True, null=True)
    gender = models.CharField(
        max_length=20,
        choices=Gender.choices,
        blank=True,
    )
    phone_number = models.CharField(max_length=20, blank=True)
    address = models.TextField(blank=True)
    profile_photo = models.ImageField(
        upload_to='students/profile_photos/',
        blank=True,
        null=True,
    )
    student_status = models.CharField(
        max_length=20,
        choices=StudentStatus.choices,
        default=StudentStatus.ACTIVE,
    )
    graduation_year = models.PositiveIntegerField(
        blank=True,
        null=True,
    )
    date_enrolled = models.DateField(
        blank=True,
        null=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'students_studentprofile'
        verbose_name = 'Student Profile'
        verbose_name_plural = 'Student Profiles'

    def __str__(self):
        return f'{self.user.get_full_name()} - {self.matriculation_number}'

    @property
    def is_active(self):
        return self.student_status == self.StudentStatus.ACTIVE

    @property
    def is_graduated(self):
        return self.student_status == self.StudentStatus.GRADUATED


class StudentHistory(models.Model):
    """Historical records of student status changes."""
    student = models.ForeignKey(
        StudentProfile,
        on_delete=models.CASCADE,
        related_name='history',
    )
    previous_status = models.CharField(max_length=20)
    new_status = models.CharField(max_length=20)
    changed_by = models.ForeignKey(
        Account,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
    )
    change_date = models.DateTimeField(auto_now_add=True)
    reason = models.CharField(max_length=200, blank=True)

    class Meta:
        db_table = 'students_studenthistory'
        verbose_name = 'Student History'
        verbose_name_plural = 'Student History'

    def __str__(self):
        return f'{self.student.user.get_full_name()} - {self.previous_status} to {self.new_status} @ {self.change_date}'


class EmergencyContact(models.Model):
    """Emergency contact information for students."""
    student = models.ForeignKey(
        StudentProfile,
        on_delete=models.CASCADE,
        related_name='emergency_contacts',
    )
    contact_name = models.CharField(max_length=200)
    contact_phone = models.CharField(max_length=20)
    contact_relationship = models.CharField(max_length=100, blank=True)
    is_primary = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'students_emergencycontact'
        verbose_name = 'Emergency Contact'
        verbose_name_plural = 'Emergency Contacts'

    def __str__(self):
        return f'{self.contact_name} - {self.student.user.get_full_name()}'