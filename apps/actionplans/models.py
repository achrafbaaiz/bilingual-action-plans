from django.core.exceptions import ValidationError
from django.db import models
from django.utils.translation import gettext_lazy as _


class PlanYear(models.Model):
    current_year = models.PositiveSmallIntegerField(
        _("current year"),
        unique=True,
        help_text=_("Reference year N for N-1 bilan, N advancement, and N+1 project."),
    )
    active = models.BooleanField(_("active"), default=True)
    closed = models.BooleanField(_("closed"), default=False)
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        ordering = ["-current_year"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(current_year__gte=2000)
                & models.Q(current_year__lte=2100),
                name="actionplans_planyear_year_range",
            ),
            models.CheckConstraint(
                condition=~(models.Q(active=True) & models.Q(closed=True)),
                name="actionplans_planyear_not_active_and_closed",
            ),
        ]
        verbose_name = _("plan year")
        verbose_name_plural = _("plan years")

    def __str__(self) -> str:
        return str(self.current_year)

    @property
    def previous_year(self) -> int:
        return self.current_year - 1

    @property
    def next_year(self) -> int:
        return self.current_year + 1

    def clean(self):
        super().clean()
        if self.current_year < 2000 or self.current_year > 2100:
            raise ValidationError(
                {"current_year": _("Current year must be between 2000 and 2100.")},
            )
        if self.active and self.closed:
            raise ValidationError(
                {"closed": _("A closed planning cycle cannot remain active.")},
            )
