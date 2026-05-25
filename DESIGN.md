# Design System - SpanAI Automation Platform

## Product Context

- **What this is:** An enterprise operations console for managing SpanAI automation scripts, starting with Playwright finance exports and expanding to realtime, T-1, and other business workflows.
- **Who it is for:** Finance, operations, data, and engineering teammates who need to run, schedule, inspect, and troubleshoot many automation jobs.
- **Project type:** Internal enterprise dashboard and workflow control plane.

## Aesthetic Direction

- **Direction:** Enterprise operations console.
- **Decoration level:** Minimal and functional.
- **Mood:** Calm, precise, trustworthy, and dense enough for repeated daily use.
- **Design principle:** The first screen should answer: what can run, what is running, what failed, what file was produced, and what needs attention.

## Typography

- **Display:** Fira Sans, 600-700 weight, for page titles and major counters.
- **Body:** Fira Sans, 400-500 weight, for forms, tables, and navigation.
- **Data/Tables:** Fira Code or JetBrains Mono with tabular numbers for run IDs, timestamps, durations, and file paths.
- **Code/Logs:** JetBrains Mono or Fira Code.
- **Loading:** Prefer self-hosted fonts in production; Google Fonts is acceptable for local prototype use.

## Color

- **Approach:** Restrained neutral system with purposeful status colors.
- **Primary:** `#1E40AF` for primary actions and selected navigation.
- **Secondary:** `#0F766E` for verified/successful operational states.
- **Accent:** `#B45309` for attention, schedules, and queued/running states.
- **Background:** `#F8FAFC`.
- **Surface:** `#FFFFFF`.
- **Text:** `#111827`.
- **Muted text:** `#64748B`.
- **Border:** `#D8DEE8`.
- **Semantic success:** `#067647`.
- **Semantic warning:** `#B54708`.
- **Semantic error:** `#B42318`.
- **Semantic info:** `#175CD3`.

## Spacing

- **Base unit:** 4px.
- **Density:** Compact by default; use comfortable spacing only on setup or empty-state screens.
- **Scale:** 4, 8, 12, 16, 20, 24, 32, 40.

## Layout

- **Primary shell:** Left navigation plus content area for desktop. Top navigation is acceptable only for the local prototype.
- **Dashboard:** KPI strip, worker slots, queue depth, exception queue, running jobs, recent artifacts, and environment health.
- **Jobs:** Filterable table grouped by category, owner, runtime, resource locks, and schedule.
- **Run detail:** Phase timeline first, then log stream, manifest, artifacts, retries, resource locks, and raw environment context.
- **Artifacts:** Table/list view with file type, platform, week range, size, validation status, retention status, and download action.
- **Environment:** CDP status, Chrome profile status, conda status, output permissions, and worker pool capacity.
- **Max content width:** 1440px for dense operation screens.
- **Border radius:** 4px for tables/inputs, 6px for panels, 999px only for status pills.

## Interaction

- **Run action:** Requires visible job status, runtime, and target environment before execution.
- **Parallel jobs:** Show worker slot usage and resource locks before allowing more jobs.
- **Long-running jobs:** Never rely on a frozen spinner; show phases such as queued, submitting, polling, downloading, validating, delivered.
- **Downloads:** Treat export generation and file retrieval as separate phases.
- **Errors:** Show root cause summary first, then full logs.
- **Tables:** Wide tables must sit in an `overflow-x` container on narrow screens.
- **Async states:** Loading, polling, queued, blocked, and retrying states must be text-visible, not color-only.

## Motion

- **Approach:** Minimal-functional.
- **Duration:** 120-180ms for hover/focus, 180-240ms for panel transitions.
- **Reduced motion:** Required; live status updates should not flash.

## Accessibility

- Do not rely on color alone for status.
- Every table action must have visible text or accessible label.
- Focus states must be visible.
- All file/download links must include filename text.
- Logs must be selectable and readable with monospace contrast.
- Error summaries should use `role="alert"` or equivalent when the UI becomes interactive.

## Decisions Log

| Date | Decision | Rationale |
| --- | --- | --- |
| 2026-05-25 | Use an enterprise operations console direction | The product is an internal control plane, not a marketing site. |
| 2026-05-25 | Keep machine paths out of design and UI copy | The platform must be deployable by teammates on different machines. |
| 2026-05-25 | Model downloads as phases | Large exports should not block unrelated automation work. |
