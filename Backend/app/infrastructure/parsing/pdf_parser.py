# fichier: app/infrastructure/parsing/pdf_parser.py   —   MODIFIÉ (scans : décision OCR, prétraitement, tableaux, FR/AR)
"""Parser PDF layout-aware pour documents administratifs natifs ET scannés.

Par page :
1. Décision OCR : la couche de texte native est évaluée (validité des caractères, plausibilité
   des mots, texte invisible, couverture par une image, étendue verticale) au lieu d'un simple
   seuil de 20 caractères. En cas de doute, natif et OCR sont comparés : le meilleur est gardé.
2. Prétraitement avant Tesseract : fond normalisé (fonds gris), contraste, binarisation
   d'Otsu, débruitage, redressement, traits de tableau détectés puis effacés. L'encre colorée
   (stylo bleu, tampons, dateurs) est SÉPARÉE de l'encre imprimée et lue à part : un « 1 »
   manuscrit collé au « : » imprimé n'est plus lu « 1:40 », un tampon ne masque plus le texte.
3. Tableaux : find_tables (PDF natif), grille de traits détectée dans l'image (scan, cellules
   vides relues isolément), sinon alignement spatial (« rivières » de blanc) -> Markdown.
4. FR/AR : une langue par passe Tesseract (jamais « fra+ara ») ; seuls les segments peu sûrs
   sont relus en arabe ; l'ordre des mots est reconstruit depuis les coordonnées avec un
   algorithme bidi simplifié (segments LTR / RTL, nombres neutres).

Dépendances : PyMuPDF, NumPy, Pillow, pytesseract (aucune nouvelle dépendance).
"""
from __future__ import annotations

import logging
import math
import re
import statistics
import unicodedata
from bisect import bisect_right
from dataclasses import dataclass

import fitz  # PyMuPDF
import numpy as np
from PIL import Image, ImageFilter

from app.config import get_settings
from app.domain.layout import ElementType, LayoutElement, PageContent
from app.domain.ports import DocumentParser

logger = logging.getLogger(__name__)

# ---- 1. Décision OCR ----
_MIN_TEXT_QUALITY = 0.6          # caractères valides x mots plausibles (0..1)
_SCAN_IMAGE_COVERAGE = 0.6       # part de la page couverte par des images => page scannée
_INVISIBLE_TEXT_RATIO = 0.5      # couche OCR invisible déposée par le scanner
_MIN_VERTICAL_SPREAD = 0.5       # texte natif cantonné à une bande (ex : une ligne d'en-tête)
_NATIVE_KEEP_RATIO = 0.9         # natif gardé s'il a >= 90 % des mots plausibles de l'OCR
_HYBRID_MIN_IMAGE_AREA = 0.2     # grande image sans texte natif d'une page native -> OCR
_HYBRID_MAX_NATIVE_WORDS = 5

# ---- 2. Prétraitement d'image ----
_COLOUR_LOCAL_CHROMA = 18        # chroma moyenne de l'encre voisine (7x7) : encre colorée
_COLOUR_PIXEL_CHROMA = 6         # le pixel lui-même doit être teinté (le noir sous un tampon reste noir)
_COLOUR_GROW_STEPS = 3           # hystérésis : tout le trait coloré, même ses pixels peu teintés
_MIN_COLOUR_INK_PX = 200         # en dessous, pas de passe OCR sur l'encre colorée
_MAX_INK_THRESHOLD = 200
_MAX_SKEW_DEG = 5.0
_MIN_SKEW_DEG = 0.5

# ---- 3. Traits de tableau dans l'image ----
_H_RULE_MIN_MM = 15
_V_RULE_MIN_MM = 10
_RULE_MAX_THICKNESS_MM = 1.5
_RULE_JOIN_MM = 1.5
_CELL_INSET_MM = 0.8             # marge intérieure d'une cellule relue isolément
_MIN_CELL_INK_PX = 30
_TALL_BAND = 2.5                 # bande de grille bien plus haute que les autres : plusieurs lignes

# ---- 4. Tesseract & langues ----
_RTL_LANGS = {"ara", "fas", "urd", "pus", "heb", "yid", "uig", "syr", "div"}
_RECHECK_CONF = 80               # segment latin moins sûr : relu isolément
_MIN_SEGMENT_CONF = 50           # aucune lecture plus sûre : débris (logo, signature) écarté
_RTL_MIN_CONF = 60               # texte arabe absent de la passe latine : ajouté s'il est sûr
_DIGIT_LANG = "eng"              # modèle latin de référence pour voter sur les nombres
_CROSSBAR_RUN = 0.6              # barre d'un « 4 » : trait continu sur >= 60 % de la largeur
_STRIP_PAD_PX = 20
_OCR_TIMEOUT_S = 180

# ---- Mise en page (unités : hauteur de mot médiane / largeur de caractère médiane) ----
_SAME_LINE = 0.5
_SEGMENT_GAP_CHARS = 2.5         # blanc horizontal qui sépare deux colonnes / segments
_INLINE_GAP_CHARS = 8            # hors tableau : « Libellé :      valeur » reste une seule ligne
_TABLE_ROW_GAP = 2.0
_CONTINUATION_GAP = 0.8          # ligne mono-cellule rattachée à la ligne de tableau précédente
_BLOCK_GAP = 1.0
_COLUMN_RIVER_TOLERANCE = 0.2    # part des lignes autorisées à déborder sur une séparation
_MAX_COLUMNS = 15
_SHORT_CELL_WORDS = 4

_ARABIC_RE = re.compile(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]")
_VOWELS = set("aeiouyàâäéèêëîïôöûùüÿœæ")
_SHORT_WORDS = set("ldsnjmtcayà") | {"و"}
_NOISE_CHARS = set("|_[]{}~¦")
_NUMERIC_RE = re.compile(r"[\d\s.,/%:-]+")
_DIGIT_LOOKALIKES = {"l": "1", "I": "1", "Ï": "1", "Î": "1", "í": "1", "|": "1", "!": "1", "O": "0", "o": "0"}


@dataclass(slots=True)
class _Word:
    x0: float
    y0: float
    x1: float
    y1: float
    text: str
    conf: float = 100.0

    @property
    def cx(self) -> float:
        return (self.x0 + self.x1) / 2

    @property
    def cy(self) -> float:
        return (self.y0 + self.y1) / 2

    @property
    def h(self) -> float:
        return self.y1 - self.y0

    @property
    def w(self) -> float:
        return self.x1 - self.x0


@dataclass
class _Fragment:
    type: ElementType
    bbox: fitz.Rect
    text: str


@dataclass
class _Rule:
    pos: float      # y d'un trait horizontal, x d'un trait vertical
    start: float
    end: float


