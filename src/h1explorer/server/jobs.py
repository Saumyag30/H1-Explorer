"""Background jobs and progress events (spec 08 section 2).

Deviation from spec 08, to be confirmed: jobs run in a ThreadPoolExecutor, not a ProcessPoolExecutor. The core functions
take a threading.Event for cancellation and numpy/scipy release the GIL in the FFT and in array arithmetic, so threads
give the same responsiveness without pickling arrays or a multiprocessing.Event; the executor is one attribute and can
be swapped. Events are delivered to every subscriber queue and streamed as Server-Sent Events by GET /api/events.
"""

from __future__ import annotations

import json
import queue
import threading
import traceback
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Iterator

from h1explorer.core.spectra import Cancelled

JobFn = Callable[[Callable[[float, str], None], threading.Event], Any]


@dataclass
class Job:
    id: str
    step: str
    state: str = "queued"            # queued | running | done | error | cancelled
    progress: float = 0.0
    message: str = ""
    error: dict[str, Any] | None = None
    result: Any = None
    cancel: threading.Event = field(default_factory=threading.Event)
    created: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def view(self) -> dict[str, Any]:
        return dict(id=self.id, step=self.step, state=self.state, progress=round(self.progress, 4),
                    message=self.message, error=self.error, created=self.created,
                    result=self.result if self.state == "done" else None)


class JobManager:
    def __init__(self, max_workers: int = 2) -> None:
        self._pool = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="h1job")
        self._jobs: dict[str, Job] = {}
        self._subs: list[queue.Queue] = []
        self._lock = threading.Lock()

    # --- events ---------------------------------------------------------------
    def subscribe(self) -> queue.Queue:
        q: queue.Queue = queue.Queue()
        with self._lock:
            self._subs.append(q)
        return q

    def unsubscribe(self, q: queue.Queue) -> None:
        with self._lock:
            if q in self._subs:
                self._subs.remove(q)

    def _emit(self, job: Job) -> None:
        ev = job.view()
        with self._lock:
            for q in self._subs:
                q.put(ev)

    # --- jobs -----------------------------------------------------------------
    def submit(self, step: str, fn: JobFn) -> Job:
        job = Job(id=uuid.uuid4().hex[:12], step=step)
        with self._lock:
            self._jobs[job.id] = job
        self._emit(job)
        self._pool.submit(self._run, job, fn)
        return job

    def _run(self, job: Job, fn: JobFn) -> None:
        if job.cancel.is_set():
            job.state = "cancelled"
            self._emit(job)
            return
        job.state = "running"
        self._emit(job)

        def progress(frac: float, msg: str = "") -> None:
            job.progress, job.message = max(0.0, min(1.0, float(frac))), msg
            self._emit(job)

        try:
            job.result = fn(progress, job.cancel)
            job.state, job.progress = "done", 1.0
        except Cancelled:
            job.state, job.message = "cancelled", "cancelled"
        except Exception as exc:                                  # reported to the UI; local app, so the traceback is shown
            job.state = "error"
            job.error = dict(error_code="JOB_FAILED", message=str(exc), detail="".join(traceback.format_exception(exc)))
        self._emit(job)

    def get(self, job_id: str) -> Job | None:
        return self._jobs.get(job_id)

    def list(self) -> list[dict[str, Any]]:
        return [j.view() for j in self._jobs.values()]

    def cancel(self, job_id: str) -> bool:
        j = self._jobs.get(job_id)
        if j is None or j.state in ("done", "error", "cancelled"):
            return False
        j.cancel.set()
        return True

    def wait(self, job_id: str, timeout: float = 60.0) -> Job:
        """Block until the job ends (tests and scripts)."""
        import time
        end = time.time() + timeout
        j = self._jobs[job_id]
        while j.state in ("queued", "running"):
            if time.time() > end:
                raise TimeoutError(job_id)
            time.sleep(0.01)
        return j

    def shutdown(self) -> None:
        for j in self._jobs.values():
            j.cancel.set()
        self._pool.shutdown(wait=False, cancel_futures=True)


def sse_format(ev: dict[str, Any]) -> str:
    return f"event: job\ndata: {json.dumps(ev)}\n\n"


def sse_events(q: queue.Queue, timeout: float = 15.0) -> Iterator[str]:
    """Blocking iterator of SSE frames; a comment line every `timeout` s keeps the connection alive."""
    while True:
        try:
            yield sse_format(q.get(timeout=timeout))
        except queue.Empty:
            yield ": keep-alive\n\n"
