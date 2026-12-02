"""
Zero-dependency language heuristic check for ReviewLens.
Detects likely non-English reviews using:
  1. Share of alphabetic characters outside Latin script (Devanagari, Arabic, CJK, etc.).
  2. Ratio of English function/stop words vs common Romanised Hindi and Spanish words.
"""

import re
import unicodedata

# Grammatical English function words (kept free of hardware/aspect nouns like 'camera')
_ENGLISH_STOPWORDS = frozenset({
    "the", "is", "are", "was", "were", "be", "been", "being", "am", "a", "an",
    "this", "that", "these", "those", "it", "its", "and", "or", "but", "not",
    "with", "for", "from", "of", "on", "in", "to", "at", "by", "as", "have",
    "has", "had", "do", "does", "did", "will", "would", "could", "should",
    "can", "very", "really", "my", "your", "our", "their", "i", "we", "you",
    "they", "he", "she", "after", "before", "which", "who", "what", "when",
    "where", "how", "all", "some", "more", "most", "much", "many", "too",
    "just", "only", "than", "then", "if", "while", "because", "although",
    "however", "still", "even", "here", "there", "also",
})

# Common Romanised Hindi / Hinglish terms frequently seen in Indian e-commerce reviews
_ROMANISED_HINDI_WORDS = frozenset({
    "hai", "hain", "nahi", "nahin", "acha", "accha", "achha", "bahut", "bohot",
    "bhot", "bekar", "bekaar", "kharab", "kharaab", "mast", "paisa", "paise",
    "vasool", "wasool", "bhi", "aur", "lekin", "magar", "kya", "kyu", "kyun",
    "mera", "meri", "mere", "yeh", "woh", "sab", "bilkul", "mat", "karo",
    "karta", "karti", "hota", "hoti", "chalta", "chalti", "thoda", "zyada",
    "jyada", "samay", "kaam", "theek", "thik", "bakwas", "ganda", "gandi",
    "jabardast", "zabardast", "dhanyavad", "shukriya", "bhai", "dost", "lena",
    "chahiye", "milega", "milta", "dekh", "raha", "rahi", "rahe", "gaya",
    "gayi", "liye", "wala", "wali", "wale", "mein", "tha", "thi", "hoon", "hun",
})

# Common Spanish review stop words / sentiment adjectives (excluding ambiguous 'no'/'a')
_SPANISH_WORDS = frozenset({
    "el", "la", "los", "las", "una", "unos", "unas", "es", "son", "está",
    "esta", "están", "estan", "pero", "porque", "para", "por", "con", "sin",
    "muy", "bueno", "buena", "buenos", "malo", "mala", "excelente", "horrible",
    "pesimo", "pésimo", "batería", "bateria", "cámara", "camara", "pantalla",
    "precio", "calidad", "producto", "gracias", "sí", "que", "qué", "como",
    "cómo", "todos", "todas", "nada", "algo", "mucho", "poco", "más", "mejor", "peor",
    "también", "tambien", "cuando", "donde", "tiene", "tengo", "funciona",
    "compre", "compré", "dura", "lento", "rapido", "rápido", "caro", "barato",
    "recomiendo", "vale", "pena", "mal", "bien",
})

_NON_EN_WORDS = _ROMANISED_HINDI_WORDS | _SPANISH_WORDS
_SPANISH_ACCENTS = set("áéíóúñ¿¡ÁÉÍÓÚÑ")


def looks_non_english(text: str) -> bool:
    """
    Return True if `text` likely contains non-English content based on non-Latin
    character ratio and English vs Romanised Hindi/Spanish stop-word hits.
    Returns False for empty or ambiguous very short English inputs.
    """
    if not text or not isinstance(text, str):
        return False

    cleaned = text.strip()
    if not cleaned:
        return False

    # 1. Script ratio check using Unicode character names (standard library only)
    alpha_chars = [ch for ch in cleaned if ch.isalpha()]
    if not alpha_chars:
        return False

    non_latin_count = sum(1 for ch in alpha_chars if "LATIN" not in unicodedata.name(ch, ""))
    non_latin_ratio = non_latin_count / len(alpha_chars)
    if non_latin_count >= 2 and non_latin_ratio >= 0.20:
        return True

    # 2. Stop-word / vocabulary ratio for Latin-script non-English (Romanised Hindi, Spanish)
    words = re.findall(r"[^\W\d_]+", cleaned.lower(), flags=re.UNICODE)
    if len(words) < 2:
        return False

    en_hits = sum(1 for w in words if w in _ENGLISH_STOPWORDS)
    foreign_hits = sum(1 for w in words if w in _NON_EN_WORDS)
    has_es_accent = any(ch in _SPANISH_ACCENTS for ch in cleaned)
    if has_es_accent and foreign_hits >= 1:
        foreign_hits += 1

    if foreign_hits == 0:
        return False

    en_ratio = en_hits / len(words)
    foreign_ratio = foreign_hits / len(words)

    if foreign_hits >= 2 and foreign_ratio >= en_ratio:
        return True
    if len(words) >= 4 and foreign_hits >= 1 and en_hits == 0:
        return True
    return False
