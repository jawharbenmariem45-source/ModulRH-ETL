# etl/loader.py

import pandas as pd
import mysql.connector
from datetime import datetime
from config.settings import DB_SOURCE, DB_CLEAN


def _creer_base_clean():
    cfg = DB_SOURCE.copy()
    cfg.pop("database")
    conn = mysql.connector.connect(**cfg)
    cursor = conn.cursor()
    cursor.execute(
        "CREATE DATABASE IF NOT EXISTS module_rh_clean "
        "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
    )
    conn.commit()
    cursor.close()
    conn.close()


def _charger_table(nom: str, df: pd.DataFrame) -> dict:
    from sqlalchemy import create_engine

    t0 = datetime.now()
    try:
        cfg = DB_CLEAN
        url = (f"mysql+mysqlconnector://{cfg['user']}:{cfg['password']}"
               f"@{cfg['host']}:{cfg['port']}/{cfg['database']}"
               f"?charset={cfg['charset']}")
        engine = create_engine(url)

        for col in df.columns:
            if pd.api.types.is_timedelta64_dtype(df[col]):
                df[col] = df[col].apply(
                    lambda x: (
                        f"{int(x.total_seconds())//3600:02d}:"
                        f"{(int(x.total_seconds())%3600)//60:02d}:"
                        f"{int(x.total_seconds())%60:02d}"
                    ) if pd.notna(x) else None
                )

        for col in df.columns:
            if pd.api.types.is_datetime64_any_dtype(df[col]):
                df[col] = df[col].where(df[col].notna(), other=None)
            elif df[col].dtype == object:
                df[col] = df[col].apply(
                    lambda x: None if (
                        x is None or
                        (isinstance(x, float) and pd.isna(x)) or
                        str(x) in ('NaT', 'nan', 'None', '')
                    ) else x
                )

        df.to_sql(
            name=nom,
            con=engine,
            if_exists="replace",
            index=False,
            chunksize=500,
        )

        duree = (datetime.now() - t0).total_seconds()
        print(f"  ✔ {nom:<25} {len(df):>5} lignes chargées  ({duree:.2f}s)")
        return {"table": nom, "statut": "OK", "lignes": len(df), "duree_s": round(duree, 2)}

    except Exception as e:
        print(f"  ✘ {nom} — {e}")
        return {"table": nom, "statut": "ERREUR", "message": str(e)}


def charger_toutes_les_tables(
    donnees_propres: dict,
    ex_reports: list,
    tr_reports: list,
) -> list:
    print("\nChargement — mémoire → module_rh_clean")
    print("-" * 45)

    _creer_base_clean()

    rapports = []

    # Ordre d'insertion (respecter les FK)
    ordre = [
        "companies", "schedules", "departements",
        "postes", "contract_types", "users",
        "contracts", "attendances", "leaves", "payments",
    ]

    for nom in ordre:
        if nom in donnees_propres and not donnees_propres[nom].empty:
            rapport = _charger_table(nom, donnees_propres[nom])
            rapports.append(rapport)

    total = sum(r.get("lignes", 0) for r in rapports if r["statut"] == "OK")
    print(f"\n  Total chargé : {total} lignes dans module_rh_clean")

    return rapports