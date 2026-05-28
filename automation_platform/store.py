from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable


@dataclass(frozen=True)
class RunRecord:
    id: int
    job_id: str
    status: str
    created_at: str
    started_at: str | None = None
    finished_at: str | None = None
    return_code: int | None = None
    log_file: str | None = None
    manifest_path: str | None = None
    artifacts: list[str] | None = None
    error: str | None = None


@dataclass(frozen=True)
class ArtifactRecord:
    run_id: int
    job_id: str
    status: str
    created_at: str
    finished_at: str | None
    artifact_index: int
    path: str
    name: str
    size_bytes: int | None


class RunStore:
    def __init__(self, database_path: Path) -> None:
        self.database_path = database_path
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self.init_schema()

    def init_schema(self) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS runs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    job_id TEXT NOT NULL,
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    started_at TEXT,
                    finished_at TEXT,
                    return_code INTEGER,
                    log_file TEXT,
                    manifest_path TEXT,
                    artifacts_json TEXT NOT NULL DEFAULT '[]',
                    error TEXT
                )
                """
            )

    def create_run(self, job_id: str) -> RunRecord:
        created_at = _now()
        with self._connect() as connection:
            cursor = connection.execute(
                "INSERT INTO runs (job_id, status, created_at) VALUES (?, ?, ?)",
                (job_id, "queued", created_at),
            )
            run_id = int(cursor.lastrowid)
        return self.get_run(run_id)

    def mark_running(self, run_id: int, log_file: Path) -> RunRecord:
        with self._connect() as connection:
            connection.execute(
                "UPDATE runs SET status = ?, started_at = ?, log_file = ? WHERE id = ?",
                ("running", _now(), str(log_file), run_id),
            )
        return self.get_run(run_id)

    def finish_run(
        self,
        run_id: int,
        status: str,
        return_code: int | None = None,
        manifest_path: Path | None = None,
        artifacts: Iterable[str] | None = None,
        error: str | None = None,
    ) -> RunRecord:
        with self._connect() as connection:
            connection.execute(
                """
                UPDATE runs
                SET status = ?, finished_at = ?, return_code = ?, manifest_path = ?,
                    artifacts_json = ?, error = ?
                WHERE id = ?
                """,
                (
                    status,
                    _now(),
                    return_code,
                    str(manifest_path) if manifest_path else None,
                    json.dumps(list(artifacts or []), ensure_ascii=False),
                    error,
                    run_id,
                ),
            )
        return self.get_run(run_id)

    def list_runs(self, limit: int = 50) -> list[RunRecord]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM runs ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [_record_from_row(row) for row in rows]

    def list_runs_for_job(self, job_id: str, limit: int = 50) -> list[RunRecord]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM runs WHERE job_id = ? ORDER BY id DESC LIMIT ?",
                (job_id, limit),
            ).fetchall()
        return [_record_from_row(row) for row in rows]

    def get_run(self, run_id: int) -> RunRecord:
        with self._connect() as connection:
            row = connection.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
        if row is None:
            raise KeyError(f"Run not found: {run_id}")
        return _record_from_row(row)

    def list_artifacts(self, limit: int = 100) -> list[ArtifactRecord]:
        artifacts: list[ArtifactRecord] = []
        for run in self.list_runs(limit=limit):
            for index, artifact in enumerate(run.artifacts or []):
                path = Path(artifact)
                artifacts.append(
                    ArtifactRecord(
                        run_id=run.id,
                        job_id=run.job_id,
                        status=run.status,
                        created_at=run.created_at,
                        finished_at=run.finished_at,
                        artifact_index=index,
                        path=artifact,
                        name=path.name,
                        size_bytes=path.stat().st_size if path.exists() and path.is_file() else None,
                    )
                )
        return artifacts[:limit]

    def clear_runs(self) -> int:
        with self._connect() as connection:
            count = int(connection.execute("SELECT COUNT(*) FROM runs").fetchone()[0])
            connection.execute("DELETE FROM runs")
            connection.execute("DELETE FROM sqlite_sequence WHERE name = ?", ("runs",))
        return count

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        return connection


def _record_from_row(row: sqlite3.Row) -> RunRecord:
    return RunRecord(
        id=int(row["id"]),
        job_id=str(row["job_id"]),
        status=str(row["status"]),
        created_at=str(row["created_at"]),
        started_at=row["started_at"],
        finished_at=row["finished_at"],
        return_code=row["return_code"],
        log_file=row["log_file"],
        manifest_path=row["manifest_path"],
        artifacts=json.loads(row["artifacts_json"] or "[]"),
        error=row["error"],
    )


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")
