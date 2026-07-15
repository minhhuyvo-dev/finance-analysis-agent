"""Zentrale Konfiguration.

Alle einstellbaren Werte (API-Key, Modellname, Cache-TTL, Rate-Limits)
liegen an einer Stelle, damit kein anderes Modul direkt auf
Umgebungsvariablen zugreifen muss.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent

# .env wird nur geladen, wenn sie existiert; echte Umgebungsvariablen
# haben Vorrang (load_dotenv überschreibt bestehende Variablen nicht).
load_dotenv(BASE_DIR / ".env")

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
# gemini-2.5-flash ist für neue API-Nutzer nicht mehr verfügbar (Stand 07/2026);
# gemini-3-flash-preview ist der aktuelle Free-Tier-Nachfolger.
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3-flash-preview")

CACHE_DIR = BASE_DIR / "cache"
CACHE_TTL_SECONDS = int(os.getenv("CACHE_TTL_SECONDS", str(6 * 60 * 60)))

# Der Gemini Free Tier erlaubt bei Flash-Modellen ca. 10 Anfragen/Minute.
# 6 Sekunden Mindestabstand zwischen Calls hält uns sicher darunter.
GEMINI_MIN_INTERVAL_SECONDS = float(os.getenv("GEMINI_MIN_INTERVAL_SECONDS", "6"))
GEMINI_MAX_RETRIES = int(os.getenv("GEMINI_MAX_RETRIES", "3"))
GEMINI_RETRY_WAIT_SECONDS = float(os.getenv("GEMINI_RETRY_WAIT_SECONDS", "30"))

NEWS_LIMIT = int(os.getenv("NEWS_LIMIT", "12"))
PRICE_PERIOD = os.getenv("PRICE_PERIOD", "1y")

DISCLAIMER = (
    "⚠️ **Disclaimer:** Dieses Projekt ist ein Lern- und Demo-Projekt. "
    "Der generierte Report ist **keine Anlageberatung** und keine "
    "Finanzberatung. Die Daten können unvollständig, veraltet oder "
    "fehlerhaft sein. Triff keine Investment-Entscheidungen auf Basis "
    "dieses Tools."
)
