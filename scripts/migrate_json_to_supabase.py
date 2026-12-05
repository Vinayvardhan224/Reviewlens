#!/usr/bin/env python3
"""
Migrate local ReviewLens JSON stores (data/users.json & data/saved_analyses.json)
to Supabase PostgreSQL via PostgREST.

Defaults to dry-run mode. Pass --apply to write rows to Supabase.
"""

import argparse
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from modules.secrets_util import get_secret
from modules.storage import (
    DEFAULT_ANALYSES_JSON,
    DEFAULT_USERS_JSON,
    JsonAnalysisStore,
    JsonUserStore,
    SupabaseAnalysisStore,
    SupabaseUserStore,
    _is_valid_supabase_cfg,
)


def migrate(apply: bool = False, users_path: Path = DEFAULT_USERS_JSON, analyses_path: Path = DEFAULT_ANALYSES_JSON) -> int:
    """Inspect local JSON records and optionally upsert them into Supabase."""
    json_users = JsonUserStore(users_path_getter=lambda: users_path).load_all_users()
    json_analyses = JsonAnalysisStore(path_getter=lambda: analyses_path).load_all_analyses()
    total_analyses = sum(len(v) for v in json_analyses.values())

    print(f"Found {len(json_users)} user record(s) in {users_path}")
    print(f"Found {total_analyses} saved analysis record(s) across {len(json_analyses)} user(s) in {analyses_path}")

    if not apply:
        print("DRY-RUN complete. Re-run with --apply to write records to Supabase.")
        return 0

    url = get_secret("SUPABASE_URL", "")
    key = get_secret("SUPABASE_SERVICE_KEY", "")
    if not _is_valid_supabase_cfg(url, key):
        print("❌ Missing valid SUPABASE_URL or SUPABASE_SERVICE_KEY secret/env.", file=sys.stderr)
        return 1

    supa_users = SupabaseUserStore(url, key)
    supa_analyses = SupabaseAnalysisStore(url, key)

    migrated_u = 0
    for email, rec in json_users.items():
        supa_users.save_user(email, rec)
        migrated_u += 1

    migrated_a = 0
    for email, items in json_analyses.items():
        for item in items:
            supa_analyses.save_analysis(email, item)
            migrated_a += 1

    print(f"✅ Applied migration: {migrated_u} user(s), {migrated_a} saved analysis item(s).")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Migrate ReviewLens local JSON files to Supabase.")
    parser.add_argument("--apply", action="store_true", help="Write records to Supabase (default: dry-run).")
    args = parser.parse_args()
    return migrate(apply=args.apply)


if __name__ == "__main__":
    sys.exit(main())