@dataclass
class _Grid:
    xs: list[float]  # bords de colonnes
    ys: list[float]  # bords de bandes (lignes de tableau)

    @property
    def bbox(self) -> fitz.Rect:
        return fitz.Rect(self.xs[0], self.ys[0], self.xs[-1], self.ys[-1])


@dataclass
class _TextLayer:
    words: list[_Word]
    n_chars: int
    quality: float
    plausible: int
    invisible_ratio: float
    image_coverage: float
    vertical_spread: float


@dataclass
class _OcrResult:
    words: list[_Word]
    grids: list[_Grid]
    plausible: int


class PyMuPdfParser(DocumentParser):
    """Parser layout-aware : texte natif fiable ou OCR prétraité ; tableaux -> Markdown."""

    def __init__(
        self,
        min_chars_for_text: int = 20,
        *,
        ocr_dpi: int = 300,
        ocr_psm: int = 11,
        separate_colour_ink: bool = True,
    ):
        settings = get_settings()
        self._ocr_languages = settings.ocr_languages
        self._min_chars = min_chars_for_text
        self._dpi = ocr_dpi
        self._psm = ocr_psm  # 11 = texte épars : l'ordre de lecture est reconstruit ensuite
        self._separate_colour = separate_colour_ink
        self._tesseract = None
        self._ocr_checked = False
        self._primary_lang: str | None = None
        self._rtl_lang: str | None = None
        self._digit_lang: str | None = None

    def extract(self, path: str) -> list[PageContent]:
        pages: list[PageContent] = []
        with fitz.open(path) as doc:
            for i, page in enumerate(doc, start=1):
                pages.append(self._extract_page(page, i))
        return pages

    def _extract_page(self, page: "fitz.Page", index: int) -> PageContent:
        layer = self._read_text_layer(page)
        words, grids = layer.words, []
        fragments: list[_Fragment] = []

        reason = self._ocr_reason(layer)
        ocr = None
        if reason:
            logger.info("Page %s -> OCR : %s", index, reason)
            ocr = self._ocr(page, page.rect)
            if ocr is not None and 0 < layer.plausible and layer.plausible >= _NATIVE_KEEP_RATIO * ocr.plausible:
                logger.info(
                    "Page %s : texte natif conservé (%s mots plausibles contre %s par OCR).",
                    index, layer.plausible, ocr.plausible,
                )
                ocr = None

        if ocr is not None:
            words, grids = ocr.words, ocr.grids
        else:
            fragments, words = self._native_tables(page, words)
            if reason is None:  # page native : OCR des seules grandes images sans texte
                for rect in self._image_regions_without_text(page, words):
                    region = self._ocr(page, rect)
                    if region is not None:
                        _, words = _partition(words, rect)
                        words = words + region.words
                        grids = grids + region.grids

        fragments += _layout(words, grids)
        return PageContent(page_number=index, elements=self._merge_layout(fragments))

    # ---- 1. Évaluation de la couche de texte native ----
    def _read_text_layer(self, page: "fitz.Page") -> _TextLayer:
        words = [
            _Word(x0, y0, x1, y1, text)
            for x0, y0, x1, y1, text, *_ in page.get_text("words")
            if text.strip()
        ]
        quality, plausible = _text_quality(" ".join(w.text for w in words))
        page_area = page.rect.get_area() or 1.0
        image_area = 0.0
        for info in page.get_image_info():
            rect = fitz.Rect(info["bbox"]) & page.rect
            if not rect.is_empty:
                image_area += rect.get_area()
        spread = (
            (max(w.y1 for w in words) - min(w.y0 for w in words)) / page.rect.height if words else 0.0
        )
        return _TextLayer(
            words=words,
            n_chars=sum(len(w.text) for w in words),
            quality=quality,
            plausible=plausible,
            invisible_ratio=_invisible_ratio(page),
            image_coverage=min(1.0, image_area / page_area),
            vertical_spread=spread,
        )

    def _ocr_reason(self, layer: _TextLayer) -> str | None:
        """Pourquoi la couche native n'est pas fiable (None : elle l'est)."""
        if layer.n_chars < self._min_chars:
            return "texte natif absent ou trop court"
        if layer.quality < _MIN_TEXT_QUALITY:
            return f"texte natif illisible (qualité {layer.quality:.2f})"
        if layer.image_coverage >= _SCAN_IMAGE_COVERAGE:
            if layer.invisible_ratio >= _INVISIBLE_TEXT_RATIO:
                return "page scannée avec couche OCR invisible du scanner"
            if layer.vertical_spread < _MIN_VERTICAL_SPREAD:
                return "page scannée : texte natif limité à une zone"
        return None

    def _native_tables(
        self, page: "fitz.Page", words: list[_Word]
    ) -> tuple[list[_Fragment], list[_Word]]:
        """Tableaux à traits vectoriels (find_tables) ; leurs mots sont retirés du reste."""
        try:
            tables = page.find_tables().tables
        except Exception as exc:
            logger.debug("find_tables échoué : %s", exc)
            return [], words
        fragments: list[_Fragment] = []
        for table in tables:
            if table.row_count < 2 or table.col_count < 2:
                continue
            markdown = (table.to_markdown() or "").strip()
            if not markdown:
                continue
            rect = fitz.Rect(table.bbox)
            _, words = _partition(words, rect)
            fragments.append(_Fragment(ElementType.TABLE, rect, markdown))
        return fragments, words

    def _image_regions_without_text(self, page: "fitz.Page", words: list[_Word]) -> list[fitz.Rect]:
        page_area = page.rect.get_area() or 1.0
        regions: list[fitz.Rect] = []
        for info in page.get_image_info():
            rect = fitz.Rect(info["bbox"]) & page.rect
            if rect.is_empty or rect.get_area() < _HYBRID_MIN_IMAGE_AREA * page_area:
                continue
            if sum(1 for w in words if _inside(w, rect)) < _HYBRID_MAX_NATIVE_WORDS:
                regions.append(rect)
        return regions

    # ---- 2 & 4. OCR prétraité, FR puis AR ----
    def _ocr_ready(self) -> bool:
        if not self._ocr_checked:
            self._ocr_checked = True
            try:
                import pytesseract

                available = set(pytesseract.get_languages(config=""))
            except Exception as exc:
                logger.warning("OCR désactivé : Tesseract indisponible (%s).", exc)
                return False
            wanted = [lang for lang in self._ocr_languages.split("+") if lang]
            missing = [lang for lang in wanted if lang not in available]
            if missing:
                logger.warning("Langue(s) Tesseract absente(s) : %s", ", ".join(missing))
            ltr = [lang for lang in wanted if lang in available and lang not in _RTL_LANGS]
            rtl = [lang for lang in wanted if lang in available and lang in _RTL_LANGS]
            if not ltr and not rtl:
                logger.warning("OCR désactivé : aucune langue Tesseract utilisable.")
                return False
            # Une langue par passe : jamais "fra+ara" ensemble (ordre des mots détruit).
            self._primary_lang = "+".join(ltr or rtl)
            self._rtl_lang = "+".join(rtl) if ltr and rtl else None
            self._digit_lang = _DIGIT_LANG if _DIGIT_LANG in available and _DIGIT_LANG not in wanted else None
            self._tesseract = pytesseract
        return self._tesseract is not None

    def _ocr(self, page: "fitz.Page", clip: fitz.Rect) -> _OcrResult | None:
        """OCR prétraité d'une zone ; mots et grilles renvoyés en coordonnées PDF (points)."""
        if not self._ocr_ready():
            return None
        zoom = self._dpi / 72
        px_per_mm = self._dpi / 25.4
        try:
            pix = page.get_pixmap(
                matrix=fitz.Matrix(zoom, zoom), clip=clip, colorspace=fitz.csRGB, alpha=False
            )
            rgb = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, 3)
            ink = _binarize(np.array(Image.fromarray(rgb).convert("L")))
            angle = _estimate_skew(ink)
            if angle:
                # Rotation de l'image couleur AVANT binarisation : un masque binaire tourné est crénelé.
                logger.debug("Redressement de %.2f°", angle)
                rgb = np.asarray(
                    Image.fromarray(rgb).rotate(angle, resample=Image.Resampling.BICUBIC, fillcolor=(255, 255, 255))
                )
                ink = _binarize(np.array(Image.fromarray(rgb).convert("L")))
            colour = _colour_ink(rgb, ink) if self._separate_colour else np.zeros_like(ink)
            printed = _median3(ink & ~colour)
            printed, h_rules, v_rules = _extract_rules(printed, px_per_mm)
            pixel_grids = _grids_from_rules(h_rules, v_rules, _RULE_JOIN_MM * px_per_mm)
            words = self._read_ink(printed)
            if colour.sum() >= _MIN_COLOUR_INK_PX:
                # Annotations colorées (peu nombreuses) : toutes relues ; « 1 » manuscrits vérifiés.
                words += _unbarred_fours_to_ones(colour, self._read_ink(colour, recheck_conf=101))
            words += self._read_empty_cells(printed | colour, pixel_grids, words, px_per_mm)
        except Exception as exc:
            logger.warning("OCR échoué : %s", exc)
            return None

        ox, oy, scale = pix.x / zoom, pix.y / zoom, 1 / zoom
        words = [
            _Word(ox + w.x0 * scale, oy + w.y0 * scale, ox + w.x1 * scale, oy + w.y1 * scale, w.text, w.conf)
            for w in words
        ]
        grids = [
            _Grid([ox + x * scale for x in xs], [oy + y * scale for y in ys]) for xs, ys in pixel_grids
        ]
        return _OcrResult(words, grids, _text_quality(" ".join(w.text for w in words))[1])

    def _read_ink(self, ink: np.ndarray, recheck_conf: float = _RECHECK_CONF) -> list[_Word]:
        """Une couche d'encre : une passe pleine page PAR LANGUE (arbitrage par segment),
        relecture isolée des segments latins incertains, débris écartés."""
        image = _to_image(ink)
        words = self._tesseract_words(image, self._primary_lang, self._psm)
        if self._rtl_lang:
            words = _arbitrate_scripts(words, self._tesseract_words(image, self._rtl_lang, self._psm))
        return [w for w in self._reread_uncertain(image, words, recheck_conf) if not _is_noise(w)]

    def _read_empty_cells(
        self, ink: np.ndarray, grids: list[tuple[list[float], list[float]]], words: list[_Word], px_per_mm: float
    ) -> list[_Word]:
        """Relit isolément les cellules de grille encrées mais vides après la passe pleine page :
        Tesseract y ignore souvent un caractère seul (« 1 », « U »)."""
        inset = int(_CELL_INSET_MM * px_per_mm)
        boxes: list[tuple[int, int, int, int]] = []
        for xs, ys in grids:
            for top, bottom in zip(ys, ys[1:]):
                for left, right in zip(xs, xs[1:]):
                    box = (int(left) + inset, int(top) + inset, int(right) - inset, int(bottom) - inset)
                    if box[2] - box[0] < 4 or box[3] - box[1] < 4:
                        continue
                    if any(box[0] <= w.cx <= box[2] and box[1] <= w.cy <= box[3] for w in words):
                        continue
                    if ink[box[1] : box[3], box[0] : box[2]].sum() >= _MIN_CELL_INK_PX:
                        boxes.append(box)
        if not boxes:
            return []
        found = self._read_boxes(_to_image(ink), boxes, self._primary_lang, psm=6)
        return [w for cell in found for w in cell if not _is_noise(w)]

    def _read_boxes(
        self, image: Image.Image, boxes: list[tuple[int, int, int, int]], lang: str, psm: int
    ) -> list[list[_Word]]:
        """OCR de plusieurs zones en UN appel Tesseract (zones empilées) ; mots remis en place."""
        strip, tops = _stack_crops(image, boxes)
        found: list[list[_Word]] = [[] for _ in boxes]
        for w in self._tesseract_words(strip, lang, psm):
            k = bisect_right(tops, w.cy) - 1
            if k < 0:
                continue
            dx, dy = boxes[k][0] - _STRIP_PAD_PX, boxes[k][1] - tops[k]
            found[k].append(_Word(w.x0 + dx, w.y0 + dy, w.x1 + dx, w.y1 + dy, w.text, w.conf))
        return found

    def _tesseract_words(self, image: Image.Image, lang: str, psm: int) -> list[_Word]:
        data = self._tesseract.image_to_data(
            image,
            lang=lang,
            config=f"--psm {psm} --dpi {self._dpi} -c tessedit_do_invert=0",
            output_type=self._tesseract.Output.DICT,
            timeout=_OCR_TIMEOUT_S,
        )
        words: list[_Word] = []
        for text, conf, left, top, width, height in zip(
            data["text"], data["conf"], data["left"], data["top"], data["width"], data["height"]
        ):
            text, conf = str(text).strip(), float(conf)
            if text and conf >= 0:
                words.append(_Word(left, top, left + width, top + height, text, conf))
        return words

    def _reread_uncertain(
        self, image: Image.Image, words: list[_Word], recheck_conf: float = _RECHECK_CONF
    ) -> list[_Word]:
        """Relit isolément les segments latins peu sûrs de la passe pleine page.

        La confiance de Tesseract par mot est instable sur une page entière (un mot juste peut
        sortir à 0) : on compare donc des lectures de SEGMENTS. La plus confiante l'emporte ;
        les nombres font l'objet d'un vote avec un second modèle latin. Sans lecture
        suffisamment sûre, le segment est écarté (débris de logo, de signature…).
        """
        latin = [w for w in words if not _ARABIC_RE.search(w.text)]
        if not latin:
            return words
        gap = _SEGMENT_GAP_CHARS * _char_width(latin)
        candidates = [
            seg
            for line in _group_lines(latin)
            for seg in _split_segments(line, gap)
            if _mean_conf(seg) < recheck_conf
        ]
        if not candidates:
            return words

        boxes = []
        for seg in candidates:
            h = _median([w.h for w in seg])
            boxes.append((
                max(0, int(min(w.x0 for w in seg) - 0.5 * h)),
                max(0, int(min(w.y0 for w in seg) - 0.25 * h)),
                min(image.width, int(max(w.x1 for w in seg) + 0.5 * h) + 1),
                min(image.height, int(max(w.y1 for w in seg) + 0.25 * h) + 1),
            ))
        reading = self._read_boxes(image, boxes, self._primary_lang, psm=6)
        digits = self._read_boxes(image, boxes, self._digit_lang, psm=6) if self._digit_lang else None

        replaced: set[int] = set()
        kept: list[_Word] = []
        for i, seg in enumerate(candidates):
            top, bottom = min(w.y0 for w in seg), max(w.y1 for w in seg)
            alt = [w for w in reading[i] if top <= w.cy <= bottom]  # pas la ligne voisine du cadrage
            best = alt if alt and _mean_conf(alt) > _mean_conf(seg) else seg
            replaced.update(id(w) for w in seg)
            if _mean_conf(best) >= _MIN_SEGMENT_CONF:
                kept.extend(_vote_numbers(best, digits[i]) if digits else best)
        return [w for w in words if id(w) not in replaced] + kept

    # ---- Assemblage final ----
    def _merge_layout(self, fragments: list[_Fragment]) -> list[LayoutElement]:
        fragments.sort(key=lambda f: (f.bbox.y0, f.bbox.x0))
        elements: list[LayoutElement] = []
        for f in fragments:
            text = self._clean(f.text)
            if text:
                elements.append(LayoutElement(type=f.type, text=text))
        return elements

    @staticmethod
    def _clean(text: str) -> str:
        text = unicodedata.normalize("NFKC", text)
        text = re.sub(r"-\n(\w)", r"\1", text)
        text = re.sub(r"[ \t]+", " ", text)
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text.strip()


