"""
Results signals - result status change and workflow management.
"""

from django.db.models.signals import post_save
from django.dispatch import receiver
from .models import Result, GradePointConfig


@receiver(post_save, sender=Result)
def create_grade_config_defaults(sender, instance, created, **kwargs):
    """Create default grade point configuration if not exists."""
    if created:
        # Check if grade config exists for common grades
        existing = GradePointConfig.objects.filter(grade='A').count()
        if existing == 0:
            # Default grade point configuration - Nigerian/British style
            GradePointConfig.objects.bulk_create([
                GradePointConfig(grade='A', min_score=70, max_score=100, grade_point=5.0, grade_remark='Excellent'),
                GradePointConfig(grade='B', min_score=60, max_score=69, grade_point=4.0, grade_remark='Very Good'),
                GradePointConfig(grade='C', min_score=50, max_score=59, grade_point=3.0, grade_remark='Good'),
                GradePointConfig(grade='D', min_score=45, max_score=49, grade_point=2.0, grade_remark='Pass'),
                GradePointConfig(grade='E', min_score=40, max_score=44, grade_point=1.0, grade_remark='Pass'),
                GradePointConfig(grade='F', min_score=0, max_score=39, grade_point=0.0, grade_remark='Fail'),
            ])