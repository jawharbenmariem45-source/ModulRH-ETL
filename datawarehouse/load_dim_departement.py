# datawarehouse/load_dim_departement.py

import pandas as pd
from datawarehouse.db import get_engine_clean, exec_dw_multi, exec_many_dw


def charger_dim_departement():
    print("  → dim_departement ...", end=" ")

    engine = get_engine_clean()
    df = pd.read_sql("SELECT id, name FROM departements", engine)

    exec_dw_multi("SET FOREIGN_KEY_CHECKS = 0",
                  "TRUNCATE TABLE dim_departement",
                  "SET FOREIGN_KEY_CHECKS = 1")

    rows = [(int(row["id"]), str(row["name"])) for _, row in df.iterrows()]

    exec_many_dw("""
        INSERT INTO dim_departement (source_id, nom_departement)
        VALUES (%s, %s)
    """, rows)
    print(f"{len(rows)} départements chargés")