# =============================== 1. Qualité d'une couche de texte ===============================
def _text_quality(text: str) -> tuple[float, int]:
    """(qualité 0..1, nombre de mots plausibles) = caractères valides x mots plausibles."""
    chars = [c for c in text if not c.isspace()]
    tokens = re.findall(r"\w+", text)
    if not chars or not tokens:
        return 0.0, 0
    valid = sum(1 for c in chars if _is_valid_char(c)) / len(chars)
    plausible = sum(1 for t in tokens if _is_plausible_token(t))
    return valid * plausible / len(tokens), plausible


def _is_valid_char(c: str) -> bool:
    category = unicodedata.category(c)  # U+FFFD, zone privée, contrôles -> invalides
    return category[0] in "LNP" or category in ("Sc", "Sm", "Mn") or c in "°№"


def _is_plausible_token(token: str) -> bool:
    if token.isdigit():
        return True
    if "_" in token:
        return False
    if _ARABIC_RE.search(token):
        return token == "و" or (len(token) >= 2 and all(_ARABIC_RE.match(c) or c.isdigit() for c in token))
    if len(token) == 1:
        return token.lower() in _SHORT_WORDS
    if token.isalpha():
        if token.isupper() and len(token) <= 5:  # sigles : DH, HT, TTC, CNSS
            return True
        has_vowel = any(c in _VOWELS for c in token.lower())
        return has_vowel and (token.islower() or token.isupper() or token.istitle())
    return len(token) <= 12 and any(c.isdigit() for c in token)  # codes : N15, A4, 2026TVA


