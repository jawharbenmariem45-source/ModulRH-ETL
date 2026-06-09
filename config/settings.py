# config/settings.py — Paramètres de connexion MySQL

# ── Base source (Laravel) ─────────────────────────────────────────────────────
DB_SOURCE = {
    "host":     "127.0.0.1",
    "port":     3306,
    "user":     "root",
    "password": "",
    "database": "module_rh",
    "charset":  "utf8mb4",
}

# ── Base nettoyée (sortie ETL) ────────────────────────────────────────────────
DB_CLEAN = {
    "host":     "127.0.0.1",
    "port":     3306,
    "user":     "root",
    "password": "",
    "database": "module_rh_clean",
    "charset":  "utf8mb4",
}

# ── Data Warehouse ────────────────────────────────────────────────────────────
DB_DW = {
    "host":     "127.0.0.1",
    "port":     3306,
    "user":     "root",
    "password": "",
    "database": "module_rh_dw",
    "charset":  "utf8mb4",
}

# ── Règles métier RH ──────────────────────────────────────────────────────────
SEUIL_DISCIPLINE  = 70       # score >= 70 → discipliné
RETARD_MAX_MIN    = 30       # minutes de tolérance après start_time
MAX_HEURES_JOUR   = 10       # seuil alerte journée longue
SMIG_MENSUEL      = 530.0    # SMIG Tunisie 2026

# ── Jours fériés Tunisie 2025 + 2026 ─────────────────────────────────────────
JOURS_FERIES = {
    # 2025
    "2025-01-01", "2025-03-20", "2025-03-30", "2025-03-31",
    "2025-04-09", "2025-05-01", "2025-06-06", "2025-06-07",
    "2025-06-26", "2025-07-25", "2025-08-13", "2025-09-04",
    "2025-10-15",
    # 2026
    "2026-01-01", "2026-03-20", "2026-03-21", "2026-04-09",
    "2026-05-01", "2026-05-26", "2026-05-27", "2026-06-01",
    "2026-06-15", "2026-07-25", "2026-08-13", "2026-08-24",
    "2026-10-15", "2026-12-17",
}

# ── Statuts congés (valeurs réelles en DB) ────────────────────────────────────
STATUT_EN_ATTENTE = "En attente"
STATUT_APPROUVE   = "Approuvé"
STATUT_REFUSE     = "Refusé"

# ── Types congés ──────────────────────────────────────────────────────────────
TYPE_ANNUEL    = "Congé Annuel"
TYPE_MALADIE   = "Maladie"
TYPE_MATERNITE = "Maternité"
TYPE_PATERNITE = "Paternité"