# transformers/transform_payments.py

import pandas as pd
import random
import string

CNSS_TAUX = 0.0968

MOIS_NOMS = {
    1: "JANVIER", 2: "FEVRIER", 3: "MARS", 4: "AVRIL",
    5: "MAI", 6: "JUIN", 7: "JUILLET", 8: "AOUT",
    9: "SEPTEMBRE", 10: "OCTOBRE", 11: "NOVEMBRE", 12: "DECEMBRE"
}

MOIS_VALIDES = set(MOIS_NOMS.values())


def _mois_str(v) -> str:
    """Convertit 1-12 ou 'JANVIER' en nom de mois string."""
    if v is None:
        return ""
    try:
        n = int(float(str(v)))
        return MOIS_NOMS.get(n, str(v).strip().upper())
    except Exception:
        return str(v).strip().upper()


def transformer_payments(df_payments: pd.DataFrame) -> tuple[pd.DataFrame, list]:
    anomalies = []
    df = df_payments.copy()

    # Normaliser month en nom string
    df["month"] = df["month"].apply(_mois_str)
    # Normaliser year en entier
    df["year"] = pd.to_numeric(df["year"], errors="coerce").fillna(0).astype(int)

    seen: dict[str, int] = {}
    drop_ids = []

    for idx, row in df.iterrows():
        pid   = row["id"]
        uid   = row["user_id"]
        mois  = str(row.get("month") or "").strip().upper()
        annee = str(row.get("year")  or "").strip()

        def _f(col):
            try:
                return float(str(row.get(col) or 0))
            except Exception:
                return 0.0

        brut  = _f("gross_salary")
        net   = _f("amount")
        cnss  = _f("cnss")
        ref   = str(row.get("reference") or "")

        # ── 1. Mois invalide ──────────────────────────────────────────────────
        if mois not in MOIS_VALIDES:
            _anom(anomalies, pid, uid, mois, annee, "MOIS_INVALIDE",
                  f"Valeur month invalide : '{mois}'")

        # ── 2. Doublon user + mois + année ────────────────────────────────────
        key = f"{uid}_{mois}_{annee}"
        if key in seen:
            _anom(anomalies, pid, uid, mois, annee, "DOUBLON",
                  f"Fiche de paie en double (premier id={seen[key]})")
            drop_ids.append(pid)
            continue
        seen[key] = pid

        # ── 3. Net > Brut ─────────────────────────────────────────────────────
        if net > 0 and brut > 0 and net > brut:
            _anom(anomalies, pid, uid, mois, annee, "NET_SUPERIEUR_BRUT",
                  f"amount={net} > gross_salary={brut}")

        # ── 4. CNSS mal calculé (tolérance ±1 TND) ───────────────────────────
        cnss_attendu = round(brut * CNSS_TAUX, 3)
        if brut > 0 and abs(cnss - cnss_attendu) > 1.0:
            _anom(anomalies, pid, uid, mois, annee, "CNSS_INCORRECT",
                  f"CNSS={cnss} attendu≈{cnss_attendu}")
            df.at[idx, "cnss"] = cnss_attendu

        # ── 5. Référence manquante ────────────────────────────────────────────
        if not ref or not ref.startswith("PAY-"):
            new_ref = "PAY-" + "".join(
                random.choices(string.ascii_uppercase + string.digits, k=6)
            )
            _anom(anomalies, pid, uid, mois, annee, "REFERENCE_MANQUANTE",
                  f"Référence invalide '{ref}' → générée {new_ref}")
            df.at[idx, "reference"] = new_ref

        # ── 6. Net = 0 ────────────────────────────────────────────────────────
        if net == 0 and brut > 0:
            _anom(anomalies, pid, uid, mois, annee, "NET_ZERO",
                  f"amount=0 alors que gross_salary={brut}")

    # Supprimer les doublons
    df = df[~df["id"].isin(drop_ids)]
    cols = [c for c in df_payments.columns if c in df.columns]
    return df[cols], anomalies


def _anom(anomalies, pid, uid, mois, annee, code, msg):
    anomalies.append({
        "module": "paiement", "id": pid, "user_id": uid,
        "periode": f"{mois} {annee}", "code": code, "message": msg,
    })