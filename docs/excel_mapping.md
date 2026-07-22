# Excel Workbook Mapping

This document describes the supported workbook shape for deterministic imports.
Fixtures are sanitized and contain no production content.

Current mapping version: `2026.09`.

## French Workbook Structure

Representative French workbooks contain three sheets, one per plan type:

| Sheet | Domain plan type | Calendar meaning |
| --- | --- | --- |
| `Bilan N-1` | `BILAN` | Previous-year completed work |
| `Avancement N` | `ADVANCEMENT` | Current-year progress |
| `Projet N+1` | `PROJECT` | Next-year planned work |

Calendar-year sheet names such as `Bilan 2025`, `Avancement 2026`, and
`Projet 2027` are detected from the selected plan type. The importer therefore
accepts both the canonical template names above and the institution's dated
workbooks.

### Header Layout

- Row 1 contains a title or contextual note and is ignored by the importer.
- The importer scans the first 20 rows for the required column headers.
- Data starts after the detected header row, including vertically merged
  two-row headers.
- Empty trailing rows are ignored.
- Totals or formulas after the data region are not imported.

### French Columns

| Header | Required | Domain target | Notes |
| --- | --- | --- | --- |
| `Objectif` | Yes | `ActionItem.objective` | May be merged vertically across repeated measures. |
| `Mesure` | Yes | `ActionMeasure.description` | Repeated rows under the same objective become ordered measures of one action. |
| `Brève description` | No | `ActionItem.description` | Recognized in dated advancement workbooks. |
| `Prevision` | Required for `PROJECT` | `ActionItem.forecast` | Optional for bilan and advancement sheets. |
| `Realisation` | Required for `BILAN` | `ActionItem.realization` | Preserves multiline text. |
| `Taux avancement` | Required for `ADVANCEMENT` | `ActionMeasure.progress_rate` | Stored for each measure. Excel percentage cells preserve overachievement such as `150%`. |
| `Observations` | No | `ActionItem.observations` | Reviewer/source observations only. |
| `Indicateur` | Required for `PROJECT` | `Indicator.label` | A project row needs at least one indicator. |
| `Unite` | No | `Indicator.unit` | Imported only when an indicator exists. |
| `Valeur cible` | No | `Indicator.target_value` | Numeric target value. |
| `Echeance` | No | `ActionItem.deadline` | Date cell or ISO-like text. |

The corresponding code mapping lives in `apps.imports.mapping` and uses the
same target names shown above.

### Manual Form Alignment

The normal action form follows the same institutional columns. Beyond the
cycle, action year, and administrator-only department selector required to
classify the record, users enter the objective, an optional action
date/deadline, one or more measures with their progress, and the fields relevant
to the selected period:

- Avancement: brief description and observations.
- Bilan: tracking indicator, realization, and observations.
- Projet: tracking indicator, forecast, and observations.

The objective progress shown in dashboards is calculated from the recorded
measure progress instead of being entered a second time. Nonstandard data stays
available through ordered custom fields. Legacy category, responsible person,
budget, and detailed KPI values remain stored when present but are not part of
routine workbook-aligned entry. A tracking indicator may be saved
from its workbook label before numeric target or achieved values are known.

### Consolidated Report Export

The normal `/reports/` workflow asks for one real-year document and opens a
single print preview containing every direction visible to the signed-in user.
The Bilan, Avancement, and Projet columns, merged objective cells, and ordered
measure rows follow the supplied institutional workbook. Direction managers
and administrators receive the institution-wide document; restricted roles
remain scoped through the shared action-plan visibility query.

The aggregate `/reports/action-plans.xlsx` endpoint remains available for
period-specific or three-sheet exports. It preserves numeric percentages,
formula-safe text, direction separators, ordered custom fields, and Arabic
right-to-left worksheet display. The former public per-action workbook route
and action-detail download are intentionally not part of the user workflow.

### Merged Cells And Formulas

- Vertically merged `Objectif` cells apply to the rows covered by the merge.
- Consecutive rows sharing that objective are imported as one action with
  several ordered measures. The action-level progress is their average.
- Header variants used by the institutional workbook are recognized, including
  `Mesures prises`, `Mesures et actions opérationnelles`,
  `Programme d'action`, `Taux de réalisation`, and plural objective labels.
- Formula cells are read through their cached workbook value when available.
- Formula-only total rows are outside the import region and ignored.

### Sanitized Fixture

`apps/imports/tests/fixtures/french_action_plan.xlsx` captures this structure with
synthetic objectives, measures, percentages, a merged objective, and one formula
total row that import code must ignore.

## Open Questions

- Whether future source workbooks include department metadata in fixed cells or
  rely entirely on the upload form context.
- Whether numeric percentage values should be rounded or preserved with two
  decimals when source precision is higher.

## Arabic Workbook Structure

Arabic workbooks mirror the French domain model but use Arabic sheet names,
right-to-left sheet layout, and Arabic headers. The supported sheet set is:

| Sheet | Domain plan type | Calendar meaning |
| --- | --- | --- |
| `حصيلة N-1` | `BILAN` | Previous-year completed work |
| `تتبع N` | `ADVANCEMENT` | Current-year progress |
| `مشروع N+1` | `PROJECT` | Next-year planned work |

### Arabic Header Layout

- Row 1 contains a contextual title and is ignored.
- Row 2 contains the canonical Arabic headers.
- Data starts on row 3.
- Sheets should have right-to-left view enabled, but import logic relies on
  header labels rather than visual column direction.

### Arabic Columns

| Header | Required | Domain target | Notes |
| --- | --- | --- | --- |
| `الهدف` | Yes | `ActionItem.objective` | May be merged vertically. |
| `التدبير` | Yes | `ActionMeasure.description` | Repeated rows for one objective become ordered measures of one action. |
| `التوقع` | Required for `PROJECT` | `ActionItem.forecast` | Multiline text is preserved. |
| `الإنجاز` | Required for `BILAN` | `ActionItem.realization` | Required only for bilan. |
| `نسبة التقدم` | Required for `ADVANCEMENT` | `ActionMeasure.progress_rate` | Stored separately for every measure. |
| `الملاحظات` | No | `ActionItem.observations` | Source observations. |
| `المؤشر` | Required for `PROJECT` | `Indicator.label` | A project row needs an indicator. |
| `الوحدة` | No | `Indicator.unit` | Imported only when an indicator exists. |
| `القيمة المستهدفة` | No | `Indicator.target_value` | Numeric target value. |
| `الأجل` | No | `ActionItem.deadline` | Date cell or ISO-like text. |

The Arabic mapping uses the same domain target names as the French mapping so
normalization and validation can be shared across languages.

### Arabic-Specific Parsing Notes

- Arabic-Indic digits are normalized before numeric parsing.
- Both `%` and `٪` are accepted for percentages.
- Header matching is exact after trimming whitespace.
- Imported text is not translated; user-provided Arabic content is preserved.

### Sanitized Fixture

`apps/imports/tests/fixtures/arabic_action_plan.xlsx` captures Arabic headers,
RTL sheet view, Arabic-Indic percentage text, and a merged objective.
