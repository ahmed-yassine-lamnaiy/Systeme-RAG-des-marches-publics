# fichier: app/infrastructure/files/disk_file_store.py   —   INCHANGÉ (V2)
import shutil
from pathlib import Path

from app.domain.ports import FileStore


class DiskFileStore(FileStore):
    """
    Rangement SESSION-AWARE :
        data/raw/<session_id>/<document_id>/original.pdf
    Deux sessions peuvent contenir un fichier de même nom SANS collision :
    l'unicité vient de (session_id, document_id), jamais du nom de fichier.
    """

    def __init__(self, raw_dir: Path):
        self._raw_dir = Path(raw_dir)

    def save(self, session_id: str, document_id: str, filename: str, content: bytes) -> str:
        folder = self._raw_dir / session_id / document_id
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / "original.pdf"
        path.write_bytes(content)
        return str(path)

    def read(self, path: str) -> bytes:
        return Path(path).read_bytes()

    def delete_document(self, session_id: str, document_id: str) -> None:
        folder = self._raw_dir / session_id / document_id
        if folder.exists():
            shutil.rmtree(folder, ignore_errors=True)

    def delete_session(self, session_id: str) -> None:
        folder = self._raw_dir / session_id
        if folder.exists():
            shutil.rmtree(folder, ignore_errors=True)
