from django.conf import settings
from django.db import models


class EmployeeProfile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, primary_key=True, on_delete=models.CASCADE, related_name="profile"
    )
    department = models.ForeignKey(
        "organizations.Department", null=True, blank=True, on_delete=models.PROTECT, related_name="profiles"
    )
    company = models.ForeignKey(
        "organizations.Company", null=True, blank=True, on_delete=models.PROTECT, related_name="profiles"
    )
    branch = models.ForeignKey(
        "organizations.Branch", null=True, blank=True, on_delete=models.PROTECT, related_name="profiles"
    )
    position = models.CharField(max_length=150, blank=True, default="")
    manager = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="subordinate_profiles",
    )
    phone = models.CharField(max_length=32, blank=True, default="")
    hire_date = models.DateField(null=True, blank=True)
    avatar_key = models.CharField(max_length=255, null=True, blank=True)
    avatar_updated_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"profile:{self.user_id}"
