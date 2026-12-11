import uuid

from django.conf import settings
from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.db import models
from django.db.models.functions import Lower
from django.utils import timezone


class Permission(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    codename = models.CharField(max_length=64, unique=True)
    name = models.CharField(max_length=150)
    description = models.CharField(max_length=255, blank=True, default="")

    def __str__(self):
        return self.codename


class Role(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField(max_length=32, unique=True)
    name = models.CharField(max_length=100)
    description = models.CharField(max_length=255, blank=True, default="")
    rank = models.PositiveSmallIntegerField()
    permissions = models.ManyToManyField(Permission, related_name="roles", blank=True)

    def __str__(self):
        return self.code


class UserManager(BaseUserManager):
    use_in_migrations = True

    def create_user(self, email, password=None, role="employee", **extra):
        from apps.employees.models import EmployeeProfile

        email = self.normalize_email(email).lower()
        if isinstance(role, str):
            role = Role.objects.get(code=role)
        profile_fields = ("department", "company", "branch", "position", "phone", "hire_date", "manager")
        profile_data = {k: extra.pop(k) for k in profile_fields if k in extra}
        user = self.model(email=email, role=role, **extra)
        user.set_password(password)
        user.save(using=self._db)
        EmployeeProfile.objects.create(user=user, **profile_data)
        return user

    def create_superuser(self, email, password=None, **extra):
        extra.setdefault("is_staff", True)
        extra.setdefault("is_superuser", True)
        extra.setdefault("must_change_password", False)
        return self.create_user(email, password, role="super_admin", **extra)


class AccountType(models.TextChoices):
    STAFF = "staff", "Сотрудник"
    PORTAL = "portal", "Портал (студент, родитель)"


class StaffManager(models.Manager):
    """Только внутренние пользователи. Доменный код ищет людей через `User.staff`."""

    def get_queryset(self):
        return super().get_queryset().filter(account_type=AccountType.STAFF)


class User(AbstractBaseUser, PermissionsMixin):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField(max_length=254, unique=True)
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    middle_name = models.CharField(max_length=100, blank=True, default="")
    role = models.ForeignKey(Role, on_delete=models.PROTECT, related_name="users")
    supervised_departments = models.ManyToManyField(
        "organizations.Department",
        through="accounts.UserDepartmentScope",
        through_fields=("user", "department"),
        related_name="supervisors",
        blank=True,
    )
    account_type = models.CharField(max_length=10, choices=AccountType.choices, default=AccountType.STAFF)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    email_notifications = models.BooleanField(default=True)
    must_change_password = models.BooleanField(default=True)
    deactivated_at = models.DateTimeField(null=True, blank=True)
    deactivated_by = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    date_joined = models.DateTimeField(default=timezone.now)

    objects = UserManager()  # все учётки: только аутентификация и уникальность email
    staff = StaffManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["first_name", "last_name"]

    class Meta:
        constraints = [
            models.UniqueConstraint(Lower("email"), name="uniq_user_email_lower"),
            # внешняя учётка не может получить доступ в Django admin
            models.CheckConstraint(
                condition=models.Q(account_type="staff") | models.Q(is_staff=False, is_superuser=False),
                name="portal_user_not_admin",
            ),
        ]
        ordering = ["last_name", "first_name"]

    def save(self, *args, **kwargs):
        if self.email:
            self.email = self.email.strip().lower()
        super().save(*args, **kwargs)

    @property
    def full_name(self):
        return f"{self.last_name} {self.first_name}".strip()

    @property
    def full_name_with_middle(self):
        return " ".join(p for p in (self.last_name, self.first_name, self.middle_name) if p)

    @property
    def is_portal(self):
        return self.account_type == AccountType.PORTAL

    def __str__(self):
        return self.email


class UserDepartmentScope(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="scopes")
    department = models.ForeignKey(
        "organizations.Department", on_delete=models.PROTECT, related_name="scopes"
    )
    granted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "department"], name="uniq_user_department_scope")
        ]
