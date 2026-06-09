# datawarehouse/load_dim_employe.py

import pandas as pd
import numpy as np
from datawarehouse.db import get_engine_clean, get_engine_dw, exec_dw_multi, exec_many_dw


def _s(v) -> str:
    if v is None: return ""
    try:
        if pd.isna(v): return ""
    except Exception: pass
    return str(v)


def _i(v, default=0) -> int:
    try:
        f = float(str(v))
        return default if np.isnan(f) else int(f)
    except Exception:
        return default


def charger_dim_employe():
    print("  → dim_employe ...", end=" ")

    engine_clean = get_engine_clean()
    engine_dw    = get_engine_dw()

    df_u = pd.read_sql(
        "SELECT id, first_name, last_name, email, gender, "
        "contract_type, schedule_id, departement_id, poste_id, "
        "company_id, start_date, discipline_score, salary FROM users",
        engine_clean
    )
    df_s = pd.read_sql("SELECT id, name FROM schedules",  engine_clean)
    df_p = pd.read_sql("SELECT id, name FROM postes",     engine_clean)
    df_c = pd.read_sql("SELECT id, name AS nom_company FROM companies", engine_clean)
    df_d = pd.read_sql("SELECT source_id, id_departement FROM dim_departement", engine_dw)

    sched_map   = {int(r["id"]): str(r["name"]) for _, r in df_s.iterrows()}
    post_map    = {int(r["id"]): str(r["name"]) for _, r in df_p.iterrows()}
    dept_map    = {int(r["source_id"]): int(r["id_departement"]) for _, r in df_d.iterrows()}
    company_map = {int(r["id"]): str(r["nom_company"]) for _, r in df_c.iterrows()}

    exec_dw_multi("SET FOREIGN_KEY_CHECKS = 0",
                  "TRUNCATE TABLE dim_employe",
                  "SET FOREIGN_KEY_CHECKS = 1")

    rows = []
    for _, row in df_u.iterrows():
        try:
            dept_dw_id = dept_map[int(row["departement_id"])]
        except Exception:
            dept_dw_id = None

        try:
            sched_id  = int(float(str(row.get("schedule_id") or 1)))
            if sched_id == 0: sched_id = 1
            sched_nom = sched_map.get(sched_id, "Horaire Normal")
        except Exception:
            sched_nom = "Horaire Normal"

        try:
            poste_id = int(float(str(row.get("poste_id") or 0)))
            post_nom = post_map.get(poste_id, "")
        except Exception:
            post_nom = ""

        try:
            company_id  = int(float(str(row.get("company_id") or 0)))
            nom_company = company_map.get(company_id, "")
        except Exception:
            nom_company = ""

        rows.append((
            _i(row["id"]),
            f"{_s(row.get('first_name'))} {_s(row.get('last_name'))}".strip(),
            _s(row.get("email")),
            _s(row.get("gender")),
            _s(row.get("contract_type")),
            sched_nom,
            dept_dw_id,
            post_nom,
            _s(row.get("start_date"))[:10] or None,
            _i(row.get("discipline_score")),
            round(float(_s(row.get("salary")) or 0), 3),
            nom_company,
        ))

    exec_many_dw("""
        INSERT INTO dim_employe
            (source_id, nom_complet, email, genre, type_contrat,
             schedule_nom, id_departement, poste, date_embauche,
             discipline_score, salaire_base, nom_company)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
    """, rows)
    print(f"{len(rows)} employés chargés")