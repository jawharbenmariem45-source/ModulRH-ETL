# extractors/extract.py

import pandas as pd
from sqlalchemy import create_engine
from datetime import datetime
from config.settings import DB_SOURCE


def _engine():
    cfg = DB_SOURCE
    url = (f"mysql+mysqlconnector://{cfg['user']}:{cfg['password']}"
           f"@{cfg['host']}:{cfg['port']}/{cfg['database']}"
           f"?charset={cfg['charset']}")
    return create_engine(url)


def _lire_table(engine, nom: str, query: str) -> tuple[pd.DataFrame, dict]:
    t0 = datetime.now()
    try:
        df    = pd.read_sql(query, engine)
        duree = (datetime.now() - t0).total_seconds()
        print(f"  ✔ {nom:<25} {len(df):>5} lignes  ({duree:.2f}s)")
        return df, {"table": nom, "statut": "OK", "lignes": len(df), "duree_s": round(duree, 2)}
    except Exception as e:
        print(f"  ✘ {nom} — {e}")
        return pd.DataFrame(), {"table": nom, "statut": "ERREUR", "message": str(e)}


def extraire_toutes_les_tables() -> tuple[dict, list]:
    print("\nExtraction — module_rh → mémoire")
    print("-" * 45)

    engine = _engine()

    tables = {

        # ── Référentiels ──────────────────────────────────────────────────────
        "schedules": """
            SELECT id, name, start_time, end_time, break_start, break_end
            FROM schedules
        """,

        "departements": """
            SELECT id, name FROM departements
        """,

        "postes": """
            SELECT id, departement_id, name, description FROM postes
        """,

        "companies": """
            SELECT id, name, work_schedule, payment_date FROM companies
        """,

        "contract_types": """
            SELECT id, name, duration_days, active FROM contract_types
        """,

        # ── Employés (users avec rôle employer) ───────────────────────────────
        "users": """
            SELECT u.id, u.name, u.last_name, u.first_name, u.email,
                   u.phone, u.gender, u.departement_id, u.company_id,
                   u.poste_id,
                   COALESCE(u.schedule_id, 1) AS schedule_id,
                   u.salary, u.discipline_score,
                   u.contract_type, u.rib, u.cnss,
                   u.start_date, u.end_date,
                   u.family_head, u.children_count,
                   u.disabled_children_count, u.student_children_count
            FROM users u
            JOIN model_has_roles mr
                ON mr.model_id = u.id
                AND mr.model_type = 'App\\\\Models\\\\User'
            JOIN roles r ON r.id = mr.role_id
            WHERE r.name = 'employer'
        """,

        "contracts": """
            SELECT c.id, c.user_id, c.contract_type_id,
                   c.start_date, c.end_date,
                   ct.name AS contrat_nom
            FROM contracts c
            JOIN contract_types ct ON ct.id = c.contract_type_id
        """,

        # ── Pointages ─────────────────────────────────────────────────────────
        "attendances": """
            SELECT id, user_id, date, status,
                   morning_check_in,  morning_check_out,
                   afternoon_check_in, afternoon_check_out
            FROM attendances
            ORDER BY user_id, date
        """,

        # ── Congés ────────────────────────────────────────────────────────────
        "leaves": """
            SELECT id, user_id, type, start_date, end_date,
                   days_count, reason, document, status
            FROM leaves
            ORDER BY user_id, start_date
        """,

        # ── Paiements ─────────────────────────────────────────────────────────
        "payments": """
            SELECT id, user_id, month, year,
                   base_salary, gross_salary,
                   overtime_hours, overtime_amount,
                   bonuses, allowances,
                   cnss, irpp, css, amount,
                   contract_type, reference,
                   launch_date, done_time
            FROM payments
            ORDER BY user_id, year, month
        """,
    }

    dataframes = {}
    rapports   = []

    for nom, query in tables.items():
        df, rapport = _lire_table(engine, nom, query)
        dataframes[nom] = df
        rapports.append(rapport)

    total = sum(r.get("lignes", 0) for r in rapports if r["statut"] == "OK")
    print(f"\n  Total extrait : {total} lignes depuis {len(tables)} tables")

    return dataframes, rapports