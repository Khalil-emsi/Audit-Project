"""Chemins et constantes du projet."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

RELEASE = "r4.2"
RAW = ROOT / "data" / "raw"
RAW_RELEASE = RAW / RELEASE
ANSWERS = RAW / "answers" / "answers"

PROCESSED = ROOT / "data" / "processed"
DB_PATH = PROCESSED / "datacorp.duckdb"

# Mémoire de DuckDB : plafond explicite + débordement sur disque. Sans plafond, DuckDB vise 80 % de la
# RAM totale et échoue (« Allocation failure ») quand la mémoire libre est plus faible, par exemple sur
# les comptages distincts des 28 millions de lignes web. Le plafond ne change pas les résultats.
DUCKDB_MEMORY = os.environ.get("DATACORP_DUCKDB_MEMORY", "6GB")
DUCKDB_TMP = PROCESSED / "duckdb_tmp"


def connect(read_only: bool = False):
    """Connexion à la base du projet, avec plafond mémoire et répertoire de débordement."""
    import duckdb
    DUCKDB_TMP.mkdir(parents=True, exist_ok=True)
    return duckdb.connect(str(DB_PATH), read_only=read_only,
                          config={"memory_limit": DUCKDB_MEMORY, "temp_directory": str(DUCKDB_TMP)})

OUT_TABLES = ROOT / "outputs" / "tables"
OUT_FIGURES = ROOT / "outputs" / "figures"

# Sources d'activité horodatées (un CSV chacune dans la release)
EVENT_SOURCES = ["logon", "device", "file", "email", "http"]

# Format de date des journaux CERT : 01/02/2010 07:21:06
CERT_TS_FORMAT = "%m/%d/%Y %H:%M:%S"
