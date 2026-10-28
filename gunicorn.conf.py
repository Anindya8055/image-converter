"""Gunicorn production server config.

IMPORTANT: job_service and upload_service track state in in-process memory
(see services/job_service.py). That state is NOT shared across worker
processes, so running with workers > 1 will cause /progress polls to
randomly 404 depending on which worker handled /convert. Scale concurrency
via threads, not workers, until that state is moved to Redis/SQLite.
"""
import os

bind = f"0.0.0.0:{os.environ.get('PORT', '8000')}"
workers = int(os.environ.get("GUNICORN_WORKERS", "1"))
threads = int(os.environ.get("GUNICORN_THREADS", "4"))
timeout = int(os.environ.get("GUNICORN_TIMEOUT", "120"))
worker_class = "gthread"
accesslog = "-"
errorlog = "-"
