import psycopg
from pgvector.psycopg import register_vector
from .config import settings

def connect():
    if not settings.DATABASE_URL:
        raise RuntimeError("DATABASE_URL is not configured")
    conn = psycopg.connect(settings.DATABASE_URL)
    register_vector(conn)
    return conn
