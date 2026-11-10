# fichier: app/infrastructure/parsing/chunker.py   —   INCHANGÉ (V2)
import uuid

from llama_index.core.node_parser import SentenceSplitter

from app.domain.entities import Chunk
from app.domain.layout import ElementType, LayoutElement, PageContent
from app.domain.ports import Chunker


class StructureAwareChunker(Chunker):
    """Découpe structure-aware : une stratégie par type de bloc (V1, inchangé)."""

    def __init__(self, chunk_size: int = 800, chunk_overlap: int = 150):
        self._table_size = chunk_size * 2
        self._key_value_size = chunk_size
        self._splitter = SentenceSplitter(chunk_size=chunk_size, chunk_overlap=chunk_overlap)

    def split(self, document_id: str, pages: list[PageContent]) -> list[Chunk]:
        chunks: list[Chunk] = []
        position = 0
        for page in pages:
            for element in self._attach_headings(page.elements):
                for piece in self._chunk_element(element):
                    piece = piece.strip()
                    if not piece:
                        continue
                    chunks.append(
                        Chunk(
                            id=str(uuid.uuid4()),
                            document_id=document_id,
                            page=page.page_number,
                            position=position,
                            texte=piece,
                            element_type=element.type.value,
                        )
                    )
                    position += 1
        return chunks

    @staticmethod
    def _attach_headings(elements: list[LayoutElement]) -> list[LayoutElement]:
        merged: list[LayoutElement] = []
        pending: str | None = None
        for element in elements:
            if element.type == ElementType.HEADING:
                pending = element.text if pending is None else f"{pending}\n{element.text}"
                continue
            if pending:
                element = LayoutElement(element.type, f"{pending}\n{element.text}")
                pending = None
            merged.append(element)
        if pending:
            merged.append(LayoutElement(ElementType.PARAGRAPH, pending))
        return merged

    def _chunk_element(self, element: LayoutElement) -> list[str]:
        if element.type == ElementType.TABLE:
            return self._chunk_table(element.text)
        if element.type == ElementType.KEY_VALUE:
            return self._chunk_key_value(element.text)
        return self._splitter.split_text(element.text)

    def _chunk_table(self, block: str) -> list[str]:
        if len(block) <= self._table_size:
            return [block]
        lines = block.splitlines()
        header = "\n".join(lines[:2])
        data_rows = [ln for ln in lines[2:] if ln.strip()]
        if not data_rows:
            return [block]
        return self._pack(data_rows, self._table_size, header=header)

    def _chunk_key_value(self, block: str) -> list[str]:
        if len(block) <= self._key_value_size:
            return [block]
        rows = [ln for ln in block.splitlines() if ln.strip()]
        return self._pack(rows, self._key_value_size)

    @staticmethod
    def _pack(rows: list[str], max_size: int, header: str = "") -> list[str]:
        prefix = f"{header}\n" if header else ""
        chunks: list[str] = []
        current: list[str] = []
        length = len(prefix)
        for row in rows:
            if current and length + len(row) + 1 > max_size:
                chunks.append(prefix + "\n".join(current))
                current, length = [], len(prefix)
            current.append(row)
            length += len(row) + 1
        if current:
            chunks.append(prefix + "\n".join(current))
        return chunks


# Alias de compatibilité : container.py instancie RecursiveChunker(chunk_size, overlap).
RecursiveChunker = StructureAwareChunker
