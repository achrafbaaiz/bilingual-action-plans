# Excel Workbook Mapping

This document describes the supported workbook shape for deterministic imports.
Fixtures are sanitized and contain no production content.

Current mapping version: `2026.07`.

## French Workbook Structure

Representative French workbooks contain three sheets, one per plan type:

| Sheet | Domain plan type | Calendar meaning |
| --- | --- | --- |
| `Bilan N-1` | `BILAN` | Previous-year completed work |
| `Avancement N` | `ADVANCEMENT` | Current-year progress |
| `Projet N+1` | `PROJECT` | Next-year planned work |

### Header Layout

- Row 1 contains a title or contextual note and is ignored by the importer.
- Row 2 contains the canonical column headers.
- Data starts on row 3.
- Empty trailing rows are ignored.
- Totals or formulas after the data region are not imported.

### French Columns

| Header | Required | Domain target | Notes |
| --- | --- | --- | --- |
| `Objectif` | Yes | `ActionItem.objective` | May be merged vertically across repeated measures. |
| `Mesure` | Yes | `ActionItem.measure` | One row becomes one action item. |
| `Prevision` | Required for `PROJECT` | `ActionItem.forecast` | Optional for bilan and advancement sheets. |
| `Realisation` | Required for `BILAN` | `ActionItem.realization` | Preserves multiline text. |
| `Taux avancement` | Required for `ADVANCEMENT` | `ActionItem.progress_rate` | Accepts numeric values, `0.35`, or `35%`. |
| `Observations` | No | `ActionItem.observations` | Reviewer/source observations only. |
| `Indicateur` | Required for `PROJECT` | `Indicator.label` | A project row needs at least one indicator. |
| `Unite` | No | `Indicator.unit` | Imported only when an indicator exists. |
| `Valeur cible` | No | `Indicator.target_value` | Numeric target value. |
| `Echeance` | No | `ActionItem.deadline` | Date cell or ISO-like text. |

The corresponding code mapping lives in `apps.imports.mapping` and uses the
same target names shown above.

### Merged Cells And Formulas

- Vertically merged `Objectif` cells apply to the rows covered by the merge.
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
| `التدبير` | Yes | `ActionItem.measure` | One row becomes one action item. |
| `التوقع` | Required for `PROJECT` | `ActionItem.forecast` | Multiline text is preserved. |
| `الإنجاز` | Required for `BILAN` | `ActionItem.realization` | Required only for bilan. |
| `نسبة التقدم` | Required for `ADVANCEMENT` | `ActionItem.progress_rate` | Accepts Arabic-Indic digits and percent signs. |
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
