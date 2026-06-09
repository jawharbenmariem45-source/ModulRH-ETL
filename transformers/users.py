# transformers/transform_users.py

import pandas as pd
from datetime import date, timedelta
from config.settings import SMIG_MENSUEL


def calculer_discipline_score(uid: int, df_attendances: pd.DataFrame, df_leaves: pd.DataFrame) -> int:
    """Recalcule le score de discipline sur les 6 derniers mois."""
    debut = (date.today() - timedelta(days=180)).strftime("%Y-%m-%d")
    fin   = date.today().strftime("%Y-%m-%d")

    # Filtrer les pointages de cet employé sur 6 mois
    att = df_attendances[
        (df_attendances["user_id"] == uid) &
        (df_attendances["date"] >= debut) &
        (df_attendances["date"] <= fin)
    ]

    nb_travailles = len(att[att["status"].isin(["present", "late"])])
    nb_retards    = len(att[att["status"] == "late"])
    nb_absences   = len(att[att["status"] == "absent"])

    # Congés approuvés sur 6 mois
    lv = df_leaves[
        (df_leaves["user_id"] == uid) &
        (df_leaves["status"] == "approved") &
        (df_leaves["start_date"] >= debut) &
        (df_leaves["start_date"] <= fin)
    ]
    jours_conge = lv["days_count"].sum() if not lv.empty else 0

    if nb_travailles == 0:
        return 100

    taux_retard  = (nb_retards  / nb_travailles) * 100
    taux_absence = (nb_absences / nb_travailles) * 100
    conge_excess = max(int(jours_conge) - 6, 0)

    score = 100 - (taux_retard * 0.5) - (taux_absence * 1.0) - (conge_excess * 2)
    return max(0, min(100, int(round(score))))


