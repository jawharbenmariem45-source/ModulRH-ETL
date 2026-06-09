# transformers/transform_leaves.py

import pandas as pd
from datetime import timedelta, date as date_type
from config.settings import (
    JOURS_FERIES, STATUT_APPROUVE, STATUT_EN_ATTENTE, STATUT_REFUSE,
    TYPE_ANNUEL, TYPE_MALADIE, TYPE_MATERNITE, TYPE_PATERNITE
)


def transformer_leaves(
    df_leaves: pd.DataFrame,
    df_users: pd.DataFrame,
    df_employer_contract: pd.DataFrame,
) -> tuple[pd.DataFrame, list]:

    anomalies = []

    users_light = df_users[["id", "gender"]].copy()
    users_light.rename(columns={"id": "user_id"}, inplace=True)
    # Dernier contrat par user
    ec = df_employer_contract.sort_values("start_date", ascending=False)
    ec = ec.drop_duplicates(subset=["user_id"], keep="first")[
        ["user_id", "contrat_nom", "end_date"]
    ].rename(columns={"end_date": "contrat_end", "contrat_nom": "contrat_type"})

    df = df_leaves.merge(users_light, on="user_id", how="left")
    df = df.merge(ec, on="user_id", how="left")

    df["start_date"] = pd.to_datetime(df["start_date"], errors="coerce").dt.date
    df["end_date"]   = pd.to_datetime(df["end_date"],   errors="coerce").dt.date

    resultats      = []
    user_periodes: dict[int, list] = {}

    for _, row in df.iterrows():
        r       = row.to_dict()
        lid     = r["id"]
        uid     = r["user_id"]
        type_c  = r.get("type", "")
        statut  = r.get("status", "")
        gender  = r.get("gender") or ""
        contrat = r.get("contrat_type") or ""
        doc     = r.get("document")
        start   = r["start_date"]
        end     = r["end_date"]

        if pd.isna(start) or pd.isna(end):
            resultats.append(r)
            continue

        # ── 1. CIVP pas de congé annuel ──────────────────────────────────────
        if contrat == "CIVP" and type_c == TYPE_ANNUEL:
            _anom(anomalies, lid, uid, start, "CIVP_SANS_DROIT",
                  "CIVP n'a pas droit aux congés annuels")
            r["status"] = STATUT_REFUSE
            r["reason"] = "Rejeté ETL : CIVP sans droit congé annuel"
            resultats.append(r)
            continue

        # ── 2. Genre incorrect ────────────────────────────────────────────────
        if type_c == TYPE_MATERNITE and gender == "Homme":
            _anom(anomalies, lid, uid, start, "GENRE_INCORRECT",
                  "Maternité attribuée à un Homme")
            r["type"]   = TYPE_ANNUEL
            r["reason"] = "Type corrigé ETL : Maternité → Congé Annuel"

        if type_c == TYPE_PATERNITE and gender == "Femme":
            _anom(anomalies, lid, uid, start, "GENRE_INCORRECT",
                  "Paternité attribuée à une Femme")
            r["type"]   = TYPE_ANNUEL
            r["reason"] = "Type corrigé ETL : Paternité → Congé Annuel"

        # ── 3. Maladie sans document ──────────────────────────────────────────
        if type_c == TYPE_MALADIE and not doc:
            _anom(anomalies, lid, uid, start, "MALADIE_SANS_DOCUMENT",
                  "Congé maladie sans justificatif (document NULL)")
            r["status"] = STATUT_EN_ATTENTE

        # ── 4. Dates inversées ────────────────────────────────────────────────
        if end < start:
            _anom(anomalies, lid, uid, start, "DATES_INVERSEES",
                  f"end_date ({end}) < start_date ({start})")
            r["start_date"], r["end_date"] = end, start
            start, end = end, start

        # ── 5. days_count incohérent ──────────────────────────────────────────
        jours_calcul = _jours_ouvres(start, end)
        try:
            jours_declare = int(float(str(r.get("days_count") or 0)))
        except Exception:
            jours_declare = 0

        if jours_declare > 0 and abs(jours_calcul - jours_declare) > 1:
            _anom(anomalies, lid, uid, start, "JOURS_INCOHERENTS",
                  f"days_count={jours_declare} mais calculé={jours_calcul}")
            r["days_count"] = jours_calcul

        # ── 6. Solde dépassé — non vérifiable (leave_balance absent de la DB) ──

        # ── 7. Chevauchement ──────────────────────────────────────────────────
        if uid not in user_periodes:
            user_periodes[uid] = []

        for ps, pe, pid, pst in user_periodes[uid]:
            if statut == STATUT_REFUSE or pst == STATUT_REFUSE:
                continue
            if start <= pe and end >= ps:
                _anom(anomalies, lid, uid, start, "CHEVAUCHEMENT",
                      f"Chevauche le congé id={pid} ({ps}→{pe})")
                r["status"] = STATUT_REFUSE
                r["reason"] = f"Rejeté ETL : chevauchement avec congé #{pid}"
                break

        user_periodes[uid].append((start, end, lid, r.get("status", statut)))
        resultats.append(r)

    df_propre = pd.DataFrame(resultats)
    cols = [c for c in df_leaves.columns if c in df_propre.columns]
    return df_propre[cols], anomalies


# ─── Helpers ──────────────────────────────────────────────────────────────────

def _jours_ouvres(start: date_type, end: date_type) -> int:
    count, cur = 0, start
    while cur <= end:
        if cur.weekday() < 5 and str(cur) not in JOURS_FERIES:
            count += 1
        cur += timedelta(days=1)
    return count


def _anom(anomalies, lid, uid, date, code, msg):
    anomalies.append({
        "module": "conge", "id": lid, "user_id": uid,
        "date": str(date), "code": code, "message": msg,
    })