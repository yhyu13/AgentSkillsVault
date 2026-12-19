#!/usr/bin/env python3
"""One-command PostgreSQL 18 smoke runner: schema, roles, smoke, and exact YAML query assertions."""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def run(cmd, input_bytes=None):
    return subprocess.run(cmd, input=input_bytes, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)


def substitute(sql: str, values: dict[str, str]) -> str:
    for key, val in values.items():
        sql = re.sub(r"(?<!:):" + re.escape(key) + r"\b", val, sql)
    return sql.rstrip().rstrip(";")


def assertions_sql(tools: dict[str, str]) -> str:
    company = "'c0000000-0000-4000-8000-000000000001'"
    deal2 = "'de000000-0000-4000-8000-000000000002'"
    who1 = substitute(tools["who_do_we_know"], {"company_id": company, "max_hops": "1", "as_of_date": "'2026-12-18'"})
    who2 = substitute(tools["who_do_we_know"], {"company_id": company, "max_hops": "2", "as_of_date": "'2026-12-18'"})
    who_over = substitute(tools["who_do_we_know"], {"company_id": "'c0000000-0000-4000-8000-000000000006'", "max_hops": "1", "as_of_date": "'2026-12-18'"})
    sim = substitute(tools["find_similar_deals"], {
        "sector": "'software'", "revenue_min_usd": "0", "revenue_max_usd": "20", "k": "1",
    })
    opens = substitute(tools["open_items"], {"deal_id": deal2, "stage": "'diligence'"})
    pipe = substitute(tools["pipeline_over_time"], {
        "group_by": "'stage'", "start_date": "'2026-01-01'", "end_date": "'2026-12-31'",
    })
    pipe_over = substitute(tools["pipeline_over_time"], {
        "group_by": "'stage'", "start_date": "'2024-03-01'", "end_date": "'2024-03-31'",
    })
    return (
        "SET SESSION AUTHORIZATION app_reviewer;\n"
        "DO $chk$ DECLARE n int; BEGIN\n"
        f"  SELECT count(*) INTO n FROM ({who1}) q;\n"
        "  IF n <> 1 THEN RAISE EXCEPTION 'who_do_we_know hop1 expected 1 got %', n; END IF;\n"
        f"  SELECT count(*) INTO n FROM ({who1}) q WHERE q.limit_reached;\n"
        "  IF n <> 0 THEN RAISE EXCEPTION 'who_do_we_know hop1 false truncation'; END IF;\n"
        f"  SELECT count(*) INTO n FROM ({who1}) q WHERE q.person_name='FuturePerson';\n"
        "  IF n <> 0 THEN RAISE EXCEPTION 'who_do_we_know included future role'; END IF;\n"
        f"  SELECT count(*) INTO n FROM ({who2}) q;\n"
        "  IF n <> 2 THEN RAISE EXCEPTION 'who_do_we_know hop2 expected 2 got %', n; END IF;\n"
        f"  SELECT count(*) INTO n FROM ({who_over}) q;\n"
        "  IF n <> 50 THEN RAISE EXCEPTION 'who_do_we_know truncation expected 50 got %', n; END IF;\n"
        f"  SELECT count(*) INTO n FROM ({who_over}) q WHERE q.limit_reached;\n"
        "  IF n <> 50 THEN RAISE EXCEPTION 'who_do_we_know truncation flag missing'; END IF;\n"
        f"  SELECT count(*) INTO n FROM ({who2}) q WHERE q.person_name='Pat' AND q.via_person_name='Smith' AND array_length(q.path_span_ids,1)=3;\n"
        "  IF n <> 1 THEN RAISE EXCEPTION 'who_do_we_know hop2 path assertion failed'; END IF;\n"
        f"  SELECT count(*) INTO n FROM ({sim}) q;\n"
        "  IF n <> 1 THEN RAISE EXCEPTION 'find_similar_deals expected 1 got %', n; END IF;\n"
        f"  SELECT count(*) INTO n FROM ({sim}) q WHERE q.limit_reached;\n"
        "  IF n <> 0 THEN RAISE EXCEPTION 'find_similar_deals false truncation at exact k'; END IF;\n"
        f"  SELECT count(*) INTO n FROM ({opens}) q WHERE q.record_id=1007 AND q.source_span_id=8 AND NOT q.limit_reached;\n"
        "  IF n <> 1 THEN RAISE EXCEPTION 'open_items assertion failed'; END IF;\n"
        f"  SELECT COALESCE(sum(q.deals),0) INTO n FROM ({pipe}) q;\n"
        "  IF n <> 2 THEN RAISE EXCEPTION 'pipeline_over_time reviewer deals expected 2 got %', n; END IF;\n"
        f"  SELECT count(*) INTO n FROM ({pipe}) q WHERE q.citations IS NULL OR jsonb_typeof(q.citations) <> 'array';\n"
        "  IF n <> 0 THEN RAISE EXCEPTION 'pipeline_over_time has null/non-array citations'; END IF;\n"
        f"  SELECT count(*) INTO n FROM ({pipe_over}) q WHERE q.deals=21 AND q.citations_truncated AND q.citations_omitted=1 AND jsonb_array_length(q.citations)=20;\n"
        "  IF n <> 1 THEN RAISE EXCEPTION 'pipeline_over_time citation cap assertion failed'; END IF;\n"
        "END $chk$;\n"
        "RESET SESSION AUTHORIZATION;\n"
        "SET SESSION AUTHORIZATION app_viewer;\n"
        "DO $chk$ DECLARE n int; BEGIN\n"
        f"  SELECT COALESCE(sum(q.deals),0) INTO n FROM ({pipe}) q;\n"
        "  IF n <> 0 THEN RAISE EXCEPTION 'viewer pipeline_over_time RLS expected 0 deals got %', n; END IF;\n"
        f"  SELECT count(*) INTO n FROM ({opens}) q;\n"
        "  IF n <> 0 THEN RAISE EXCEPTION 'viewer open_items leaked % rows', n; END IF;\n"
        "END $chk$;\n"
        "RESET SESSION AUTHORIZATION;\n"
    )


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--image", default="postgres:18-alpine")
    ap.add_argument("--name", default=f"pg-sor-smoke-{os.getpid()}")
    a = ap.parse_args()
    schema = (ROOT / "templates" / "schema.sql").read_bytes()
    roles = (ROOT / "templates" / "roles.sql").read_bytes()
    smoke = (ROOT / "tests" / "pg_smoke.sql").read_bytes()
    container = a.name
    try:
        r = run(["docker", "run", "-d", "--name", container, "-e", "POSTGRES_PASSWORD=postgres", a.image])
        if r.returncode != 0:
            print(r.stdout.decode("utf-8", "replace"))
            return 1
        ready = False
        for _ in range(40):
            if run(["docker", "exec", container, "pg_isready", "-U", "postgres"]).returncode == 0:
                ready = True
                break
            time.sleep(0.8)
        if not ready:
            print("postgres did not become ready")
            return 1

        def psql(data: bytes, label: str, extra=None):
            cmd = ["docker", "exec", "-i", container, "psql", "-U", "postgres", "-v", "ON_ERROR_STOP=1"] + (extra or [])
            res = run(cmd, data)
            print(label + "_EXIT", res.returncode)
            if res.returncode != 0:
                print(res.stdout.decode("utf-8", "replace")[-2500:])
            return res

        r1 = psql(schema, "SCHEMA")
        if r1.returncode != 0:
            return r1.returncode
        r2 = psql(roles, "ROLES")
        if r2.returncode != 0:
            return r2.returncode
        r3 = psql(smoke, "SMOKE", ["-At"])
        if r3.returncode != 0 or b"PG_SMOKE_PASS" not in r3.stdout:
            print(r3.stdout.decode("utf-8", "replace")[-2500:])
            return r3.returncode or 1
        print("SCHEMA_PASS")
        print("ROLES_PASS")
        print("PG_SMOKE_PASS")

        data = yaml.safe_load((ROOT / "templates" / "mcp-tools.yaml").read_text(encoding="utf-8"))
        tools = {t["name"]: t["backing_sql"] for t in data["tools"]}
        check_sql = assertions_sql(tools).encode("utf-8")
        r4 = psql(check_sql, "YAML_SQL", ["-qAt"])
        if r4.returncode != 0:
            return r4.returncode
        if b"ERROR" in r4.stdout:
            print(r4.stdout.decode("utf-8", "replace"))
            return 1
        print("YAML_SQL_PASS {'who_do_we_know_hops1': 1, 'who_do_we_know_hops2': 2, 'find_similar_deals': 1, 'open_items': 1, 'pipeline_over_time': 2}")
        return 0
    finally:
        run(["docker", "rm", "-f", container])


if __name__ == "__main__":
    sys.exit(main())
