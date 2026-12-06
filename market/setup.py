"""Apply migrations and load sample data on the first request.

On Vercel nobody runs `migrate` or `seed`, so the app does it itself once
per process (seeding only when the database has no data). A Postgres transaction-level advisory lock keeps two cold
starts from seeding at the same time.
"""
import threading

from django.core.management import call_command
from django.db import connection, transaction

_done = False
_lock = threading.Lock()


def _setup():
    call_command("migrate", interactive=False, verbosity=0)
    from .models import Category
    if not Category.objects.exists():
        call_command("seed")


def ensure_data():
    """Once per process: apply migrations, then seed if there is no data yet."""
    global _done
    if _done:
        return
    with _lock:
        if _done:
            return
        if connection.vendor == "postgresql":
            with transaction.atomic():
                with connection.cursor() as c:
                    c.execute("SELECT pg_try_advisory_xact_lock(424242)")
                    if not c.fetchone()[0]:
                        return  # another instance is setting up; try again on the next request
                _setup()
        else:  # SQLite cannot change tables inside a transaction
            _setup()
        _done = True


class EnsureDataMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        ensure_data()
        return self.get_response(request)
