"""Versioned workbook-to-domain mapping definitions."""

from dataclasses import dataclass
import re
import unicodedata

from apps.actionplans.models import ActionPlan


MAPPING_VERSION = "2026.09"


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
            if self.plan_type in column.required_for
        )

    @property
    def headers(self) -> tuple[str, ...]:
        return tuple(column.header for column in self.columns)


COMMON_TARGETS = (
    ("objective", ("BILAN", "ADVANCEMENT", "PROJECT")),
    ("measure", ("BILAN", "ADVANCEMENT", "PROJECT")),
    ("description", ()),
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
    "Description",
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
    "الوصف",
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


def normalized_header(value: object) -> str:
    text = unicodedata.normalize("NFKD", str(value or ""))
    text = "".join(character for character in text if not unicodedata.combining(character))
    text = text.casefold().replace("’", "'").replace("–", "-")
    return re.sub(r"\s+", " ", text).strip(" :")


def header_target(language: str, value: object) -> str | None:
    header = normalized_header(value)
    if not header:
        return None
    if language == "ar":
        return _arabic_header_target(header)
    return _french_header_target(header)


def _french_header_target(header: str) -> str | None:
    if header == "objectif" or header.startswith("objectifs fixes"):
        return "objective"
    if "mesure" in header or header.startswith("programme d'action"):
        return "measure"
    if header.startswith("breve description") or header == "description":
        return "description"
    if header.startswith("taux") and (
        "realisation" in header or "avancement" in header
    ):
        return "progress_rate"
    if header.startswith("prevision"):
        return "forecast"
    if header.startswith("realisation"):
        return "realization"
    if header.startswith("observation"):
        return "observations"
    if header.startswith("indicateur"):
        return "indicator.label"
    if header.startswith("unite"):
        return "indicator.unit"
    if header.startswith("valeur cible"):
        return "indicator.target_value"
    if header.startswith("echeance"):
        return "deadline"
    return None


def _arabic_header_target(header: str) -> str | None:
    targets = {
        "الهدف": "objective",
        "التدبير": "measure",
        "الوصف": "description",
        "التوقع": "forecast",
        "الانجاز": "realization",
        "نسبة التقدم": "progress_rate",
        "الملاحظات": "observations",
        "الموشر": "indicator.label",
        "الوحدة": "indicator.unit",
        "القيمة المستهدفة": "indicator.target_value",
        "الاجل": "deadline",
    }
    return targets.get(header)
