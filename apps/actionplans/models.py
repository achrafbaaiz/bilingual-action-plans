from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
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
    closed_by = models.ForeignKey(
        "accounts.User",
        verbose_name=_("closed by"),
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="closed_plan_years",
    )
    closed_at = models.DateTimeField(_("closed at"), null=True, blank=True)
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


class ActionPlan(models.Model):
    class PlanType(models.TextChoices):
        BILAN = "BILAN", _("Previous-year bilan")
        ADVANCEMENT = "ADVANCEMENT", _("Current-year advancement")
        PROJECT = "PROJECT", _("Next-year project")

    class Status(models.TextChoices):
        DRAFT = "DRAFT", _("Draft")
        SUBMITTED = "SUBMITTED", _("Submitted")
        VALIDATED = "VALIDATED", _("Validated")
        RETURNED = "RETURNED", _("Returned")
        ARCHIVED = "ARCHIVED", _("Archived")

    plan_year = models.ForeignKey(
        PlanYear,
        verbose_name=_("plan year"),
        on_delete=models.PROTECT,
        related_name="action_plans",
    )
    department = models.ForeignKey(
        "departments.Department",
        verbose_name=_("department"),
        on_delete=models.PROTECT,
        related_name="action_plans",
    )
    plan_type = models.CharField(
        _("plan type"),
        max_length=32,
        choices=PlanType.choices,
    )
    status = models.CharField(
        _("status"),
        max_length=32,
        choices=Status.choices,
        default=Status.DRAFT,
    )
    submitted_by = models.ForeignKey(
        "accounts.User",
        verbose_name=_("submitted by"),
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="submitted_action_plans",
    )
    submitted_at = models.DateTimeField(_("submitted at"), null=True, blank=True)
    validated_by = models.ForeignKey(
        "accounts.User",
        verbose_name=_("validated by"),
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="validated_action_plans",
    )
    validated_at = models.DateTimeField(_("validated at"), null=True, blank=True)
    return_reason = models.TextField(_("return reason"), blank=True)
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        ordering = ["-plan_year__current_year", "department__code", "plan_type"]
        constraints = [
            models.UniqueConstraint(
                fields=["plan_year", "department", "plan_type"],
                name="actionplans_actionplan_unique_cycle_department_type",
            ),
        ]
        verbose_name = _("action plan")
        verbose_name_plural = _("action plans")

    def __str__(self) -> str:
        return f"{self.department} - {self.plan_year} - {self.get_plan_type_display()}"

    def clean(self):
        super().clean()
        if self.submitted_at and self.submitted_by is None:
            raise ValidationError(
                {"submitted_by": _("Submitted plans must record a submitter.")},
            )
        if self.validated_at and self.validated_by is None:
            raise ValidationError(
                {"validated_by": _("Validated plans must record a validator.")},
            )
        if self.plan_year_id and self.plan_type:
            expected_year = self.expected_calendar_year
            if expected_year < 1999 or expected_year > 2101:
                raise ValidationError(
                    {"plan_type": _("Plan type produces an unsupported calendar year.")},
                )

    @property
    def expected_calendar_year(self) -> int:
        if self.plan_type == self.PlanType.BILAN:
            return self.plan_year.previous_year
        if self.plan_type == self.PlanType.PROJECT:
            return self.plan_year.next_year
        return self.plan_year.current_year

    def validate_ready_for_submission(self) -> None:
        errors = {}
        items = list(self.items.prefetch_related("indicators", "measures"))

        if not items:
            errors["items"] = _("Add at least one action item before submission.")

        for item in items:
            item_errors = item.submission_errors()
            for field, messages in item_errors.items():
                errors.setdefault(field, []).extend(messages)

        if errors:
            raise ValidationError(errors)


