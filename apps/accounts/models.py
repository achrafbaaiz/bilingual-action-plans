from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils.translation import gettext_lazy as _


class User(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = "ADMIN", _("Administrator")
        DIRECTION_MANAGER = "DIRECTION_MANAGER", _("Direction manager")
        CONTRIBUTOR = "CONTRIBUTOR", _("Contributor")
        VIEWER = "VIEWER", _("Viewer")

    role = models.CharField(
        _("role"),
        max_length=32,
        choices=Role.choices,
        default=Role.VIEWER,
    )
    department = models.ForeignKey(
        "departments.Department",
        verbose_name=_("department"),
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="users",
    )

    class Meta:
        verbose_name = _("user")
        verbose_name_plural = _("users")

    @property
    def is_application_admin(self) -> bool:
        return self.role == self.Role.ADMIN or self.is_superuser
