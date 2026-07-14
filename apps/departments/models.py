from django.db import models
from django.utils.translation import get_language
from django.utils.translation import gettext_lazy as _


class Department(models.Model):
    class Code(models.TextChoices):
        STUDIES = "STUDIES", _("Direction of Studies")
        RESEARCH = "RESEARCH", _("Direction of Research")
        CONTINUING_EDUCATION = "CONTINUING_EDUCATION", _(
            "Direction of Continuing Education"
        )
        GENERAL_SECRETARIAT = "GENERAL_SECRETARIAT", _("General Secretariat")

        # Legacy choices remain valid so existing installations keep their data.
        GENERAL = "GENERAL", _("General direction")
        HR = "HR", _("Human resources")
        FINANCE = "FINANCE", _("Finance and accounting")
        IT = "IT", _("Information systems")
        PLANNING = "PLANNING", _("Planning and studies")

    INSTITUTIONAL_CODES = (
        Code.STUDIES,
        Code.RESEARCH,
        Code.CONTINUING_EDUCATION,
        Code.GENERAL_SECRETARIAT,
    )

    CANONICAL_DEPARTMENTS = {
        Code.STUDIES: {
            "name_fr": "Direction des Etudes",
            "name_ar": "مديرية الدراسات",
        },
        Code.RESEARCH: {
            "name_fr": "Direction de la Recherche",
            "name_ar": "مديرية البحث العلمي",
        },
        Code.CONTINUING_EDUCATION: {
            "name_fr": "Direction de la Formation Continue",
            "name_ar": "مديرية التكوين المستمر",
        },
        Code.GENERAL_SECRETARIAT: {
            "name_fr": "Secretariat General",
            "name_ar": "الكتابة العامة",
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
                    code__in=[
                        "STUDIES",
                        "RESEARCH",
                        "CONTINUING_EDUCATION",
                        "GENERAL_SECRETARIAT",
                        "GENERAL",
                        "HR",
                        "FINANCE",
                        "IT",
                        "PLANNING",
                    ],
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
