"""Shared transaction adapters for SQLite and pooled PostgreSQL."""
import logging
import sqlite3
from contextlib import contextmanager
from collections import deque
from threading import Event, Lock

import certifi

try:
    import psycopg2
    from psycopg2.extensions import parse_dsn
    from psycopg2.extras import DictCursor
    from psycopg2.pool import ThreadedConnectionPool
except ImportError:
    psycopg2 = None

DATABASE_ERRORS = (sqlite3.Error,) + ((psycopg2.Error,) if psycopg2 else ())
INTEGRITY_ERRORS = (sqlite3.IntegrityError,) + ((psycopg2.IntegrityError,) if psycopg2 else ())


class ConnectionSlots:
    """Hand each returned slot to the oldest caller, including during a burst of short transactions."""

    def __init__(self, capacity):
        self.available = capacity
        self.waiters = deque()
        self.lock = Lock()

    def acquire(self, timeout):
        with self.lock:
            if self.available:
                self.available -= 1
                return True
            ready = Event()
            self.waiters.append(ready)
        if ready.wait(timeout):
            return True
        with self.lock:
            if ready.is_set():
                return True
            self.waiters.remove(ready)
            return False

    def release(self):
        with self.lock:
            if self.waiters:
                self.waiters.popleft().set()
            else:
                self.available += 1


class PostgresTransaction:
    def __init__(self, connection, write):
        self.connection = connection
        self.write = write

    def execute(self, query, params=()):
        cursor = self.connection.cursor(cursor_factory=DictCursor)
        cursor.execute(query.replace("?", "%s"), tuple(params))
        return cursor

    def executemany(self, query, params):
        with self.connection.cursor() as cursor:
            cursor.executemany(query.replace("?", "%s"), params)


class Postgres:
    def __init__(self, url):
        if psycopg2 is None:
            raise ValueError("Install the PostgreSQL driver to use a database URL.")
        settings = parse_dsn(url)
        destinations = (settings.get("host", "") + "," + settings.get("hostaddr", "")).split(",")
        external = any(host and not host.startswith("/") and host not in {"localhost", "127.0.0.1", "::1"}
                       for host in destinations)
        tls = {}
        if external:
            tls = {"sslmode": "verify-full", "sslrootcert": settings.get("sslrootcert") or certifi.where()}
        self.pool = ThreadedConnectionPool(1, 8, url, connect_timeout=8,
                                           options="-c statement_timeout=10000 -c lock_timeout=6000", **tls)
        self.slots = ConnectionSlots(8)

    @contextmanager
    def connect(self, write):
        if not self.slots.acquire(timeout=20):
            logging.getLogger(__name__).warning("Timed out waiting for a PostgreSQL connection slot")
            raise psycopg2.OperationalError("The database connection pool is busy.")
        conn = None
        try:
            conn = self.pool.getconn()
            conn.set_session(readonly=not write, isolation_level="READ COMMITTED" if write
                             else "REPEATABLE READ", autocommit=False)
            with conn:
                yield PostgresTransaction(conn, write)
        finally:
            try:
                if conn is not None:
                    self.pool.putconn(conn, close=bool(conn.closed))
            finally:
                self.slots.release()