class ActionItem(models.Model):
    class TrackingCategory(models.TextChoices):
        STUDENT_ENROLLMENT = "STUDENT_ENROLLMENT", _("Student enrollment")
        ACADEMIC_CALENDAR = "ACADEMIC_CALENDAR", _("Academic calendar")
        PEDAGOGICAL_VALIDATION = "PEDAGOGICAL_VALIDATION", _(
            "Pedagogical validation"
        )
        GRADES = "GRADES", _("Grades and results")
        RESEARCH_GRANT = "RESEARCH_GRANT", _("Research grant funding")
        RESEARCH_MILESTONE = "RESEARCH_MILESTONE", _("Research project milestone")
        PHD_TRACKING = "PHD_TRACKING", _("PhD tracking")
        PUBLICATION = "PUBLICATION", _("Scientific publication")
        TRAINEE_REGISTRATION = "TRAINEE_REGISTRATION", _(
            "Professional trainee registration"
        )
        CORPORATE_PARTNERSHIP = "CORPORATE_PARTNERSHIP", _(
            "Corporate partnership"
        )
        PROGRAM_BILLING = "PROGRAM_BILLING", _("Program billing")
        CONTINUING_PROGRAM = "CONTINUING_PROGRAM", _(
            "Continuing education program"
        )
        BUDGET = "BUDGET", _("Budget consumption")
        HUMAN_RESOURCES = "HUMAN_RESOURCES", _("Human resources")
        FACILITIES = "FACILITIES", _("Facility management")
        ADMINISTRATION = "ADMINISTRATION", _("Administrative tracking")
        OTHER = "OTHER", _("Other")

    action_plan = models.ForeignKey(
        ActionPlan,
        verbose_name=_("action plan"),
        on_delete=models.CASCADE,
        related_name="items",
    )
    category = models.CharField(
        _("tracking category"),
        max_length=48,
        choices=TrackingCategory.choices,
        default=TrackingCategory.OTHER,
    )
    responsible = models.ForeignKey(
        "accounts.User",
        verbose_name=_("responsible person"),
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="responsible_action_items",
    )
    order = models.PositiveIntegerField(_("order"), default=1)
    objective = models.TextField(_("objective"))
    measure = models.TextField(
        _("measure summary"),
        blank=True,
        help_text=_("Automatically maintained from the action measures."),
    )
    forecast = models.TextField(_("forecast"), blank=True)
    realization = models.TextField(_("realization"), blank=True)
    progress_rate = models.DecimalField(
        _("objective progress rate"),
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[
            MinValueValidator(0),
            MaxValueValidator(999.99),
        ],
        help_text=_(
            "Overall objective percentage. Values above 100 indicate overachievement."
        ),
    )
    measure_progress_rate = models.DecimalField(
        _("measure progress rate"),
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[
            MinValueValidator(0),
            MaxValueValidator(999.99),
        ],
        help_text=_("Automatically maintained as the average measure progress."),
    )
    observations = models.TextField(_("observations"), blank=True)
    description = models.TextField(_("brief description"), blank=True)
    deadline = models.DateField(_("deadline"), null=True, blank=True)
    budget_amount = models.DecimalField(
        _("budget amount"),
        max_digits=14,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(0)],
    )
    source_row_number = models.PositiveIntegerField(
        _("source row number"),
        null=True,
        blank=True,
    )
    carried_from = models.ForeignKey(
        "self",
        verbose_name=_("carried from"),
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="carried_forward_items",
    )
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        ordering = ["action_plan", "order", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["action_plan", "order"],
                name="actionplans_actionitem_unique_order_per_plan",
            ),
        ]
        verbose_name = _("action item")
        verbose_name_plural = _("action items")

    def __str__(self) -> str:
        return f"{self.order}. {self.objective[:80]}"

    @property
    def effective_measure_progress_rate(self):
        measure_rates = [
            measure.progress_rate
            for measure in self.measures.all()
            if measure.progress_rate is not None
        ]
        if measure_rates:
            return sum(measure_rates, Decimal("0")) / Decimal(len(measure_rates))
        if self.measure_progress_rate is not None:
            return self.measure_progress_rate
        return self.progress_rate

    @property
    def measure_summary(self) -> str:
        descriptions = [
            measure.description.strip()
            for measure in self.measures.all()
            if measure.description.strip()
        ]
        if descriptions:
            return "\n".join(descriptions)
        return self.measure

    def synchronize_measure_summary(self) -> None:
        measures = list(self.measures.all())
        if not measures:
            return
        rates = [
            measure.progress_rate
            for measure in measures
            if measure.progress_rate is not None
        ]
        average = None
        if rates:
            average = (
                sum(rates, Decimal("0")) / Decimal(len(rates))
            ).quantize(Decimal("0.01"))
        self.measure = "\n".join(measure.description for measure in measures)
        self.measure_progress_rate = average
        self.save(
            update_fields=["measure", "measure_progress_rate", "updated_at"]
        )

    def submission_errors(self) -> dict[str, list[str]]:
        errors: dict[str, list[str]] = {}

        if not self.objective.strip():
            errors.setdefault("objective", []).append(
                _("Action item %(order)s requires an objective.")
                % {"order": self.order},
            )
        measures = list(self.measures.all())
        if not measures and not self.measure.strip():
            errors.setdefault("measure", []).append(
                _("Action item %(order)s requires a measure.")
                % {"order": self.order},
            )

        plan_type = self.action_plan.plan_type
        if plan_type == ActionPlan.PlanType.BILAN and not self.realization.strip():
            errors.setdefault("realization", []).append(
                _("Bilan action item %(order)s requires a realization.")
                % {"order": self.order},
            )
        if (
            plan_type == ActionPlan.PlanType.ADVANCEMENT
            and self.progress_rate is None
        ):
            errors.setdefault("progress_rate", []).append(
                _("Advancement action item %(order)s requires a progress rate.")
                % {"order": self.order},
            )
        if plan_type == ActionPlan.PlanType.ADVANCEMENT:
            missing_measure_progress = [
                measure.order
                for measure in measures
                if measure.progress_rate is None
            ]
            if missing_measure_progress:
                errors.setdefault("measure_progress", []).append(
                    _(
                        "Action item %(item_order)s has measures without progress: "
                        "%(measure_orders)s."
                    )
                    % {
                        "item_order": self.order,
                        "measure_orders": ", ".join(
                            str(order) for order in missing_measure_progress
                        ),
                    },
                )
            elif (
                not measures
                and self.measure_progress_rate is None
                and self.progress_rate is None
            ):
                errors.setdefault("measure_progress", []).append(
                    _("Advancement action item %(order)s requires measure progress.")
                    % {"order": self.order},
                )
        if plan_type == ActionPlan.PlanType.PROJECT:
            if not self.forecast.strip():
                errors.setdefault("forecast", []).append(
                    _("Project action item %(order)s requires a forecast.")
                    % {"order": self.order},
                )
            if not self.indicators.exists():
                errors.setdefault("indicators", []).append(
                    _("Project action item %(order)s requires at least one indicator.")
                    % {"order": self.order},
                )

        return errors


