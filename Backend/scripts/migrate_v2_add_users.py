# fichier: scripts/migrate_v2_add_users.py   —   NOUVEAU V3
"""Migration d'une base V2 (sessions sans propriétaire) vers V3 (sessions.user_id).

Usage (depuis backend/, backend ARRÊTÉ) :
    python scripts/migrate_v2_add_users.py --username admin

Étapes : sauvegarde de meta.db -> tables users/auth_tokens -> colonne sessions.user_id
-> compte propriétaire -> attribution des sessions existantes -> vérification.
Qdrant et data/raw ne sont PAS touchés (collections nommées par session_id).
"""
import argparse
import getpass
import re
import sqlite3
import sys
import uuid
from datetime import datetime
from pathlib import Path

# Lancé comme `python scripts/migrate_v2_add_users.py` : rend le paquet `app` importable.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

_USERNAME_RE = re.compile(r"^[a-z0-9._-]{3,32}$")


def _sqlite_path(database_url: str) -> Path:
    prefix = "sqlite:///"
    if not database_url.startswith(prefix):
        raise SystemExit("Seules les bases SQLite (sqlite:///...) sont prises en charge.")
    return Path(database_url[len(prefix):])


def _backup(db_path: Path) -> Path:
    target = db_path.with_name(f"{db_path.name}.bak-{datetime.now():%Y%m%d-%H%M%S}")
    # API de sauvegarde SQLite : copie cohérente, y compris les pages encore dans le WAL.
    source = sqlite3.connect(db_path)
    destination = sqlite3.connect(target)
    try:
        source.backup(destination)
    finally:
        destination.close()
        source.close()
    return target


def _ask_password() -> str:
    password = getpass.getpass("Mot de passe du compte propriétaire (8 à 128 caractères) : ")
    if not 8 <= len(password) <= 128:
        raise SystemExit("Mot de passe invalide : 8 à 128 caractères.")
    if getpass.getpass("Confirmez le mot de passe : ") != password:
        raise SystemExit("Les deux mots de passe ne correspondent pas.")
    return password


def main() -> int:
    parser = argparse.ArgumentParser(description="Migration V2 -> V3 : propriétaire des sessions.")
    parser.add_argument("--username", required=True, help="compte propriétaire des sessions existantes")
    parser.add_argument("--database-url", default=None, help="défaut : DATABASE_URL de la configuration")
    args = parser.parse_args()

    from sqlalchemy import inspect, text

    from app.application.auth_service import normalize_username
    from app.config import get_settings
    from app.domain.entities import User
    from app.infrastructure.db.session import build_engine, build_session_factory
    from app.infrastructure.db.sqlite_user_repository import SqliteUserRepository
    from app.infrastructure.security.password_hasher import Argon2PasswordHasher

    database_url = args.database_url or get_settings().database_url
    db_path = _sqlite_path(database_url)
    if not db_path.exists():
        raise SystemExit(f"Base introuvable : {db_path} (rien à migrer).")

    username = normalize_username(args.username)
    if not _USERNAME_RE.match(username):
        raise SystemExit("Nom d'utilisateur invalide : 3 à 32 caractères parmi [a-z0-9._-].")

    print(f"1) Sauvegarde : {_backup(db_path)}")

    engine = build_engine(database_url)  # create_all : crée users et auth_tokens si absentes
    print("2) Tables users / auth_tokens présentes.")

    columns = {c["name"] for c in inspect(engine).get_columns("sessions")}
    if "user_id" not in columns:
        with engine.begin() as conn:
            # SQLite n'accepte ADD COLUMN ... REFERENCES qu'avec un défaut NULL.
            conn.execute(text("ALTER TABLE sessions ADD COLUMN user_id VARCHAR REFERENCES users(id)"))
            conn.execute(text("CREATE INDEX IF NOT EXISTS ix_sessions_user_id ON sessions (user_id)"))
        print("3) Colonne sessions.user_id ajoutée (+ index).")
    else:
        print("3) Colonne sessions.user_id déjà présente.")

    users = SqliteUserRepository(build_session_factory(engine))
    owner = users.get_by_username(username)
    if owner is None:
        owner = User(
            id=str(uuid.uuid4()),
            username=username,
            password_hash=Argon2PasswordHasher().hash(_ask_password()),
        )
        users.create(owner)
        print(f"4) Compte « {username} » créé.")
    else:
        print(f"4) Compte « {username} » existant réutilisé.")

    with engine.begin() as conn:
        assigned = conn.execute(
            text("UPDATE sessions SET user_id = :uid WHERE user_id IS NULL"), {"uid": owner.id}
        ).rowcount
        orphans = conn.execute(text("SELECT COUNT(*) FROM sessions WHERE user_id IS NULL")).scalar_one()
    print(f"5) {assigned} session(s) attribuée(s) à « {username} ».")
    if orphans:
        print(f"✗ {orphans} session(s) sans propriétaire : migration incomplète.")
        return 1
    print("✓ Migration terminée : aucune session sans propriétaire.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
