"""Paramètres communs. La chaîne de connexion vient de la variable d'environnement
MONGODB_URI (jamais écrite dans le code ni affichée). Par défaut : instance locale
sans authentification, liée à 127.0.0.1."""
import os
from pathlib import Path

from pymongo import MongoClient

ROOT = Path(__file__).resolve().parent.parent
DATA_FILE = Path(os.environ.get("SUPERSTORE_CSV", ROOT / "data" / "Sample - Superstore.csv"))
RESULTS = Path(os.environ.get("SUPERSTORE_RESULTS", ROOT / "results"))
XLSX_FILE = Path(os.environ.get("SUPERSTORE_XLSX", ROOT / "superstore_powerbi.xlsx"))
DB_NAME = os.environ.get("SUPERSTORE_DB", "superstore")


def get_db():
    uri = os.environ.get("MONGODB_URI", "mongodb://127.0.0.1:27017")
    client = MongoClient(uri, serverSelectionTimeoutMS=5000, appname="superstore-project")
    client.admin.command("ping")
    return client[DB_NAME]
