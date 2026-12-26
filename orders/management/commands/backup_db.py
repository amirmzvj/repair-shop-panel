"""Timestamped SQLite backup with integrity check (backup_recovery skill).

Uses SQLite's online backup API, so it is safe while the panel is running;
never copy a live db file blindly. Usage:
    python manage.py backup_db [--output backups] [--keep 14]
Restore: stop the server, replace db.sqlite3 with the backup file, run
`python manage.py migrate --check`, then start and smoke-test /healthz/.
"""
import sqlite3
from datetime import datetime
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Create a verified, timestamped backup of the SQLite database."

    def add_arguments(self, parser):
        parser.add_argument("--output", default="backups", help="Backup directory")
        parser.add_argument("--keep", type=int, default=14, help="Backups to retain")

    def handle(self, *args, **options):
        db_path = Path(settings.DATABASES["default"]["NAME"])
        if not db_path.exists():
            raise CommandError(f"Database not found: {db_path}")
        out_dir = Path(options["output"])
        out_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        target = out_dir / f"db-{stamp}.sqlite3"
        source = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
        try:
            dest = sqlite3.connect(target)
            try:
                source.backup(dest)
                result = dest.execute("PRAGMA integrity_check").fetchone()[0]
            finally:
                dest.close()
        finally:
            source.close()
        if result != "ok":
            target.unlink(missing_ok=True)
            raise CommandError(f"Backup failed integrity check: {result}")
        # Retention: keep the newest N backups.
        backups = sorted(out_dir.glob("db-*.sqlite3"), reverse=True)
        for old in backups[options["keep"]:]:
            old.unlink()
        self.stdout.write(self.style.SUCCESS(f"Backup OK: {target}"))
