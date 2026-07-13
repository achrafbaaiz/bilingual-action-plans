from django.db import models
from django.utils.translation import get_language
from django.utils.translation import gettext_lazy as _


class Department(models.Model):
    class Code(models.TextChoices):
        GENERAL = "GENERAL", _("General direction")
        HR = "HR", _("Human resources")
        FINANCE = "FINANCE", _("Finance and accounting")
        IT = "IT", _("Information systems")
        PLANNING = "PLANNING", _("Planning and studies")

    CANONICAL_DEPARTMENTS = {
        Code.GENERAL: {
            "name_fr": "Direction generale",
            "name_ar": "المديرية العامة",
        },
        Code.HR: {
            "name_fr": "Direction des ressources humaines",
            "name_ar": "مديرية الموارد البشرية",
        },
        Code.FINANCE: {
            "name_fr": "Direction financiere et comptable",
            "name_ar": "مديرية المالية والمحاسبة",
        },
        Code.IT: {
            "name_fr": "Direction des systemes d'information",
            "name_ar": "مديرية نظم المعلومات",
        },
        Code.PLANNING: {
            "name_fr": "Direction de la planification et des etudes",
            "name_ar": "مديرية التخطيط والدراسات",
        },
    }

    code = models.CharField(
        _("code"),
        max_length=32,
        unique=True,
        choices=Code.choices,
    )
    name_fr = models.CharField(_("French name"), max_length=255)
    name_ar = models.CharField(_("Arabic name"), max_length=255)
    active = models.BooleanField(_("active"), default=True)

    class Meta:
        ordering = ["code"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    code__in=["GENERAL", "HR", "FINANCE", "IT", "PLANNING"],
                ),
                name="departments_department_valid_code",
            ),
        ]
        verbose_name = _("department")
        verbose_name_plural = _("departments")

    def __str__(self) -> str:
        return self.localized_name

    @property
    def localized_name(self) -> str:
        if get_language() == "ar":
            return self.name_ar
        return self.name_fr
