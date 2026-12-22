"""Cooperative background jobs: queue, progress, pause, resume, cancel, log.

A job function receives the Job object and must call ``job.control.wait()`` inside long
loops (the translation engine does this). Cancellation is cooperative: the function raises
``engine.Stopped`` (or simply returns) and the manager records the final state.
"""
import threading
import time
import uuid

MAX_LOG_LINES = 400


class Stopped(Exception):
    """Raised by a job when the user cancels it."""


class Control:
    def __init__(self):
        self.cancelled = threading.Event()
        self.paused = threading.Event()

    # ---- compatibility with the old ``stop`` Event API
    def is_set(self):
        return self.cancelled.is_set()

    def set(self):
        self.cancelled.set()

    def check(self):
        if self.cancelled.is_set():
            raise Stopped()
        self.wait()

    def wait(self):
        while self.paused.is_set():
            if self.cancelled.is_set():
                raise Stopped()
            time.sleep(0.1)


class Job:
    def __init__(self, kind, title, fn):
        self.id = "job_" + uuid.uuid4().hex[:10]
        self.kind = kind
        self.title = title or kind
        self.fn = fn
        self.state = "queued"          # queued | running | paused | stopping | done | error | stopped
        self.done = 0
        self.total = 0
        self.flagged = 0
        self.msg = ""
        self.error = ""
        self.result = None
        self.stats = {}
        self.log = []
        self.created = time.time()
        self.started = None
        self.finished = None
        self.control = Control()

    # ------------------------------------------------------------ helpers used by job functions
    def progress(self, **kw):
        for key in ("done", "total", "flagged", "msg"):
            if key in kw and kw[key] is not None:
                setattr(self, key, kw[key])

    def note(self, text):
        line = "%s  %s" % (time.strftime("%H:%M:%S"), text)
        self.log.append(line)
        if len(self.log) > MAX_LOG_LINES:
            del self.log[: len(self.log) - MAX_LOG_LINES]

    def snapshot(self):
        return {
            "id": self.id, "kind": self.kind, "title": self.title, "state": self.state,
            "done": self.done, "total": self.total, "flagged": self.flagged,
            "msg": self.msg, "error": self.error, "stats": self.stats, "result": self.result,
            "created": self.created, "started": self.started, "finished": self.finished,
            "log": self.log[-80:],
            "percent": round(100.0 * self.done / self.total, 1) if self.total else 0,
        }


class JobManager:
    """One running job at a time by default: local models do not like parallel batches."""

    def __init__(self, max_running=1):
        self.max_running = max_running
        self.lock = threading.RLock()
        self.jobs = {}
        self.order = []
        self.threads = {}

    def start(self, kind, fn, title=None):
        job = Job(kind, title, fn)
        with self.lock:
            self.jobs[job.id] = job
            self.order.append(job.id)
            self._pump()
        return job.snapshot()

    def _pump(self):
        running = [j for j in self.jobs.values() if j.state in ("running", "paused", "stopping")]
        while len(running) < self.max_running:
            nxt = next((self.jobs[i] for i in self.order
                        if self.jobs[i].state == "queued"), None)
            if nxt is None:
                return
            self._run(nxt)
            running = [j for j in self.jobs.values() if j.state in ("running", "paused", "stopping")]

    def _run(self, job):
        job.state = "running"
        job.started = time.time()

        def body():
            try:
                job.note("started: %s" % job.title)
                res = job.fn(job)
                job.result = res
                if job.control.cancelled.is_set():
                    job.state = "stopped"
                else:
                    job.state = "done"
                job.note("finished: %s" % job.state)
            except (Stopped, StopIteration):
                job.state = "stopped"
                job.note("stopped by user")
            except Exception as e:  # surfaced in the UI, never kills the server
                if e.__class__.__name__ == "Stopped":   # engine.Stopped (kept for compatibility)
                    job.state = "stopped"
                    job.note("stopped by user")
                    return
                job.state = "error"
                job.error = "%s: %s" % (type(e).__name__, e)
                job.note("error: %s" % job.error)
            finally:
                job.finished = time.time()
                with self.lock:
                    self.threads.pop(job.id, None)
                    self._pump()

        t = threading.Thread(target=body, name="ht-%s" % job.kind, daemon=True)
        with self.lock:
            self.threads[job.id] = t
        t.start()

    # ------------------------------------------------------------ user actions
    def get(self, job_id):
        job = self.jobs.get(job_id)
        return job.snapshot() if job else None

    def list(self, limit=50):
        with self.lock:
            ids = list(reversed(self.order))[:limit]
            return [self.jobs[i].snapshot() for i in ids if i in self.jobs]

    def active(self):
        return [j for j in self.list() if j["state"] in ("queued", "running", "paused", "stopping")]

    def stop(self, job_id):
        job = self.jobs.get(job_id)
        if not job:
            raise KeyError("unknown job")
        job.control.cancelled.set()
        if job.state in ("queued", "running", "paused"):
            job.state = "stopping"
            job.note("cancel requested")
        return job.snapshot()

    def pause(self, job_id):
        job = self.jobs.get(job_id)
        if not job:
            raise KeyError("unknown job")
        if job.state == "running":
            job.control.paused.set()
            job.state = "paused"
            job.note("paused")
        return job.snapshot()

    def resume(self, job_id):
        job = self.jobs.get(job_id)
        if not job:
            raise KeyError("unknown job")
        if job.state == "paused":
            job.control.paused.clear()
            job.state = "running"
            job.note("resumed")
        return job.snapshot()

    def clear_finished(self):
        with self.lock:
            for jid in list(self.order):
                job = self.jobs.get(jid)
                if job and job.state in ("done", "error", "stopped"):
                    self.order.remove(jid)
                    self.jobs.pop(jid, None)
        return self.list()
