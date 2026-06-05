import re

import nltk
from nltk.corpus import stopwords
from nltk.stem import PorterStemmer, SnowballStemmer
from nltk.tokenize import word_tokenize

DOMAIN_KEEP = {
    "over",
    "under",
    "handicap",
    "gol",
    "escanteio",
    "odd",
    "odds",
    "draw",
    "empate",
    "corner",
    "set",
    "match",
    "u20",
    "u21",
    "1x2",
    "live",
    "viva",
}


def _ensure_nltk():
    for pkg, path in (
        ("punkt", "tokenizers/punkt"),
        ("punkt_tab", "tokenizers/punkt_tab"),
        ("stopwords", "corpora/stopwords"),
    ):
        try:
            nltk.data.find(path)
        except LookupError:
            nltk.download(pkg, quiet=True)


_ensure_nltk()

SW_PT = set(stopwords.words("portuguese")) - DOMAIN_KEEP
SW_EN = set(stopwords.words("english")) - DOMAIN_KEEP
SNOWBALL_PT = SnowballStemmer("portuguese")
PORTER = PorterStemmer()
TOKEN_RE = re.compile(r"^[a-z0-9áéíóúâêôãõàç]{2,}$")


def tokenize_and_stem(text: str, lang: str) -> list[str]:
    nltk_lang = "portuguese" if lang == "pt" else "english"
    tokens = [t.lower() for t in word_tokenize(text, language=nltk_lang)]
    sw = SW_PT if lang == "pt" else SW_EN
    stem_fn = SNOWBALL_PT.stem if lang == "pt" else PORTER.stem
    return [stem_fn(t) for t in tokens if TOKEN_RE.match(t) and t not in sw]
