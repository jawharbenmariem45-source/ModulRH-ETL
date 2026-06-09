# etl/transform_data.py
# Orchestre toutes les transformations :
# DataFrames bruts → DataFrames propres + rapport d'anomalies

from transformers.attendances import transformer_attendances
from transformers.leaves      import transformer_leaves
from transformers.users       import transformer_users
from transformers.payments    import transformer_payments


def transformer_toutes_les_tables(
    dataframes: dict,
) -> tuple[dict, list]:
    """
    Reçoit les DataFrames bruts extraits de module_rh.
    Retourne (donnees_propres: dict, rapports: list).
    """
    print("\nTransformation — nettoyage et correction des données")
    print("-" * 45)

    donnees_propres = {}
    rapports        = []
    toutes_anomalies = []

    # ── Tables copiées sans transformation ────────────────────────────────────
    for table in ["schedules", "departements", "postes", "companies", "contract_types"]:
        if table in dataframes:
            donnees_propres[table] = dataframes[table]
            print(f"  ✔ {table:<25} copié sans modification")

    # ── Employés ──────────────────────────────────────────────────────────────
    print(f"  → Transformation users...")
    df_employers_propre, anom_users = transformer_users(
        dataframes["users"],
        dataframes["contracts"],
        dataframes.get("attendances"),
        dataframes.get("leaves"),
    )
    donnees_propres["users"]     = df_employers_propre
    donnees_propres["contracts"] = dataframes["contracts"]
    toutes_anomalies.extend(anom_users)
    _afficher_stats("users", dataframes["users"], df_employers_propre, anom_users)

    # ── Pointages ─────────────────────────────────────────────────────────────
    print(f"  → Transformation attendances...")
    df_att_propre, anom_att = transformer_attendances(
        dataframes["attendances"],
        dataframes["users"],
        dataframes["schedules"],
    )
    donnees_propres["attendances"] = df_att_propre
    toutes_anomalies.extend(anom_att)
    _afficher_stats("attendances", dataframes["attendances"], df_att_propre, anom_att)

    # ── Congés ────────────────────────────────────────────────────────────────
    print(f"  → Transformation leaves...")
    df_leaves_propre, anom_leaves = transformer_leaves(
        dataframes["leaves"],
        dataframes["users"],
        dataframes["contracts"],
    )
    donnees_propres["leaves"] = df_leaves_propre
    toutes_anomalies.extend(anom_leaves)
    _afficher_stats("leaves", dataframes["leaves"], df_leaves_propre, anom_leaves)

    # ── Paiements ─────────────────────────────────────────────────────────────
    print(f"  → Transformation payments...")
    df_pay_propre, anom_pay = transformer_payments(dataframes["payments"])
    donnees_propres["payments"] = df_pay_propre
    toutes_anomalies.extend(anom_pay)
    _afficher_stats("payments", dataframes["payments"], df_pay_propre, anom_pay)

    # ── Rapport global ────────────────────────────────────────────────────────
    total_anom = len(toutes_anomalies)
    print(f"\n  Total anomalies détectées : {total_anom}")

    rapports.append({
        "etape":    "transformation",
        "anomalies": toutes_anomalies,
        "total":     total_anom,
    })

    return donnees_propres, rapports


def _afficher_stats(nom, df_avant, df_apres, anomalies):
    diff = len(df_avant) - len(df_apres)
    sup  = f" (−{diff} lignes supprimées)" if diff > 0 else ""
    print(f"  ✔ {nom:<25} {len(df_apres):>5} lignes  "
          f"{len(anomalies):>3} anomalies{sup}")