class ActionMeasure(models.Model):
    action_item = models.ForeignKey(
        ActionItem,
        verbose_name=_("action item"),
        on_delete=models.CASCADE,
        related_name="measures",
    )
    order = models.PositiveIntegerField(_("order"), default=1)
    description = models.TextField(_("measure"))
    progress_rate = models.DecimalField(
        _("measure progress"),
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(0), MaxValueValidator(999.99)],
        help_text=_("Values above 100 indicate that the target was exceeded."),
    )
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        ordering = ["action_item", "order", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["action_item", "order"],
                name="actionplans_measure_unique_order_per_item",
            ),
        ]
        verbose_name = _("action measure")
        verbose_name_plural = _("action measures")

    def __str__(self) -> str:
        return f"{self.order}. {self.description[:80]}"


class ActionItemExtraField(models.Model):
    action_item = models.ForeignKey(
        ActionItem,
        verbose_name=_("action item"),
        on_delete=models.CASCADE,
        related_name="extra_fields",
    )
    label = models.CharField(_("field name"), max_length=120)
    value = models.TextField(_("field value"))
    order = models.PositiveIntegerField(_("order"), default=1)
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        ordering = ["action_item", "order", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["action_item", "order"],
                name="actionplans_extrafield_unique_order_per_item",
            ),
        ]
        verbose_name = _("additional field")
        verbose_name_plural = _("additional fields")

    def __str__(self) -> str:
        return self.label


class Indicator(models.Model):
    class ValueType(models.TextChoices):
        NUMERIC = "NUMERIC", _("Numeric")
        TEXT = "TEXT", _("Text")

    action_item = models.ForeignKey(
        ActionItem,
        verbose_name=_("action item"),
        on_delete=models.CASCADE,
        related_name="indicators",
    )
    label = models.CharField(_("label"), max_length=255)
    value_type = models.CharField(
        _("value type"),
        max_length=16,
        choices=ValueType.choices,
        default=ValueType.NUMERIC,
    )
    unit = models.CharField(_("unit"), max_length=64, blank=True)
    baseline_value = models.DecimalField(
        _("baseline value"),
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
    )
    target_value = models.DecimalField(
        _("target value"),
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
    )
    achieved_value = models.DecimalField(
        _("achieved value"),
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
    )
    text_value = models.TextField(_("text value"), blank=True)
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        ordering = ["action_item", "id"]
        verbose_name = _("indicator")
        verbose_name_plural = _("indicators")

    def __str__(self) -> str:
        return self.label

    def clean(self):
        super().clean()
        if self.value_type == self.ValueType.TEXT and not self.text_value.strip():
            raise ValidationError(
                {"text_value": _("Text indicators require a text value.")},
            )


