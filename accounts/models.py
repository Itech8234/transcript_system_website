"""
Accounts application - Custom authentication and user management.
"""

from django.db import models
from django.contrib.auth.models import AbstractUser, BaseUserManager, Group, Permission
from django.conf import settings
from django.utils import timezone
from datetime import timedelta


class AccountManager(BaseUserManager):
    """Email-first user manager used by the custom Account model."""

    def _create_user(self, email, password, **extra_fields):
        if not email:
            raise ValueError('An email address is required.')
        email = self.normalize_email(email)
        extra_fields.setdefault('username', email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', False)
        extra_fields.setdefault('is_superuser', False)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        extra_fields.setdefault('role', UserRole.SUPER_ADMIN)
        return self._create_user(email, password, **extra_fields)


# Create your models here.


class UserRole(models.TextChoices):
    """Role definitions for the User model."""
    SUPER_ADMIN = 'super_admin', 'Super Administrator'
    REGISTRAR = 'registrar', 'Registrar / Records Officer'
    ACADEMIC_STAFF = 'academic_staff', 'Academic Staff'
    STUDENT = 'student', 'Student'


class Account(AbstractUser):
    """Extended account model with role-based access."""

    objects = AccountManager()

    role = models.CharField(
        max_length=20,
        choices=UserRole.choices,
        default=UserRole.STUDENT,
    )
    email = models.EmailField(unique=True)
    first_name = models.CharField(max_length=150)
    last_name = models.CharField(max_length=150)
    matriculation_number = models.CharField(
        max_length=20,
        unique=True,
        blank=True,
        null=True,
    )
    employee_id = models.CharField(
        max_length=20,
        blank=True,
        null=True,
        unique=True,
    )
    date_of_birth = models.DateField(blank=True, null=True)
    gender = models.CharField(
        max_length=20,
        blank=True,
    )
    profile_photo = models.ImageField(
        upload_to='accounts/profile_photos/',
        blank=True,
        null=True,
    )
    is_email_verified = models.BooleanField(default=False)
    login_attempts = models.IntegerField(default=0)
    lock_until = models.DateTimeField(blank=True, null=True)
    last_ip_address = models.GenericIPAddressField(blank=True, null=True)
    date_joined = models.DateTimeField(auto_now_add=True)
    last_login = models.DateTimeField(auto_now=True)

    # Required for AUTH_USER_MODEL
    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['first_name', 'last_name']

    class Meta:
        db_table = 'accounts_account'
        verbose_name = 'Account'
        verbose_name_plural = 'Accounts'

    def __str__(self):
        return f'{self.get_full_name()} ({self.email}) - {self.get_role_display()}'

    @property
    def is_super_admin(self):
        from .models import UserRole
        return self.role == UserRole.SUPER_ADMIN

    @property
    def is_registrar(self):
        from .models import UserRole
        return self.role == UserRole.REGISTRAR

    @property
    def is_academic_staff(self):
        from .models import UserRole
        return self.role == UserRole.ACADEMIC_STAFF

    @property
    def is_student(self):
        from .models import UserRole
        return self.role == UserRole.STUDENT

    @property
    def is_academic_staff(self):
        from .models import UserRole
        return self.role == UserRole.ACADEMIC_STAFF

    @property
    def is_student(self):
        from .models import UserRole
        return self.role == UserRole.STUDENT

    def has_perm(self, perm, obj=None):
        """Backend permission check - super admins have all permissions."""
        if self.is_super_admin:
            return True
        return super().has_perm(perm, obj)

    def has_module_perms(self, app_label):
        """Backend module permission check - super admins have all access."""
        if self.is_super_admin:
            return True
        return super().has_module_perms(app_label)

    def increment_login_attempts(self):
        """Increment failed login attempts."""
        self.login_attempts += 1
        if self.login_attempts >= 5:
            self.lock_until = timezone.now() + timedelta(minutes=30)
        self.save(update_fields=['login_attempts', 'lock_until'])

    def reset_login_attempts(self):
        """Reset failed login attempts after successful login."""
        self.login_attempts = 0
        self.lock_until = None
        self.save(update_fields=['login_attempts', 'lock_until'])


class StudentAccount(models.Model):
    """One-to-one link between User and Student profile."""
    user = models.OneToOneField(
        Account,
        on_delete=models.CASCADE,
        related_name='student_detail',
    )
    student_id = models.CharField(max_length=20, unique=True)
    admission_year = models.PositiveIntegerField()
    current_session = models.CharField(max_length=20, blank=True)
    current_semester = models.CharField(max_length=20, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'student_accounts'
        verbose_name = 'Student Account'
        verbose_name_plural = 'Student Accounts'

    def __str__(self):
        return f'{self.user.get_full_name()} - {self.student_id}'


class StaffAccount(models.Model):
    """One-to-one link between User and Academic Staff profile."""
    user = models.OneToOneField(
        Account,
        on_delete=models.CASCADE,
        related_name='staff_detail',
    )
    employee_id = models.CharField(max_length=20, unique=True)
    department = models.ForeignKey(
        'academics.Department',
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
    )
    designated_courses = models.ManyToManyField(
        'courses.Course',
        blank=True,
        related_name='assigned_staff',
    )
    hire_date = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'staff_accounts'
        verbose_name = 'Staff Account'
        verbose_name_plural = 'Staff Accounts'

    def __str__(self):
        return f'{self.user.get_full_name()} - {self.employee_id}'


class PasswordResetToken(models.Model):
    """Token-based password reset system."""
    user = models.ForeignKey(
        Account,
        on_delete=models.CASCADE,
        related_name='password_reset_tokens',
    )
    token = models.CharField(max_length=64, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    used = models.BooleanField(default=False)

    class Meta:
        db_table = 'password_reset_tokens'
        verbose_name = 'Password Reset Token'
        verbose_name_plural = 'Password Reset Tokens'

    def __str__(self):
        return f'Reset token for {self.user.email}'