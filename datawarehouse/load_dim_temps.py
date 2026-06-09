# datawarehouse/load_dim_temps.py

import pandas as pd
from datetime import date, timedelta
from datawarehouse.db import get_engine_clean, exec_dw_multi, exec_many_dw
from config.settings import JOURS_FERIES

NOMS_JOURS = ["Lundi","Mardi","Mercredi","Jeudi","Vendredi","Samedi","Dimanche"]
NOMS_MOIS  = ["","Janvier","Février","Mars","Avril","Mai","Juin",
               "Juillet","Août","Septembre","Octobre","Novembre","Décembre"]
MOIS_STR   = {"JANVIER":1,"FEVRIER":2,"MARS":3,"AVRIL":4,"MAI":5,"JUIN":6,
               "JUILLET":7,"AOUT":8,"SEPTEMBRE":9,"OCTOBRE":10,"NOVEMBRE":11,"DECEMBRE":12}


def charger_dim_temps():
    print("  → dim_temps ...", end=" ")

    engine = get_engine_clean()
    dates  = set()

    # Dates depuis attendances
    try:
        df = pd.read_sql("SELECT DISTINCT date FROM attendances", engine)
        dates.update(pd.to_datetime(df["date"], errors="coerce").dt.date.dropna().tolist())
    except Exception:
        pass

    # Dates depuis leaves
    try:
        df = pd.read_sql("SELECT start_date, end_date FROM leaves", engine)
        for _, row in df.iterrows():
            try:
                s = pd.to_datetime(row["start_date"]).date()
                e = pd.to_datetime(row["end_date"]).date()
                cur = s
                while cur <= e:
                    dates.add(cur)
                    cur += timedelta(days=1)
            except Exception:
                pass
    except Exception:
        pass

    # Dates depuis payments — supporte entier et string
    try:
        df = pd.read_sql("SELECT DISTINCT year, month FROM payments", engine)
        for _, row in df.iterrows():
            try:
                m_val = row["month"]
                try:
                    m = int(float(str(m_val)))
                    if not (1 <= m <= 12):
                        m = MOIS_STR.get(str(m_val).strip().upper(), 1)
                except Exception:
                    m = MOIS_STR.get(str(m_val).strip().upper(), 1)
                dates.add(date(int(row["year"]), m, 1))
            except Exception:
                pass
    except Exception:
        pass

    if not dates:
        cur = date(2024, 1, 1)
        while cur <= date(2026, 12, 31):
            dates.add(cur)
            cur += timedelta(days=1)

    exec_dw_multi("SET FOREIGN_KEY_CHECKS = 0",
                  "TRUNCATE TABLE dim_temps",
                  "SET FOREIGN_KEY_CHECKS = 1")

    rows = []
    for d in sorted(dates):
        rows.append((
            d,
            d.day,
            d.month,
            (d.month - 1) // 3 + 1,
            d.year,
            NOMS_JOURS[d.weekday()],
            NOMS_MOIS[d.month],
            1 if str(d) in JOURS_FERIES else 0,
            1 if d.weekday() >= 5 else 0,
        ))

    exec_many_dw("""
        INSERT INTO dim_temps
            (date_complete, jour, mois, trimestre, annee,
             nom_jour, nom_mois, est_ferie, est_weekend)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
    """, rows)
    print(f"{len(rows)} dates chargées")