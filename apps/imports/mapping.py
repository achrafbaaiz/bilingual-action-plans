"""Versioned workbook-to-domain mapping definitions."""

from dataclasses import dataclass

from apps.actionplans.models import ActionPlan


MAPPING_VERSION = "2026.07"


@dataclass(frozen=True)
class ColumnMapping:
    header: str
    target: str
    required_for: tuple[str, ...] = ()


@dataclass(frozen=True)
class SheetMapping:
    language: str
    sheet_name: str
    plan_type: str
    header_row: int
    first_data_row: int
    columns: tuple[ColumnMapping, ...]

    @property
    def required_headers(self) -> tuple[str, ...]:
        return tuple(
            column.header
            for column in self.columns
            if not column.required_for or self.plan_type in column.required_for
        )

    @property
    def headers(self) -> tuple[str, ...]:
        return tuple(column.header for column in self.columns)


COMMON_TARGETS = (
    ("objective", ("BILAN", "ADVANCEMENT", "PROJECT")),
    ("measure", ("BILAN", "ADVANCEMENT", "PROJECT")),
    ("forecast", ("PROJECT",)),
    ("realization", ("BILAN",)),
    ("progress_rate", ("ADVANCEMENT",)),
    ("observations", ()),
    ("indicator.label", ("PROJECT",)),
    ("indicator.unit", ()),
    ("indicator.target_value", ()),
    ("deadline", ()),
)

FRENCH_HEADERS = (
    "Objectif",
    "Mesure",
    "Prevision",
    "Realisation",
    "Taux avancement",
    "Observations",
    "Indicateur",
    "Unite",
    "Valeur cible",
    "Echeance",
)

ARABIC_HEADERS = (
    "الهدف",
    "التدبير",
    "التوقع",
    "الإنجاز",
    "نسبة التقدم",
    "الملاحظات",
    "المؤشر",
    "الوحدة",
    "القيمة المستهدفة",
    "الأجل",
)

FRENCH_SHEETS = {
    "Bilan N-1": ActionPlan.PlanType.BILAN,
    "Avancement N": ActionPlan.PlanType.ADVANCEMENT,
    "Projet N+1": ActionPlan.PlanType.PROJECT,
}

ARABIC_SHEETS = {
    "حصيلة N-1": ActionPlan.PlanType.BILAN,
    "تتبع N": ActionPlan.PlanType.ADVANCEMENT,
    "مشروع N+1": ActionPlan.PlanType.PROJECT,
}


def build_columns(headers: tuple[str, ...]) -> tuple[ColumnMapping, ...]:
    return tuple(
        ColumnMapping(header=header, target=target, required_for=required_for)
        for header, (target, required_for) in zip(headers, COMMON_TARGETS, strict=True)
    )


WORKBOOK_MAPPINGS = {
    "fr": tuple(
        SheetMapping(
            language="fr",
            sheet_name=sheet_name,
            plan_type=plan_type,
            header_row=2,
            first_data_row=3,
            columns=build_columns(FRENCH_HEADERS),
        )
        for sheet_name, plan_type in FRENCH_SHEETS.items()
    ),
    "ar": tuple(
        SheetMapping(
            language="ar",
            sheet_name=sheet_name,
            plan_type=plan_type,
            header_row=2,
            first_data_row=3,
            columns=build_columns(ARABIC_HEADERS),
        )
        for sheet_name, plan_type in ARABIC_SHEETS.items()
    ),
}


def get_sheet_mapping(language: str, sheet_name: str) -> SheetMapping:
    for mapping in WORKBOOK_MAPPINGS[language]:
        if mapping.sheet_name == sheet_name:
            return mapping
    raise KeyError(f"Unsupported {language!r} sheet: {sheet_name}")
