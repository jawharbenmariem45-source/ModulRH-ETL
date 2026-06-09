# datawarehouse/load_fact_paiements.py
# grain = 1 ligne par employé par jour
# - statut_jour + heures depuis attendances
# - paie mensuelle répétée sur chaque jour du mois
# - id_conge depuis leaves si statut = on_leave

import pandas as pd
from datawarehouse.db import get_engine_clean, get_engine_dw, exec_dw_multi, exec_many_dw

MOIS_NUM = {
    "JANVIER":1,"FEVRIER":2,"MARS":3,"AVRIL":4,"MAI":5,"JUIN":6,
    "JUILLET":7,"AOUT":8,"SEPTEMBRE":9,"OCTOBRE":10,"NOVEMBRE":11,"DECEMBRE":12
}


def _maps():
    engine_dw = get_engine_dw()

    df_emp   = pd.read_sql("SELECT id_employe, source_id, id_departement FROM dim_employe", engine_dw)
    df_t     = pd.read_sql("SELECT id_temps, date_complete FROM dim_temps",                 engine_dw)
    df_conge = pd.read_sql("SELECT id_conge, type_conge FROM dim_conge",                    engine_dw)

    emp_map   = {int(r["source_id"]): int(r["id_employe"])
                 for _, r in df_emp.iterrows()}
    dept_map  = {int(r["source_id"]): (int(r["id_departement"]) if r["id_departement"] else None)
                 for _, r in df_emp.iterrows()}
    temps_map = {str(r["date_complete"]): int(r["id_temps"])
                 for _, r in df_t.iterrows()}
    conge_map = {str(r["type_conge"]).strip(): int(r["id_conge"])
                 for _, r in df_conge.iterrows()}

    return emp_map, dept_map, temps_map, conge_map


def _f(v) -> float:
    try: return round(float(str(v or 0)), 3)
    except: return 0.0


def _heures(check_in, check_out) -> float:
    try:
        if check_in and check_out:
            diff = pd.to_datetime(check_out) - pd.to_datetime(check_in)
            h = diff.total_seconds() / 3600
            return round(h, 2) if h > 0 else 0.0
    except Exception:
        pass
    return 0.0


def charger_fact_paiements():
    print("  → fact_paiements ...", end=" ")

    engine_clean = get_engine_clean()
    emp_map, dept_map, temps_map, conge_map = _maps()

    # ── 1. Paiements mensuels → index (user_id, annee, mois) ─────────────────
    df_pay = pd.read_sql("""
        SELECT user_id, month, year, contract_type,
               base_salary, gross_salary, cnss, irpp, css, amount,
               overtime_hours, bonuses
        FROM payments
    """, engine_clean)

    pay_idx = {}
    for _, r in df_pay.iterrows():
        uid    = int(r["user_id"])
        mois_n = MOIS_NUM.get(str(r.get("month") or "").strip().upper())
        if not mois_n:
            continue
        annee = int(str(r.get("year") or 2026)[:4])
        pay_idx[(uid, annee, mois_n)] = r

    # ── 2. Congés approuvés → index (user_id, date_str) → type ───────────────
    df_lv = pd.read_sql("""
        SELECT user_id, type, start_date, end_date
        FROM leaves
        WHERE status = 'approved'
    """, engine_clean)

    leave_idx: dict = {}
    for _, r in df_lv.iterrows():
        try:
            uid   = int(r["user_id"])
            start = pd.to_datetime(r["start_date"]).date()
            end   = pd.to_datetime(r["end_date"]).date()
            type_ = str(r["type"] or "").strip()
            cur   = start
            import datetime
            while cur <= end:
                leave_idx[(uid, str(cur))] = type_
                cur += datetime.timedelta(days=1)
        except Exception:
            pass

    # ── 3. Pointages bruts ────────────────────────────────────────────────────
    df_att = pd.read_sql("""
        SELECT user_id, date, status,
               morning_check_in,   morning_check_out,
               afternoon_check_in, afternoon_check_out
        FROM attendances
        ORDER BY user_id, date
    """, engine_clean)

    # ── 4. Maps company / contrat ─────────────────────────────────────────────
    engine_dw = get_engine_dw()
    df_de = pd.read_sql("SELECT source_id, nom_company, type_contrat FROM dim_employe", engine_dw)
    company_map = {int(r["source_id"]): str(r["nom_company"] or "") for _, r in df_de.iterrows()}
    contrat_map = {int(r["source_id"]): str(r["type_contrat"] or "") for _, r in df_de.iterrows()}

    # ── 5. Construire les lignes ──────────────────────────────────────────────
    exec_dw_multi("SET FOREIGN_KEY_CHECKS = 0",
                  "TRUNCATE TABLE fact_paiements",
                  "SET FOREIGN_KEY_CHECKS = 1")

    rows = []
    manques_conge = set()

    for _, r in df_att.iterrows():
        uid    = int(r["user_id"])
        id_emp = emp_map.get(uid)
        if not id_emp:
            continue

        date_str = str(pd.to_datetime(r["date"]).date())
        id_temps = temps_map.get(date_str)
        if not id_temps:
            continue

        id_dept = dept_map.get(uid)
        statut  = str(r.get("status") or "absent")

        # heures du jour
        h_matin = _heures(r.get("morning_check_in"),  r.get("morning_check_out"))
        h_aprem = _heures(r.get("afternoon_check_in"), r.get("afternoon_check_out"))
        h_total = round(h_matin + h_aprem, 2)

        # id_conge si on_leave
        id_conge = None
        if statut == "on_leave":
            type_conge = leave_idx.get((uid, date_str))
            if type_conge:
                id_conge = conge_map.get(type_conge)
                if id_conge is None:
                    manques_conge.add(type_conge)

        # paie du mois correspondant
        annee  = int(date_str[:4])
        mois_n = int(date_str[5:7])
        pay    = pay_idx.get((uid, annee, mois_n), {})

        rows.append((
            id_emp,
            id_temps,
            id_dept,
            id_conge,
            statut,
            h_matin,
            h_aprem,
            h_total,
            _f(pay.get("base_salary")),
            _f(pay.get("gross_salary")),
            _f(pay.get("cnss")),
            _f(pay.get("irpp")),
            _f(pay.get("css")),
            _f(pay.get("amount")),
            _f(pay.get("overtime_hours")),
            _f(pay.get("bonuses")),
            company_map.get(uid, ""),
            contrat_map.get(uid, ""),
        ))

    exec_many_dw("""
        INSERT INTO fact_paiements (
            id_employe, id_temps, id_departement, id_conge,
            statut_jour,
            heures_matin, heures_aprem, heures_travaillees,
            salaire_base, salaire_brut, cnss, irpp, css, net_a_payer,
            heures_sup, primes,
            nom_company, type_contrat
        ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
    """, rows)

    if manques_conge:
        print(f"\n  ⚠ types congé non trouvés dans dim_conge : {manques_conge}")

    print(f"{len(rows)} faits chargés (1 ligne / employé / jour)")