def _invisible_ratio(page: "fitz.Page") -> float:
    """Part des caractères invisibles (render mode 3 / opacité nulle) : couche OCR de scanner."""
    try:
        spans = page.get_texttrace()
    except Exception:
        return 0.0
    total = sum(len(s["chars"]) for s in spans)
    hidden = sum(len(s["chars"]) for s in spans if s.get("type") == 3 or s.get("opacity", 1) == 0)
    return hidden / total if total else 0.0


def _is_noise(word: _Word) -> bool:
    """Débris sans lettre ni chiffre : ponctuation isolée peu sûre, restes de traits."""
    if any(c.isalnum() for c in word.text):
        return False
    return word.conf < 50 or set(word.text) <= _NOISE_CHARS


def _is_numeric(text: str) -> bool:
    alnum = [c for c in text if c.isalnum()]
    return bool(alnum) and sum(c.isdigit() for c in alnum) * 2 >= len(alnum)


def _vote_numbers(words: list[_Word], rivals: list[_Word]) -> list[_Word]:
    """Nombres : la lecture du modèle de référence remplace celle du modèle principal
    quand elle porte sur le même emplacement, est aussi numérique et plus sûre."""

    def overlap(a: _Word, b: _Word) -> float:
        return min(a.x1, b.x1) - max(a.x0, b.x0)

    voted = []
    for w in words:
        if _is_numeric(w.text) and rivals:
            rival = max(rivals, key=lambda r: overlap(r, w))
            if (
                overlap(rival, w) > 0.5 * min(rival.w, w.w)
                and _is_numeric(rival.text)
                and rival.conf > w.conf
            ):
                w = _Word(w.x0, w.y0, w.x1, w.y1, rival.text, rival.conf)
        voted.append(w)
    return voted


def _unbarred_fours_to_ones(ink: np.ndarray, words: list[_Word]) -> list[_Word]:
    """Encre manuscrite : un « 1 » à long empattement est lu « 4 » par Tesseract (« 10 » -> « 40 »).
    Un vrai « 4 » possède une barre horizontale continue dans sa moitié basse ; sinon c'est un « 1 »."""
    for w in words:
        if "4" not in w.text or not _is_numeric(w.text):
            continue
        box = ink[int(w.y0) : int(w.y1) + 1, int(w.x0) : int(w.x1) + 1]
        glyphs = _runs(box.any(axis=0))
        if len(glyphs) != len(w.text):
            continue
        chars = list(w.text)
        for i, (a, b) in enumerate(glyphs):
            if chars[i] != "4":
                continue
            glyph = box[:, a:b]
            rows = np.flatnonzero(glyph.any(axis=1))
            glyph = glyph[rows[0] : rows[-1] + 1]
            lower = glyph[int(0.5 * len(glyph)) : int(0.85 * len(glyph)) + 1]
            longest = max((e - s for row in lower for s, e in _runs(row)), default=0)
            if longest < _CROSSBAR_RUN * glyph.shape[1]:
                chars[i] = "1"
        w.text = "".join(chars)
    return words


def _runs(mask: np.ndarray) -> list[tuple[int, int]]:
    """Plages [début, fin) des valeurs vraies d'un vecteur booléen."""
    edges = np.flatnonzero(np.diff(np.concatenate(([0], mask.astype(np.int8), [0]))))
    return list(zip(edges[::2].tolist(), edges[1::2].tolist()))


