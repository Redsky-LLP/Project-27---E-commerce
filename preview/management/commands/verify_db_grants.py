import json
import os

from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError, connection


class Command(BaseCommand):
    help = "Verify that the P00 runtime database role has only its intended grants."

    def add_arguments(self, parser):
        parser.add_argument(
            "--expected-role",
            default=os.environ.get("DB_USER", "fayis_app"),
        )
        parser.add_argument(
            "--exercise-denied-ddl",
            action="store_true",
            help="Attempt and require denial of CREATE TABLE and CREATE ROLE.",
        )

    def handle(self, *args, **options):
        expected_role = options["expected_role"]
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT current_user, rolsuper, rolcreatedb, rolcreaterole, rolreplication
                FROM pg_roles
                WHERE rolname = current_user
                """
            )
            role = cursor.fetchone()
            if role is None:
                raise CommandError("Current database role is not visible in pg_roles.")

            cursor.execute(
                """
                SELECT
                    pg_get_userbyid(d.datdba),
                    has_database_privilege(current_user, current_database(), 'CONNECT'),
                    has_schema_privilege(current_user, 'public', 'USAGE'),
                    has_schema_privilege(current_user, 'public', 'CREATE'),
                    to_regclass('public.preview_syntheticlisting')::text
                FROM pg_database d
                WHERE d.datname = current_database()
                """
            )
            database_owner, can_connect, schema_usage, schema_create, table_name = cursor.fetchone()
            if table_name is None:
                raise CommandError("Expected migrated table preview_syntheticlisting is absent.")

            privileges = {}
            for privilege in (
                "SELECT",
                "INSERT",
                "UPDATE",
                "DELETE",
                "TRUNCATE",
                "REFERENCES",
                "TRIGGER",
            ):
                cursor.execute(
                    "SELECT has_table_privilege(current_user, %s, %s)",
                    [table_name, privilege],
                )
                privileges[privilege.lower()] = cursor.fetchone()[0]

            cursor.execute(
                """
                SELECT pg_get_userbyid(c.relowner)
                FROM pg_class c
                WHERE c.oid = to_regclass('public.preview_syntheticlisting')
                """
            )
            table_owner = cursor.fetchone()[0]

        result = {
            "role": role[0],
            "database_owner": database_owner,
            "table_owner": table_owner,
            "flags": {
                "superuser": role[1],
                "createdb": role[2],
                "createrole": role[3],
                "replication": role[4],
            },
            "database_connect": can_connect,
            "schema_usage": schema_usage,
            "schema_create": schema_create,
            "table_privileges": privileges,
        }

        failures = []
        if role[0] != expected_role:
            failures.append(f"role={role[0]!r}, expected {expected_role!r}")
        if any(result["flags"].values()):
            failures.append("runtime role has an administrative role flag")
        if not can_connect or not schema_usage:
            failures.append("runtime role lacks CONNECT or schema USAGE")
        if schema_create:
            failures.append("runtime role can CREATE in public schema")
        if table_owner == role[0] or database_owner == role[0]:
            failures.append("runtime role owns the database or application table")
        for required in ("select", "insert", "update", "delete"):
            if not privileges[required]:
                failures.append(f"runtime role lacks {required.upper()}")
        for denied in ("truncate", "references", "trigger"):
            if privileges[denied]:
                failures.append(f"runtime role unexpectedly has {denied.upper()}")

        if options["exercise_denied_ddl"]:
            table_create_denied = False
            try:
                with connection.cursor() as cursor:
                    cursor.execute(
                        "CREATE TABLE public.p00_denied_probe (id integer PRIMARY KEY)"
                    )
            except DatabaseError:
                table_create_denied = True
            else:
                with connection.cursor() as cursor:
                    cursor.execute("DROP TABLE public.p00_denied_probe")
            result["create_table_denied"] = table_create_denied
            if not table_create_denied:
                failures.append("runtime role unexpectedly created a table")

            role_create_denied = False
            try:
                with connection.cursor() as cursor:
                    cursor.execute("CREATE ROLE p00_denied_role NOLOGIN")
            except DatabaseError:
                role_create_denied = True
            else:
                with connection.cursor() as cursor:
                    cursor.execute("DROP ROLE p00_denied_role")
            result["create_role_denied"] = role_create_denied
            if not role_create_denied:
                failures.append("runtime role unexpectedly created a role")

        self.stdout.write(json.dumps(result, sort_keys=True))
        if failures:
            raise CommandError("; ".join(failures))
        self.stdout.write(self.style.SUCCESS("database grants verified"))
