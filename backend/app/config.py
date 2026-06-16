"""Configuration centralisée, lue depuis les variables d'environnement.

Toutes les valeurs ont un défaut raisonnable pour pouvoir lancer le backend
en local (hors Docker) pendant le développement.
"""
import os

HIVE_HOST = os.getenv("HIVE_HOST", "localhost")
HIVE_PORT = int(os.getenv("HIVE_PORT", "10000"))
HIVE_USER = os.getenv("HIVE_USER", "hive")
HIVE_AUTH = os.getenv("HIVE_AUTH", "NOSASL")
HIVE_DATABASE = os.getenv("HIVE_DATABASE", "default")

# Nombre maximum de lignes renvoyées au frontend pour l'aperçu des résultats.
PREVIEW_ROW_LIMIT = int(os.getenv("PREVIEW_ROW_LIMIT", "200"))