def _arbitrate_scripts(latin: list[_Word], rtl: list[_Word]) -> list[_Word]:
    """Passe latine contre passe arabe, zone par zone : un segment lu en arabe remplace les mots
    latins qu'il recouvre s'il est plus sûr qu'eux (de l'arabe lu en latin donne un charabia peu sûr)."""
    arabic = [w for w in rtl if _is_arabic_reading([w])]
    if not arabic:
        return latin
    gap = _SEGMENT_GAP_CHARS * _char_width(arabic)
    removed: set[int] = set()
    added: list[_Word] = []
    for line in _group_lines(arabic):
        for seg in _split_segments(line, gap):
            box = _bbox(seg)
            rivals = [w for w in latin if w.x0 < box.x1 and w.x1 > box.x0 and w.y0 < box.y1 and w.y1 > box.y0]
            conf = _mean_conf(seg)
            if conf >= _RTL_MIN_CONF and conf > _mean_conf(rivals):
                removed.update(id(w) for w in rivals)
                added.extend(seg)
    return [w for w in latin if id(w) not in removed] + added


# =============================== 2. Prétraitement d'image ===============================
def _binarize(gray: np.ndarray) -> np.ndarray:
    """Fond normalisé -> contraste étiré -> Otsu -> médian 3x3. Renvoie le masque d'encre."""
    gray = _stretch_contrast(_flatten_background(gray))
    return _median3(gray <= min(_otsu_threshold(gray), _MAX_INK_THRESHOLD))


def _colour_ink(rgb: np.ndarray, ink: np.ndarray) -> np.ndarray:
    """Encre colorée (stylo, tampon, dateur) : germes = pixels teintés dans un voisinage teinté,
    puis croissance le long de l'encre connexe (le trait entier, pas seulement ses pixels saturés)."""
    chroma = rgb.max(axis=2) - rgb.min(axis=2)
    window = ImageFilter.BoxBlur(3)
    tinted = np.asarray(Image.fromarray(np.where(ink, chroma, 0).astype(np.uint8)).filter(window), dtype=np.float32)
    density = np.asarray(Image.fromarray(ink.astype(np.uint8) * 255).filter(window), dtype=np.float32) / 255
    local = tinted / np.maximum(density, 1e-3)
    colour = ink & (chroma > _COLOUR_PIXEL_CHROMA) & (local > _COLOUR_LOCAL_CHROMA)
    for _ in range(_COLOUR_GROW_STEPS):
        grown = Image.fromarray(colour.astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(3))
        colour = ink & (np.asarray(grown) > 127)
    return colour


def _median3(mask: np.ndarray) -> np.ndarray:
    denoised = Image.fromarray(mask.astype(np.uint8) * 255).filter(ImageFilter.MedianFilter(3))
    return np.asarray(denoised) > 127


def _to_image(ink: np.ndarray) -> Image.Image:
    return Image.fromarray(np.where(ink, 0, 255).astype(np.uint8))


def _flatten_background(gray: np.ndarray) -> np.ndarray:
    """Divise par une estimation du fond : fonds gris, jaunis et éclairage inégal -> blanc."""
    if min(gray.shape) < 64:
        return gray
    image = Image.fromarray(gray)
    background = (
        image.reduce(8)
        .filter(ImageFilter.MaxFilter(5))  # le texte (fin) disparaît, le fond reste
        .filter(ImageFilter.GaussianBlur(2))
        .resize(image.size, Image.Resampling.BILINEAR)
    )
    bg = np.maximum(np.asarray(background, dtype=np.float32), 1.0)
    return np.clip(gray / bg * 255.0, 0, 255).astype(np.uint8)


def _stretch_contrast(gray: np.ndarray) -> np.ndarray:
    """Les 0,5 % de pixels les plus sombres deviennent noirs ; le fond n'est jamais étiré."""
    cumulative = np.cumsum(np.bincount(gray.ravel(), minlength=256))
    low = min(int(np.searchsorted(cumulative, 0.005 * gray.size)), 120)
    lut = np.clip((np.arange(256) - low) * 255.0 / (255 - low), 0, 255).astype(np.uint8)
    return lut[gray]


def _otsu_threshold(gray: np.ndarray) -> int:
    hist = np.bincount(gray.ravel(), minlength=256).astype(np.float64)
    total = hist.sum()
    w0 = np.cumsum(hist)
    w1 = total - w0
    m0 = np.cumsum(hist * np.arange(256))
    with np.errstate(divide="ignore", invalid="ignore"):
        between = (m0[-1] * w0 / total - m0) ** 2 / (w0 * w1)
    return int(np.nanargmax(between)) if np.isfinite(between).any() else 127


