# SpanAI Automation Platform Agent Guide

## Agent skills

### Issue tracker

Issues are tracked in GitHub Issues for `SpanAI-Automation/automation-platform`. See `docs/agents/issue-tracker.md`.

### Triage labels

Use the default mattpocock/skills triage vocabulary. See `docs/agents/triage-labels.md`.

### Domain docs

This repo uses a single-context domain model in `CONTEXT.md` with ADRs under `docs/adr/`. See `docs/agents/domain.md`.

## Engineering Rules

- Read `CONTEXT.md`, `DESIGN.md`, and `docs/enterprise-platform-blueprint.md` before changing platform behavior or UI.
- Treat this repo as the control plane. Business automation scripts live in `playwright-automations`.
- Keep machine-specific paths in environment variables only.
- Add tests for queueing, scheduling, run state, artifact handling, and UI/API behavior.
