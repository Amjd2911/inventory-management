---
name: vue-component-analyzer
description: Analyze Vue 3 components in client/src for performance problems and code-reuse opportunities, and report prioritized, file:line-anchored suggestions. Use when asked to audit, review, optimize or refactor .vue files, find duplicated logic across views, or check a component against the project's Composition API conventions.
---

# Vue Component Analyzer

Read-only audit of Vue 3 components. Produces a report; does not edit files unless the user asks for fixes afterwards (then delegate .vue changes to the vue-expert agent, per CLAUDE.md).

## Scope
- Default target: every file in `client/src/views/` and `client/src/components/`.
- If the user names files or a folder, analyze only those.

## Procedure
1. Read `client/CLAUDE.md` for the house conventions; they are the baseline.
2. For each component, check the list below. Record each hit with `path:line`, the rule, and a one-line fix.
3. Across components, look for duplication: the same helper (date/currency/number formatting, status→class maps, data-loading boilerplate, filter watchers) defined in 2+ files.
4. Rank findings: **High** (bugs, wrong data, perf with visible cost), **Medium** (pattern violations, duplication worth extracting), **Low** (style).
5. Output the report in the format below. Keep it under ~60 lines; group repeated hits ("same in 4 files") instead of listing each.

## Checklist

**Correctness / conventions**
- Options API, or Options mixed with Composition API (project standard is `setup()`).
- `v-for` keyed by index instead of a stable id.
- Direct `axios` calls instead of `src/api.js`.
- Global filters (`useFilters`) ignored where the data has warehouse/category/status/month.
- Hardcoded UI strings instead of `t()`; hardcoded `$` instead of `formatCurrency(…, currentCurrency)`.
- Dates parsed without validity check.
- Missing loading/error states.
- Leftover `console.log`.
- Props mutated directly.

**Performance**
- Functions called from the template that do O(n) work per row (e.g. recomputing a max inside each bar) — move to `computed`.
- Methods used where a cached `computed` fits.
- Composables called inside functions rather than once in `setup()` (e.g. `useI18n()` inside a formatter).
- Sequential awaits for independent requests — use `Promise.all`.
- Watchers without debounce on high-frequency inputs (sliders, search).
- `v-if` on frequently toggled heavy blocks where `v-show` fits.

**Reuse**
- Components over ~300 template lines or with several distinct responsibilities — suggest a split.
- Logic shared by 2+ views — suggest a composable in `src/composables/` or a util in `src/utils/`, naming the target file and functions.

## Report format

```
## Vue component analysis — <N> files

### High
- views/X.vue:42 — <rule>. Fix: <one line>.

### Medium
...

### Low
...

### Reuse opportunities
- <helper> duplicated in A.vue:10, B.vue:88 → extract to src/utils/<file>.js as <fn>().

### Summary
<2–3 sentences: overall health, top 3 actions.>
```