def _estimate_skew(ink: np.ndarray) -> float:
    """Angle (°) qui rend les lignes de texte horizontales (profil de projection le plus net)."""
    if ink.mean() < 0.001:
        return 0.0
    small = Image.fromarray(ink.astype(np.uint8) * 255).reduce(max(1, ink.shape[1] // 800))

    def sharpness(angle: float) -> float:
        rotated = small.rotate(angle, resample=Image.Resampling.BILINEAR, fillcolor=0)
        profile = np.asarray(rotated, dtype=np.float32).sum(axis=1)
        return float(np.square(np.diff(profile)).sum())

    coarse = max(np.arange(-_MAX_SKEW_DEG, _MAX_SKEW_DEG + 0.01, 0.5), key=sharpness)
    best = float(max(np.arange(coarse - 0.4, coarse + 0.41, 0.1), key=sharpness))
    if abs(best) < _MIN_SKEW_DEG or sharpness(best) <= 1.02 * sharpness(0.0):
        return 0.0
    return round(best, 2)


def _stack_crops(image: Image.Image, boxes: list[tuple[int, int, int, int]]) -> tuple[Image.Image, list[int]]:
    """Empile des zones de l'image (séparées par du blanc) ; renvoie l'image et le haut de chaque zone."""
    crops = [image.crop(box) for box in boxes]
    width = max(c.width for c in crops) + 2 * _STRIP_PAD_PX
    height = sum(c.height for c in crops) + _STRIP_PAD_PX * (len(crops) + 1)
    strip = Image.new("L", (width, height), 255)
    tops, y = [], _STRIP_PAD_PX
    for crop in crops:
        strip.paste(crop, (_STRIP_PAD_PX, y))
        tops.append(y)
        y += crop.height + _STRIP_PAD_PX
    return strip, tops


# =============================== 3. Traits et grilles de tableau (image) ===============================
def _extract_rules(ink: np.ndarray, px_per_mm: float) -> tuple[np.ndarray, list[_Rule], list[_Rule]]:
    """Détecte les traits horizontaux/verticaux longs puis les efface du masque d'encre ; les traits
    de lettre qui les TRAVERSENT (jambage sous un soulignement, chiffre collé à un bord) sont gardés."""
    max_thickness = _RULE_MAX_THICKNESS_MM * px_per_mm + 3
    horizontal = _long_strokes(ink, _H_RULE_MIN_MM * px_per_mm, max_thickness)
    vertical = _long_strokes(ink.T, _V_RULE_MIN_MM * px_per_mm, max_thickness)
    rules = np.zeros_like(ink)
    for r0, r1, c0, c1 in horizontal:
        rules[r0 : r1 + 1, c0:c1] = True
    for r0, r1, c0, c1 in vertical:
        rules[c0:c1, r0 : r1 + 1] = True
    text = ink & ~rules
    cleaned = text.copy()
    height, width = ink.shape
    for r0, r1, c0, c1 in horizontal:
        if 0 < r0 and r1 + 1 < height:
            crossing = text[r0 - 1, c0:c1] & text[r1 + 1, c0:c1]
            cleaned[r0 : r1 + 1, c0:c1] |= ink[r0 : r1 + 1, c0:c1] & crossing[None, :]
    for r0, r1, c0, c1 in vertical:
        if 0 < r0 and r1 + 1 < width:
            crossing = text[c0:c1, r0 - 1] & text[c0:c1, r1 + 1]
            cleaned[c0:c1, r0 : r1 + 1] |= ink[c0:c1, r0 : r1 + 1] & crossing[:, None]
    h_rules = [_Rule((r0 + r1) / 2, c0, c1) for r0, r1, c0, c1 in horizontal]
    v_rules = [_Rule((r0 + r1) / 2, c0, c1) for r0, r1, c0, c1 in vertical]
    return cleaned, h_rules, v_rules


def _long_strokes(mask: np.ndarray, min_len: float, max_thickness: float) -> list[tuple[int, int, int, int]]:
    """Traits longs et fins le long des lignes du masque : (r0, r1, c0, c1).

    Tolère les coupures (2 px) et l'ondulation (1 px) d'un trait scanné ; les aplats épais
    (logos, bandeaux) sont écartés par l'épaisseur maximale.
    """
    tolerant = mask.copy()
    for shift in (1, 2):
        tolerant[:, shift:] |= mask[:, :-shift]
        tolerant[:, :-shift] |= mask[:, shift:]
    wavy = tolerant.copy()
    wavy[1:] |= tolerant[:-1]
    wavy[:-1] |= tolerant[1:]
    edges = np.diff(np.pad(wavy, ((0, 0), (1, 1))).astype(np.int8), axis=1)
    rows, starts = np.nonzero(edges == 1)
    _, ends = np.nonzero(edges == -1)
    long = (ends - starts) >= min_len

    strokes: list[list[int]] = []
    active: list[list[int]] = []
    for r, c0, c1 in zip(rows[long].tolist(), starts[long].tolist(), ends[long].tolist()):
        active = [s for s in active if s[1] >= r - 1]
        for s in active:
            if c0 < s[3] and c1 > s[2]:
                s[1], s[2], s[3] = r, min(s[2], c0), max(s[3], c1)
                break
        else:
            stroke = [r, r, c0, c1]
            active.append(stroke)
            strokes.append(stroke)
    return [tuple(s) for s in strokes if s[1] - s[0] + 1 <= max_thickness]


def _grids_from_rules(
    h_rules: list[_Rule], v_rules: list[_Rule], tol: float
) -> list[tuple[list[float], list[float]]]:
    """Regroupe les traits qui se croisent en grilles ; un simple cadre (1 colonne) est ignoré."""
    parent = list(range(len(h_rules) + len(v_rules)))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i, h in enumerate(h_rules):
        for j, v in enumerate(v_rules):
            if h.start - tol <= v.pos <= h.end + tol and v.start - tol <= h.pos <= v.end + tol:
                parent[find(i)] = find(len(h_rules) + j)

    groups: dict[int, tuple[list[_Rule], list[_Rule]]] = {}
    for i, h in enumerate(h_rules):
        groups.setdefault(find(i), ([], []))[0].append(h)
    for j, v in enumerate(v_rules):
        groups.setdefault(find(len(h_rules) + j), ([], []))[1].append(v)

    grids = []
    for hs, vs in groups.values():
        if len(hs) < 2 or len(vs) < 2:
            continue
        x0 = min([h.start for h in hs] + [v.pos for v in vs])
        x1 = max([h.end for h in hs] + [v.pos for v in vs])
        y0 = min([v.start for v in vs] + [h.pos for h in hs])
        y1 = max([v.end for v in vs] + [h.pos for h in hs])
        xs = _merge_close(sorted([x0, x1] + [v.pos for v in vs]), tol)
        ys = _merge_close(sorted([y0, y1] + [h.pos for h in hs]), tol)
        if len(xs) >= 3 and len(ys) >= 2:
            grids.append((xs, ys))
    return grids


def _merge_close(values: list[float], tol: float) -> list[float]:
    groups = [[values[0]]]
    for v in values[1:]:
        if v - groups[-1][-1] <= tol:
            groups[-1].append(v)
        else:
            groups.append([v])
    return [sum(g) / len(g) for g in groups]


# =============================== Reconstruction de la mise en page ===============================
def _layout(words: list[_Word], grids: list[_Grid]) -> list[_Fragment]:
    """Mots positionnés -> tableaux (grilles, puis alignement spatial) + blocs de texte."""
    fragments: list[_Fragment] = []
    for grid in grids:
        inside, words = _partition(words, grid.bbox)
        markdown = _rows_to_markdown(_grid_rows(grid, inside))
        if markdown:
            fragments.append(_Fragment(ElementType.TABLE, grid.bbox, markdown))
        else:
            words = words + inside
    if not words:
        return fragments
    char_w, line_h = _char_width(words), _median([w.h for w in words])
    lines = _group_lines(words)
    tables, used = _spatial_tables(lines, char_w, line_h)
    fragments.extend(tables)
    rest = [line for i, line in enumerate(lines) if i not in used]
    fragments.extend(_text_blocks(rest, char_w, line_h))
    return fragments


def _group_lines(words: list[_Word]) -> list[list[_Word]]:
    """Lignes visuelles, de haut en bas, mots de gauche à droite. Un mot rejoint la ligne courante
    s'il recouvre sa bande médiane (robuste à un tampon surélevé ou à une boîte aberrante)."""
    lines: list[list[_Word]] = []
    for w in sorted(words, key=lambda w: (w.cy, w.x0)):
        if lines:
            top = _median([x.y0 for x in lines[-1]])
            bottom = _median([x.y1 for x in lines[-1]])
            overlap = min(w.y1, bottom) - max(w.y0, top)
            if overlap > 0 and overlap >= _SAME_LINE * min(w.h, bottom - top):
                lines[-1].append(w)
                continue
        lines.append([w])
    for line in lines:
        line.sort(key=lambda w: w.x0)
    return lines


def _split_segments(line: list[_Word], gap: float) -> list[list[_Word]]:
    """Coupe une ligne là où le blanc horizontal dépasse `gap` (colonnes, blocs côte à côte)."""
    segments = [[line[0]]]
    right = line[0].x1
    for w in line[1:]:
        if w.x0 - right > gap:
            segments.append([w])
            right = w.x1
        else:
            segments[-1].append(w)
            right = max(right, w.x1)
    return segments


def _spatial_tables(
    lines: list[list[_Word]], char_w: float, line_h: float
) -> tuple[list[_Fragment], set[int]]:
    """Tableaux sans bordures : suites de lignes multi-segments dont les colonnes s'alignent."""
    gap = _SEGMENT_GAP_CHARS * char_w
    segments = [_split_segments(line, gap) for line in lines]
    fragments: list[_Fragment] = []
    used: set[int] = set()
    i = 0
    while i < len(lines):
        if len(segments[i]) < 2:
            i += 1
            continue
        run = [i]
        for j in range(i + 1, len(lines)):
            vgap = min(w.y0 for w in lines[j]) - max(w.y1 for w in lines[run[-1]])
            multi = len(segments[j]) >= 2
            if (multi and vgap <= _TABLE_ROW_GAP * line_h) or (
                not multi and vgap <= _CONTINUATION_GAP * line_h
            ):
                run.append(j)
            else:
                break
        while len(segments[run[-1]]) < 2:
            run.pop()
        table = _spatial_table(lines, segments, run, char_w)
        if table is None:
            i += 1
            continue
        fragments.append(table)
        used.update(run)
        i = run[-1] + 1
    return fragments, used


def _spatial_table(
    lines: list[list[_Word]], segments: list[list[list[_Word]]], run: list[int], char_w: float
) -> _Fragment | None:
    multi = [segments[k] for k in run if len(segments[k]) >= 2]
    if len(multi) < 2:
        return None
    columns = _column_bands(multi, min_sep=char_w)
    if not 2 <= len(columns) <= _MAX_COLUMNS:
        return None
    rows = _build_rows([lines[k] for k in run], columns)
    if sum(1 for row in rows if sum(1 for c in row if c) >= 2) < 2 or not _looks_tabular(rows):
        return None
    markdown = _rows_to_markdown(rows)
    if not markdown:
        return None
    return _Fragment(ElementType.TABLE, _bbox([w for k in run for w in lines[k]]), markdown)


def _column_bands(rows: list[list[list[_Word]]], min_sep: float) -> list[tuple[float, float]]:
    """Colonnes = zones X couvertes ; séparations = « rivières » de blanc communes aux lignes."""
    spans = [[(min(w.x0 for w in s), max(w.x1 for w in s)) for s in row] for row in rows]
    left = min(a for row in spans for a, _ in row)
    right = max(b for row in spans for _, b in row)
    size = int(math.ceil(right - left)) + 2
    coverage = np.zeros(size, dtype=np.int32)
    for row in spans:
        mark = np.zeros(size, dtype=bool)
        for a, b in row:
            mark[int(a - left) : int(math.ceil(b - left)) + 1] = True
        coverage += mark
    # Une ligne d'en-tête qui déborde ne doit pas effacer une séparation de colonnes.
    filled = coverage > int(_COLUMN_RIVER_TOLERANCE * len(rows))
    edges = np.flatnonzero(np.diff(np.concatenate(([0], filled.astype(np.int8), [0]))))
    bands: list[list[float]] = []
    for start, end in zip(edges[::2].tolist(), edges[1::2].tolist()):
        if bands and start - bands[-1][1] < min_sep:
            bands[-1][1] = end
        else:
            bands.append([start, end])
    return [(left + a, left + b) for a, b in bands]


def _grid_rows(grid: _Grid, words: list[_Word]) -> list[list[list[_Word]]]:
    """Une bande entre deux traits = une ligne du tableau (cellules sur plusieurs lignes) ;
    une bande anormalement haute (articles sans traits de séparation) est découpée par lignes."""
    columns = list(zip(grid.xs, grid.xs[1:]))
    bands = list(zip(grid.ys, grid.ys[1:]))
    heights = [bottom - top for top, bottom in bands]
    reference = _median(heights) if len(bands) >= 3 else min(heights)
    rows: list[list[list[_Word]]] = []
    for (top, bottom), height in zip(bands, heights):
        lines = _group_lines([w for w in words if top <= w.cy < bottom])
        if not lines:
            continue
        if height > _TALL_BAND * reference:
            rows.extend(_build_rows(lines, columns))
            continue
        row: list[list[_Word]] = [[] for _ in columns]
        for w in (w for line in lines for w in line):
            row[_column_index(columns, w.cx)].append(w)
        rows.append(row)
    return rows


def _build_rows(lines: list[list[_Word]], columns: list[tuple[float, float]]) -> list[list[list[_Word]]]:
    """Une ligne visuelle remplissant >= 2 colonnes ouvre une ligne de tableau ;
    une ligne mono-colonne prolonge la précédente (texte de cellule sur plusieurs lignes)."""
    rows: list[list[list[_Word]]] = []
    for line in lines:
        cells: list[list[_Word]] = [[] for _ in columns]
        for w in line:
            cells[_column_index(columns, w.cx)].append(w)
        if rows and sum(1 for c in cells if c) < 2:
            for target, extra in zip(rows[-1], cells):
                target.extend(extra)
        else:
            rows.append(cells)
    return rows


def _column_index(columns: list[tuple[float, float]], x: float) -> int:
    for i, (a, b) in enumerate(columns):
        if a <= x <= b:
            return i
    return min(range(len(columns)), key=lambda i: min(abs(x - columns[i][0]), abs(x - columns[i][1])))


def _looks_tabular(rows: list[list[list[_Word]]]) -> bool:
    """Écarte la prose sur deux colonnes et l'en-tête bilingue FR | AR (pas des tableaux)."""
    columns = [[cell for cell in col if cell] for col in zip(*rows)]
    columns = [col for col in columns if col]
    if len(columns) < 2:
        return False
    short = sum(1 for col in columns if _median([len(cell) for cell in col]) <= _SHORT_CELL_WORDS)
    if short * 2 < len(columns):
        return False
    texts = ["".join(w.text for cell in col for w in cell) for col in columns]
    return (_arabic_ratio(texts[0]) > 0.5) == (_arabic_ratio(texts[-1]) > 0.5)


def _rows_to_markdown(rows: list[list[list[_Word]]]) -> str:
    """Même format que find_tables().to_markdown() : en-tête, séparateur, lignes."""
    table = [[_join(cell) for cell in row] for row in rows]
    if not table:
        return ""
    keep = [k for k in range(len(table[0])) if any(r[k] for r in table)]
    if len(keep) < 2:
        return ""
    if _arabic_ratio("".join(r[k] for r in table for k in keep)) > 0.5:
        keep.reverse()  # tableau arabe : colonnes lues de droite à gauche
    table = [[r[k] for k in keep] for r in table if any(r[k] for k in keep)]
    _fix_numeric_cells(table)
    table = [[cell.replace("|", "\\|") for cell in row] for row in table]
    header, *body = table
    lines = ["|" + "|".join(header) + "|", "|" + "|".join("---" for _ in header) + "|"]
    lines += ["|" + "|".join(r) + "|" for r in body]
    return "\n".join(lines)


def _fix_numeric_cells(table: list[list[str]]) -> None:
    """Colonne numérique : une cellule réduite à « l », « I », « O »… est un chiffre mal lu."""
    for k in range(len(table[0])):
        values = [row[k] for row in table[1:] if row[k]]
        if values and sum(1 for v in values if _NUMERIC_RE.fullmatch(v)) * 2 >= len(values):
            for row in table[1:]:
                row[k] = _DIGIT_LOOKALIKES.get(row[k], row[k])


def _text_blocks(lines: list[list[_Word]], char_w: float, line_h: float) -> list[_Fragment]:
    """Blocs de texte : segments empilés verticalement et qui se chevauchent horizontalement
    (un en-tête FR à gauche et AR à droite donnent deux blocs distincts)."""
    blocks: list[list[list[_Word]]] = []
    for line in lines:
        for seg in _text_segments(line, char_w):
            x0, x1, y0 = min(w.x0 for w in seg), max(w.x1 for w in seg), min(w.y0 for w in seg)
            target = None
            for block in reversed(blocks):
                last = block[-1]
                vgap = y0 - max(w.y1 for w in last)
                overlap = min(x1, max(w.x1 for w in last)) - max(x0, min(w.x0 for w in last))
                if -0.5 * line_h <= vgap <= _BLOCK_GAP * line_h and overlap > 0:
                    target = block
                    break
            if target is None:
                blocks.append([seg])
            else:
                target.append(seg)
    fragments: list[_Fragment] = []
    for block in blocks:
        text = "\n".join(_join(seg) for seg in block)
        fragments.append(_Fragment(_classify(text), _bbox([w for seg in block for w in seg]), text))
    return fragments


def _text_segments(line: list[_Word], char_w: float) -> list[list[_Word]]:
    """Segments d'une ligne hors tableau : un « libellé : » suivi de sa valeur (ou un segment
    court, ex. un tampon dateur) reste sur la même ligne ; seules les vraies colonnes sont séparées."""
    merged = [list(seg) for seg in _split_segments(line, _SEGMENT_GAP_CHARS * char_w)]
    out = [merged[0]]
    for seg in merged[1:]:
        prev = out[-1]
        gap = min(w.x0 for w in seg) - max(w.x1 for w in prev)
        label = prev[-1].text.endswith(":")
        if gap <= _INLINE_GAP_CHARS * char_w and (label or min(len(prev), len(seg)) <= _SHORT_CELL_WORDS):
            prev.extend(seg)
        else:
            out.append(seg)
    return out


def _classify(text: str) -> ElementType:
    lines = [ln for ln in text.splitlines() if ln.strip()]
    words = text.split()
    if len(words) < 15 and len(lines) <= 2 and (text.isupper() or text.istitle()):
        return ElementType.HEADING
    kv_lines = sum(1 for ln in lines if ":" in ln or "：" in ln)
    if len(lines) >= 2 and kv_lines >= 2:
        return ElementType.KEY_VALUE
    return ElementType.PARAGRAPH


def _join(words: list[_Word]) -> str:
    """Texte d'un segment/d'une cellule, ligne par ligne, dans l'ordre LOGIQUE de lecture."""
    if not words:
        return ""
    rtl = _arabic_ratio("".join(w.text for w in words)) > 0.5
    return " ".join(_logical_order(line, rtl) for line in _group_lines(words))


def _logical_order(line: list[_Word], rtl: bool) -> str:
    """Bidi simplifié : mots (triés de gauche à droite) -> ordre de lecture.

    Mots arabes = R, latins = L, nombres/ponctuation = neutres (direction de leurs voisins
    s'ils concordent, sinon celle du segment). Une suite R est inversée ; dans un segment RTL,
    l'ordre des suites l'est aussi.
    """
    base = "R" if rtl else "L"
    kinds = [
        "R" if _ARABIC_RE.search(w.text) else "L" if any(c.isalpha() for c in w.text) else "N"
        for w in line
    ]
    resolved = []
    for i, kind in enumerate(kinds):
        if kind == "N":
            before = next((k for k in reversed(kinds[:i]) if k != "N"), base)
            after = next((k for k in kinds[i + 1 :] if k != "N"), base)
            kind = before if before == after else base
        resolved.append(kind)
    runs: list[tuple[str, list[str]]] = []
    for w, kind in zip(line, resolved):
        if runs and runs[-1][0] == kind:
            runs[-1][1].append(w.text)
        else:
            runs.append((kind, [w.text]))
    ordered = [texts[::-1] if kind == "R" else texts for kind, texts in runs]
    if rtl:
        ordered.reverse()
    return " ".join(t for texts in ordered for t in texts)


# =============================== Utilitaires ===============================
def _arabic_ratio(text: str) -> float:
    letters = [c for c in text if c.isalpha()]
    return sum(1 for c in letters if _ARABIC_RE.match(c)) / len(letters) if letters else 0.0


def _is_arabic_reading(words: list[_Word]) -> bool:
    text = "".join(w.text for w in words)
    return len(_ARABIC_RE.findall(text)) >= 2 and _arabic_ratio(text) >= 0.5


def _partition(words: list[_Word], rect: fitz.Rect) -> tuple[list[_Word], list[_Word]]:
    inside, outside = [], []
    for w in words:
        (inside if _inside(w, rect) else outside).append(w)
    return inside, outside


def _inside(word: _Word, rect: fitz.Rect) -> bool:
    return rect.x0 <= word.cx <= rect.x1 and rect.y0 <= word.cy <= rect.y1


def _bbox(words: list[_Word]) -> fitz.Rect:
    return fitz.Rect(
        min(w.x0 for w in words), min(w.y0 for w in words),
        max(w.x1 for w in words), max(w.y1 for w in words),
    )


def _char_width(words: list[_Word]) -> float:
    widths = [w.w / len(w.text) for w in words if len(w.text) >= 2 and w.w > 0]
    return _median(widths) if widths else 0.5 * _median([w.h for w in words])


def _mean_conf(words: list[_Word]) -> float:
    return sum(w.conf for w in words) / len(words) if words else 0.0


def _median(values: list[float]) -> float:
    return statistics.median(values) if values else 0.0