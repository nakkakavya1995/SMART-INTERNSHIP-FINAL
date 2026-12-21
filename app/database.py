
import os

from sqlalchemy import create_engine, event
from sqlalchemy.engine import make_url
from sqlalchemy.orm import declarative_base, sessionmaker

from app.config import settings


def _build_engine_config(raw_url: str):
    url_str = raw_url.strip()

    if url_str.startswith("mysql://"):
        url_str = "mysql+pymysql://" + url_str[len("mysql://"):]

    is_sqlite = url_str.startswith("sqlite")
    is_mysql = url_str.startswith("mysql")

    engine_kwargs = {
        "echo": settings.APP_ENV == "development"
    }

    if is_sqlite:
        engine_kwargs["connect_args"] = {"check_same_thread": False}
        return url_str, engine_kwargs, is_sqlite, is_mysql

    engine_kwargs["pool_pre_ping"] = True
    engine_kwargs["pool_recycle"] = 3600

    if is_mysql:
        parsed_url = make_url(url_str)
        query = dict(parsed_url.query)
        ssl_mode = (
            query.pop("ssl-mode", None)
            or query.pop("ssl_mode", None)
            or ""
        ).upper()
        ssl_ca = query.pop("ssl_ca", None) or os.getenv("MYSQL_SSL_CA", "").strip()

        if ssl_mode or ssl_ca:
            parsed_url = parsed_url.set(query=query)
            if ssl_ca:
                engine_kwargs["connect_args"] = {
                    "ssl": {
                        "ca": ssl_ca,
                        "check_hostname": ssl_mode != "VERIFY_CA",
                        "verify_mode": True,
                    }
                }
            elif ssl_mode in ("REQUIRED", "PREFERRED"):
                # Enforce TLS even when the provider CA file isn't mounted locally.
                engine_kwargs["connect_args"] = {
                    "ssl": {
                        "verify_mode": False,
                    }
                }
            elif ssl_mode in ("VERIFY_CA", "VERIFY_IDENTITY"):
                engine_kwargs["connect_args"] = {
                    "ssl": {
                        "check_hostname": ssl_mode == "VERIFY_IDENTITY",
                        "verify_mode": True,
                    }
                }
            url_str = parsed_url.render_as_string(hide_password=False)

    return url_str, engine_kwargs, is_sqlite, is_mysql


database_url, engine_kwargs, is_sqlite, is_mysql = _build_engine_config(
    settings.DATABASE_URL
)

engine = create_engine(
    database_url,
    **engine_kwargs
)


if is_mysql:
    @event.listens_for(engine, "connect")
    def set_mysql_session_timezone(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute("SET time_zone = '+00:00'")
        finally:
            cursor.close()


if is_sqlite:
    @event.listens_for(engine, "connect")
    def set_sqlite_foreign_keys(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute("PRAGMA foreign_keys=ON")
        finally:
            cursor.close()


SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)

Base = declarative_base()


def get_db():
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()
