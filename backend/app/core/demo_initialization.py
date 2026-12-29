"""Synthetic-only cloud demonstration initialization."""

import hashlib
import json

from pathlib import Path
from backend.app.services.auth_service import AuthService
from forensics.timeline.engine import TimelineEngine
from scripts.generate_synthetic_cases import generate


class DemoInitializationError(RuntimeError):
    pass


EXPECTED_COUNTS = dict(
    cases=3,
    evidence=100,
    custody_records=400,
    timeline_events=100,
    recovery_drills=0,
    auth_users=1,
)


def ensure(condition, message):
    if not condition:
        raise DemoInitializationError(message)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def database_counts(database):
    with database.read() as connection:
        return {
            t: connection.execute(
                f'SELECT COUNT(*) FROM {t}'
            ).fetchone()[0]
            for t in EXPECTED_COUNTS
        }


def initialize_demo(service, runtime, username, password):

    runtime = Path(runtime)

    ensure(
        not runtime.is_symlink()
        and not runtime.is_junction(),
        'Unsafe runtime',
    )

    runtime = runtime.resolve()
    database = service.database

    vault = runtime / 'evidence_vault'
    source = runtime / 'synthetic_cases'
    report = runtime / 'synthetic_dataset_report.json'
    marker = runtime / 'initialization_complete.json'

    ensure(
        Path(database.path).resolve()
        == runtime / 'database/forenrecover.db'
        and Path(service.vault).resolve() == vault,
        'Incorrect runtime paths',
    )

    for path in (
        vault,
        source,
        report,
        marker,
        runtime / 'database',
    ):
        ensure(
            not path.is_symlink()
            and not path.is_junction(),
            'Unsafe runtime component',
        )

    created = not marker.exists()

    if created:

        ensure(
            not any(database_counts(database).values()),
            'Incomplete database',
        )

        ensure(
            not report.exists()
            and not any(vault.iterdir())
            and (
                not source.exists()
                or not any(source.iterdir())
            ),
            'Unexpected runtime files',
        )

        generate(service, source, report)

        AuthService(database).create_user(
            username,
            password,
            'VIEWER',
        )

    ensure(report.is_file(), 'Missing report')

    metadata = {
        'version': 1,
        'report_sha256': digest(report),
    }

    if not created:

        ensure(
            json.loads(
                marker.read_text(encoding='utf-8')
            ) == metadata,
            'Marker mismatch',
        )

    summary = json.loads(
        report.read_text(encoding='utf-8')
    )

    ensure(
        summary.get('synthetic_only') is True
        and summary.get('dataset')
        == 'FORENRECOVER-SYNTHETIC-V1',
        'Invalid dataset',
    )

    ensure(
        database_counts(database) == EXPECTED_COUNTS,
        'Invalid database counts',
    )

    with database.read() as c:

        ensure(
            c.execute(
                'PRAGMA integrity_check'
            ).fetchone()[0] == 'ok'
            and not c.execute(
                'PRAGMA foreign_key_check'
            ).fetchall(),
            'Database integrity failure',
        )

        users = [
            tuple(r)
            for r in c.execute(
                'SELECT username, role, is_active FROM auth_users'
            )
        ]

        ensure(
            users == [(username, 'VIEWER', 1)],
            'Invalid viewer configuration',
        )

        cases = c.execute(
            'SELECT id, title FROM cases'
        ).fetchall()

        rows = c.execute(
            'SELECT id, case_id, stored_name, '
            'sha256, size_bytes, source FROM evidence'
        ).fetchall()

    expected = {
        'Synthetic Ransomware Incident': 40,
        'Unauthorized Access Investigation': 30,
        'Suspicious Data Access Investigation': 30,
    }

    titles = {
        r['id']: r['title']
        for r in cases
    }

    ensure(
        set(titles.values()) == set(expected),
        'Unexpected cases',
    )

    counts = dict.fromkeys(expected, 0)

    items = [
        i
        for case in summary['cases']
        for i in case['evidence']
    ]

    indexed = {
        i['evidence_id']: i
        for i in items
    }

    ensure(
        len(items) == len(indexed) == 100,
        'Invalid report evidence',
    )

    names = set()

    for row in rows:

        counts[titles[row['case_id']]] += 1

        name = row['stored_name']
        path = vault / name

        ensure(
            Path(name).name == name
            and path.is_file()
            and not path.is_symlink()
            and path.resolve().parent == vault,
            'Unsafe evidence path',
        )

        ensure(
            row['source'] == 'Synthetic laboratory'
            and path.stat().st_size == row['size_bytes']
            and digest(path) == row['sha256'],
            'Evidence integrity failure',
        )

        custody = service.verify_custody(row['id'])

        item = indexed.get(row['id'], {})

        ensure(
            custody['valid']
            and custody['records_checked'] == 4
            and item.get('custody_head')
            == custody['head_hash']
            and item.get('sha256') == row['sha256'],
            'Custody or report mismatch',
        )

        names.add(name)

    ensure(
        counts == expected
        and {p.name for p in vault.iterdir()} == names,
        'Evidence inventory mismatch',
    )

    timeline = TimelineEngine(service)

    ensure(
        sum(
            len(timeline.correlate(r['id']))
            for r in cases
        ) == 97,
        'Correlation mismatch',
    )

    if created:

        with marker.open('x', encoding='utf-8') as f:
            json.dump(metadata, f)

    return {
        'created': created,
        'counts': database_counts(database),
    }