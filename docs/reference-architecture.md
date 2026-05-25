# Reference Architecture Notes

This platform borrows proven shapes from mature open-source automation systems while staying small enough for the current local-first rollout.

## Projects Reviewed

- Apache Airflow: component separation across web UI, scheduler, metadata database, executor, workers, and DAG authoring. See https://airflow.apache.org/docs/apache-airflow/stable/core-concepts/overview.html
- Temporal: separation between orchestration state, task queues, and workers that execute business code. See https://docs.temporal.io/
- Kestra: enterprise workflow platform split across webserver, scheduler, executor, worker, and internal storage concepts. See https://kestra.io/docs
- n8n: visual automation product with main process, queue mode, workers, credentials, executions, and workflow catalog. See https://docs.n8n.io/hosting/scaling/queue-mode/

## Design Principles Adopted

### Control Plane

The web UI owns job discovery, catalog views, manual runs, future schedule editing, and operator-facing status. Business scripts stay in `playwright-automations`.

### Execution Plane

Runs are queued through a dispatcher, executed by workers, and protected by explicit resource locks. This mirrors the worker/queue split used by orchestration systems while keeping the first implementation local.

### State Store

SQLite is the local metadata database for runs, logs, manifests, and artifact references. This can later move to Postgres without changing the script package contract.

### Artifact Pipeline

Automation packages write manifests and artifacts. The platform reads those outputs into the artifact center and later delivery channels such as DingTalk.

### Delivery Channels

External push systems are adapters, not business script internals. DingTalk will be the first delivery adapter after credentials are provided.

## Current Implementation Mapping

| Enterprise concept | Current module |
| --- | --- |
| Control plane view models | `automation_platform/control_plane.py` |
| Web UI and API | `automation_platform/web.py` |
| Dispatcher and worker pool | `automation_platform/dispatcher.py` |
| Metadata store | `automation_platform/store.py` |
| Registry loader | `automation_platform/registry.py` |
| Runtime runner | `automation_platform/runner.py` |
| Business automation packages | `playwright-automations/packages/*` |