class ActionPlanComment(models.Model):
    action_plan = models.ForeignKey(
        ActionPlan,
        verbose_name=_("action plan"),
        on_delete=models.CASCADE,
        related_name="comments",
    )
    author = models.ForeignKey(
        "accounts.User",
        verbose_name=_("author"),
        on_delete=models.PROTECT,
        related_name="action_plan_comments",
    )
    body = models.TextField(_("comment"))
    resolved = models.BooleanField(_("resolved"), default=False)
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        ordering = ["created_at", "id"]
        verbose_name = _("action plan comment")
        verbose_name_plural = _("action plan comments")

    def __str__(self) -> str:
        return self.body[:80]


class ApprovalRequest(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDING", _("Pending")
        APPROVED = "APPROVED", _("Approved")
        REJECTED = "REJECTED", _("Rejected")
        CANCELLED = "CANCELLED", _("Cancelled")

    action_item = models.ForeignKey(
        ActionItem,
        verbose_name=_("action item"),
        on_delete=models.CASCADE,
        related_name="approval_requests",
    )
    requested_by = models.ForeignKey(
        "accounts.User",
        verbose_name=_("requested by"),
        on_delete=models.PROTECT,
        related_name="requested_approvals",
    )
    reason = models.TextField(_("approval reason"))
    status = models.CharField(
        _("status"),
        max_length=16,
        choices=Status.choices,
        default=Status.PENDING,
    )
    reviewed_by = models.ForeignKey(
        "accounts.User",
        verbose_name=_("reviewed by"),
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="reviewed_approvals",
    )
    review_comment = models.TextField(_("review comment"), blank=True)
    reviewed_at = models.DateTimeField(_("reviewed at"), null=True, blank=True)
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["action_item"],
                condition=models.Q(status="PENDING"),
                name="actionplans_one_pending_approval_per_item",
            ),
        ]
        verbose_name = _("approval request")
        verbose_name_plural = _("approval requests")

    def __str__(self) -> str:
        return f"{self.action_item} - {self.get_status_display()}"


class Notification(models.Model):
    recipient = models.ForeignKey(
        "accounts.User",
        verbose_name=_("recipient"),
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    title = models.CharField(_("title"), max_length=255)
    body = models.TextField(_("message"))
    link = models.CharField(_("link"), max_length=500, blank=True)
    read_at = models.DateTimeField(_("read at"), null=True, blank=True)
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        verbose_name = _("notification")
        verbose_name_plural = _("notifications")

    def __str__(self) -> str:
        return self.title


class AuditEvent(models.Model):
    class EventType(models.TextChoices):
        CREATED = "CREATED", _("Created")
        UPDATED = "UPDATED", _("Updated")
        SUBMITTED = "SUBMITTED", _("Submitted")
        VALIDATED = "VALIDATED", _("Validated")
        RETURNED = "RETURNED", _("Returned")
        APPROVAL_REQUESTED = "APPROVAL_REQUESTED", _("Approval requested")
        APPROVAL_CANCELLED = "APPROVAL_CANCELLED", _("Approval cancelled")
        APPROVED = "APPROVED", _("Approved")
        REJECTED = "REJECTED", _("Rejected")
        ROLLED_OVER = "ROLLED_OVER", _("Rolled over")

    actor = models.ForeignKey(
        "accounts.User",
        verbose_name=_("actor"),
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="audit_events",
    )
    department = models.ForeignKey(
        "departments.Department",
        verbose_name=_("department"),
        on_delete=models.PROTECT,
        related_name="audit_events",
    )
    action_plan = models.ForeignKey(
        ActionPlan,
        verbose_name=_("action plan"),
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="audit_events",
    )
    action_item = models.ForeignKey(
        ActionItem,
        verbose_name=_("action item"),
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="audit_events",
    )
    event_type = models.CharField(
        _("event type"),
        max_length=32,
        choices=EventType.choices,
    )
    description = models.TextField(_("description"))
    changes = models.JSONField(_("changes"), default=dict, blank=True)
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        verbose_name = _("audit event")
        verbose_name_plural = _("audit events")

    def __str__(self) -> str:
        return self.description[:100]

    @property
    def change_rows(self):
        from apps.actionplans.audit import audit_change_rows

        return audit_change_rows(self)
