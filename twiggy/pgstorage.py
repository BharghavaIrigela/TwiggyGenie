"""A small DB adapter preserving the existing commerce SQL and transactions."""
import os
import re
import sqlite3

# One transaction-level lock preserves SQLite BEGIN IMMEDIATE semantics across
# instances. This deliberately serializes writes, including group checkout.
WRITE_LOCK = 814772301

def postgres_url():
    return os.getenv("DATABASE_URL") or os.getenv("POSTGRES_URL") or ""

def translate(sql):
    if sql.strip().upper() == "BEGIN IMMEDIATE":
        return f"SELECT pg_advisory_xact_lock({WRITE_LOCK})"
    ignore = sql.startswith("INSERT OR IGNORE INTO ")
    if ignore:
        sql = sql.replace("INSERT OR IGNORE INTO ", "INSERT INTO ", 1)
    # SQL strings are trusted source constants, never user-supplied SQL.
    sql = re.sub(r"\bgroups\b", '"groups"', sql)
    sql = re.sub(r"\bREAL\b", "DOUBLE PRECISION", sql)
    sql = sql.replace("?", "%s")
    if ignore:
        sql = sql.rstrip("; ") + " ON CONFLICT DO NOTHING"
    return sql

class PostgresConnection:
    def __init__(self, url):
        import psycopg
        from psycopg.rows import dict_row
        self.driver = psycopg
        self.conn = psycopg.connect(url, row_factory=dict_row, connect_timeout=15)
    def execute(self, sql, params=()):
        try:
            return self.conn.execute(translate(sql), params)
        except self.driver.IntegrityError as e:
            # Existing commerce error translation expects SQLite's exception.
            raise sqlite3.IntegrityError("Database integrity constraint failed") from e
    def executescript(self, script):
        # The same advisory lock protects concurrent cold-start schema creation.
        self.execute("BEGIN IMMEDIATE")
        for statement in script.split(";"):
            statement = statement.strip()
            if statement and not statement.upper().startswith("PRAGMA "):
                self.execute(statement)
    def commit(self): self.conn.commit()
    def rollback(self): self.conn.rollback()
    def close(self): self.conn.close()
    def __enter__(self): return self
    def __exit__(self, kind, value, trace):
        try:
            if kind is None: self.commit()
            else: self.rollback()
        finally: self.close()
        return False

def postgres_connection(url):
    return PostgresConnection(url)
