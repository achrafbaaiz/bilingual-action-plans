# Excel Workbook Mapping

This document describes the supported workbook shape for deterministic imports.
Fixtures are sanitized and contain no production content.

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