def transformer_users(
    df_users: pd.DataFrame,
    df_contracts: pd.DataFrame,
    df_attendances: pd.DataFrame = None,
    df_leaves: pd.DataFrame = None,
) -> tuple[pd.DataFrame, list]:

    anomalies = []

    # Dernier contrat par user depuis contracts
    ec = df_contracts.copy()
    ec["start_date"] = pd.to_datetime(ec["start_date"], errors="coerce")
    ec = ec.sort_values("start_date", ascending=False)
    ec = ec.drop_duplicates(subset=["user_id"], keep="first")[
        ["user_id", "contrat_nom", "end_date"]
    ].rename(columns={"end_date": "contrat_end"})

    df = df_users.copy()
    df = df.merge(ec, left_on="id", right_on="user_id", how="left")

    today = str(date.today())

    # Préparer les dates pour le calcul discipline
    if df_attendances is not None and not df_attendances.empty:
        df_att = df_attendances.copy()
        df_att["date"] = pd.to_datetime(df_att["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    else:
        df_att = None

    if df_leaves is not None and not df_leaves.empty:
        df_lv = df_leaves.copy()
        df_lv["start_date"] = pd.to_datetime(df_lv["start_date"], errors="coerce").dt.strftime("%Y-%m-%d")
    else:
        df_lv = None

    for idx, row in df.iterrows():
        uid = row["id"]
        nom = f"{row.get('first_name','')} {row.get('last_name','')}".strip() \
              or row.get("name", f"User#{uid}")

        # ── 1. Salaire nul ────────────────────────────────────────────────────
        try:
            sal = float(str(row.get("salary") or 0))
        except Exception:
            sal = 0.0

        if sal <= 0:
            _anom(anomalies, uid, nom, "SALAIRE_ZERO",
                  f"Salaire invalide : '{row.get('salary')}'")
            df.at[idx, "salary"] = str(SMIG_MENSUEL)

        # ── 2. Genre manquant ─────────────────────────────────────────────────
        if not row.get("gender"):
            _anom(anomalies, uid, nom, "GENRE_MANQUANT",
                  "Champ gender NULL — révision manuelle requise")

        # ── 3. Champs obligatoires ────────────────────────────────────────────
        for champ in ["departement_id", "schedule_id"]:
            val = row.get(champ)
            if val is None or (isinstance(val, float) and pd.isna(val)):
                _anom(anomalies, uid, nom, "CHAMP_MANQUANT",
                      f"Champ obligatoire manquant : {champ}")

        # ── 4. Contrat expiré ─────────────────────────────────────────────────
        contrat   = str(row.get("contrat_nom") or row.get("contract_type") or "")
        ec_end    = str(row.get("contrat_end") or "")
        if contrat in ("CDD", "CIVP", "Karama") and ec_end and len(ec_end) >= 10:
            if ec_end[:10] < today:
                _anom(anomalies, uid, nom, "CONTRAT_EXPIRE",
                      f"Contrat {contrat} expiré le {ec_end[:10]}")

        # ── 5. Email invalide ─────────────────────────────────────────────────
        email = str(row.get("email") or "")
        if "@" not in email:
            _anom(anomalies, uid, nom, "EMAIL_INVALIDE",
                  f"Email invalide : '{email}'")
            df.at[idx, "email"] = f"employe_{uid}@risetrack.local"

        # ── 6. RIB manquant ───────────────────────────────────────────────────
        if not row.get("rib"):
            _anom(anomalies, uid, nom, "RIB_MANQUANT",
                  "Numéro RIB manquant — paiement impossible")

        # ── 7. Genre suspect → correction automatique ────────────────────────
        prenom = str(row.get("first_name") or "").lower().strip()
        gender = str(row.get("gender") or "")

        PRENOMS_FEMININS  = {
            "sana","nesrine","meriem","rim","olfa","cyrine","dorra","mariem",
            "amina","houda","ines","rania","nadia","fatma","wafa","sirine",
            "asma","cyrine","emna","ghofrane","hajer","hela","ichrak","jihene",
            "khadija","latifa","lobna","mouna","nour","radhia","rahma","roua",
            "salma","sawsen","selma","sonia","yasmine","zeineb","zohra"
        }
        PRENOMS_MASCULINS = {
            "farouk","walid","nabil","fares","jawher","anis","issam","ahmed",
            "sofien","hamza","bilel","omar","yassine","sami","slim","mohamed",
            "adel","amine","aymen","bassem","bilel","chiheb","hatem","houcem",
            "karim","khalil","mehdi","montassar","mourad","oussama","rafik",
            "ramzi","riadh","saber","seifeddine","tarek","wassim","zied"
        }

        if gender == "Homme" and prenom in PRENOMS_FEMININS:
            _anom(anomalies, uid, nom, "GENRE_CORRIGE",
                  f"Genre corrigé : 'Homme' → 'Femme' (prénom féminin : '{prenom}')")
            df.at[idx, "gender"] = "Femme"

        elif gender == "Femme" and prenom in PRENOMS_MASCULINS:
            _anom(anomalies, uid, nom, "GENRE_CORRIGE",
                  f"Genre corrigé : 'Femme' → 'Homme' (prénom masculin : '{prenom}')")
            df.at[idx, "gender"] = "Homme"

        elif not gender:
            if prenom in PRENOMS_FEMININS:
                df.at[idx, "gender"] = "Femme"
                _anom(anomalies, uid, nom, "GENRE_IMPUTE",
                      f"Genre imputé à 'Femme' d'après le prénom '{prenom}'")
            elif prenom in PRENOMS_MASCULINS:
                df.at[idx, "gender"] = "Homme"
                _anom(anomalies, uid, nom, "GENRE_IMPUTE",
                      f"Genre imputé à 'Homme' d'après le prénom '{prenom}'")

        # ── 8. Recalcul score discipline ──────────────────────────────────────
        if df_att is not None and df_lv is not None:
            nouveau_score = calculer_discipline_score(uid, df_att, df_lv)
            ancien_score  = int(row.get("discipline_score") or 100)
            if abs(nouveau_score - ancien_score) > 5:
                _anom(anomalies, uid, nom, "DISCIPLINE_RECALCULE",
                      f"Score recalculé : {ancien_score} → {nouveau_score}")
            df.at[idx, "discipline_score"] = nouveau_score

    # Garder uniquement les colonnes originales de users
    cols = [c for c in df_users.columns if c in df.columns]
    return df[cols], anomalies


def _anom(anomalies, uid, nom, code, msg):
    anomalies.append({
        "module": "employe", "user_id": uid,
        "nom": nom, "code": code, "message": msg,
    })