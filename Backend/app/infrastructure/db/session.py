# fichier: app/infrastructure/db/session.py   —   INCHANGÉ (V2 Final : WAL + busy_timeout + FK)
from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import sessionmaker

from .models import Base


def build_engine(database_url: str) -> Engine:
    is_sqlite = database_url.startswith("sqlite")
    # timeout : le driver sqlite ATTEND (jusqu'à 30 s) au lieu de lever "database is locked".
    connect_args = {"check_same_thread": False, "timeout": 30} if is_sqlite else {}
    engine = create_engine(
        database_url, connect_args=connect_args, future=True, pool_pre_ping=True
    )

    if is_sqlite:

        @event.listens_for(engine, "connect")
        def _sqlite_pragmas(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            # FK ON : cascades Session -> Documents -> Chunks / Messages.
            cursor.execute("PRAGMA foreign_keys=ON")
            # WAL : lecteurs concurrents + 1 writer sans verrou global (uploads simultanés).
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA synchronous=NORMAL")
            # busy_timeout : attend au lieu d'échouer si la base est momentanément verrouillée.
            cursor.execute("PRAGMA busy_timeout=30000")
            cursor.close()

    Base.metadata.create_all(engine)  # crée meta.db + tables manquantes
    return engine


def build_session_factory(engine: Engine) -> sessionmaker:
    # Sessions COURTES : ouvrir -> commit -> fermer. AUCUNE transaction n'est maintenue
    # pendant le parsing PDF, les embeddings ou les appels Qdrant (cf. use cases).
    return sessionmaker(
        bind=engine, autoflush=False, expire_on_commit=False, future=True
    )
