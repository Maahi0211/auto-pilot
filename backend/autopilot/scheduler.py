"""The daily job: at the scheduled time, pick doable issues and open pull requests.

Runs inside the API server (`autopilot serve`). Merging stays with you.
"""

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from autopilot import config, jobs

_scheduler = BackgroundScheduler()
JOB_ID = "autopilot"


def apply() -> str | None:
    """(Re)schedule from the settings. Returns the next run time, if any."""
    settings = config.load()
    if _scheduler.get_job(JOB_ID):
        _scheduler.remove_job(JOB_ID)
    if not settings["schedule_enabled"]:
        return None
    job = _scheduler.add_job(
        lambda: jobs.start("autopilot"),
        CronTrigger.from_crontab(settings["schedule_cron"]),
        id=JOB_ID,
    )
    return str(job.next_run_time) if job.next_run_time else None


def start() -> None:
    if not _scheduler.running:
        _scheduler.start()
    apply()


def next_run() -> str | None:
    job = _scheduler.get_job(JOB_ID)
    return str(job.next_run_time) if job and job.next_run_time else None
