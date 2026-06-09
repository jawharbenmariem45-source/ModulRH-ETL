# datawarehouse/load_dim_conge.py

from datawarehouse.db import exec_dw_multi, exec_many_dw

TYPES_CONGE = [
    ("Congé Annuel", 1, 30),
    ("Maladie",      1, 90),
    ("Sans solde",   0, None),
    ("Paternité",    1, 3),
    ("Maternité",    1, 30),
]


def charger_dim_conge():
    print("  → dim_conge ...", end=" ")

    exec_dw_multi("SET FOREIGN_KEY_CHECKS = 0",
                  "TRUNCATE TABLE dim_conge",
                  "SET FOREIGN_KEY_CHECKS = 1")

    exec_many_dw("""
        INSERT INTO dim_conge (type_conge, est_paye, duree_max_jours)
        VALUES (%s, %s, %s)
    """, TYPES_CONGE)

    print(f"{len(TYPES_CONGE)} types de congés chargés")