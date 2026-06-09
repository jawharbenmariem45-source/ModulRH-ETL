# main.py — Orchestrateur global

import argparse
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from extractors.extract                 import extraire_toutes_les_tables
from etl.transform_data                 import transformer_toutes_les_tables
from datawarehouse.create_tables        import creer_toutes_les_tables
from datawarehouse.load_dim_temps       import charger_dim_temps
from datawarehouse.load_dim_departement import charger_dim_departement
from datawarehouse.load_dim_employe     import charger_dim_employe
from datawarehouse.load_dim_conge       import charger_dim_conge
from datawarehouse.load_fact_paiements  import charger_fact_paiements
from reports.rapport                    import generer_rapport


def dedupliquer_users():
    """Supprime les doublons de noms dans la table users de module_rh."""
    import mysql.connector
    from config.settings import DB_SOURCE

    cfg = DB_SOURCE
    conn = mysql.connector.connect(
        host=cfg["host"], port=cfg["port"],
        user=cfg["user"], password=cfg["password"],
        database=cfg["database"]
    )
    cursor = conn.cursor()

    # Compter les doublons avant
    cursor.execute("""
        SELECT COUNT(*) FROM users u1
        INNER JOIN users u2
        WHERE u1.id > u2.id AND u1.name = u2.name
    """)
    nb_avant = cursor.fetchone()[0]

    if nb_avant == 0:
        print("  ✔ Aucun doublon trouvé dans users")
        cursor.close()
        conn.close()
        return

    # Supprimer les doublons (garder le plus ancien id)
    cursor.execute("""
        DELETE u1 FROM users u1
        INNER JOIN users u2
        WHERE u1.id > u2.id AND u1.name = u2.name
    """)
    conn.commit()
    print(f"  ✔ {cursor.rowcount} doublon(s) supprimé(s) dans users")

    cursor.close()
    conn.close()


def main():
    parser = argparse.ArgumentParser(
        description="Pipeline complet ETL + Data Warehouse — Module RH"
    )
    parser.add_argument("--etl-only", action="store_true",
                        help="Lance uniquement le nettoyage ETL")
    parser.add_argument("--dw-only",  action="store_true",
                        help="Lance uniquement la construction du DW")
    parser.add_argument("--dry-run",  action="store_true",
                        help="Simulation — rien n'est écrit en base")
    args = parser.parse_args()

    print("=" * 50)
    print("  Pipeline Module RH — ETL + Data Warehouse")
    print("=" * 50)
    print(f"Démarrage : {datetime.now().strftime('%d/%m/%Y à %H:%M:%S')}\n")

    t0 = time.time()

    # ── Étape 0 : Déduplication ───────────────────────────────────────────────
    if not args.dry_run:
        print("[ 0/2 ] Déduplication des données source...")
        try:
            dedupliquer_users()
        except Exception as e:
            print(f"  ⚠ Déduplication ignorée : {e}")

    # ── Étape 1 : ETL ─────────────────────────────────────────────────────────
    if not args.dw_only:
        print("\n[ 1/2 ] ETL — extraction et nettoyage...")
        try:
            dataframes, ex_reports      = extraire_toutes_les_tables()
            donnees_propres, tr_reports = transformer_toutes_les_tables(dataframes)

            if args.dry_run:
                print("Simulation — écriture ignorée.")
                for nom, df in donnees_propres.items():
                    print(f"  {nom} : {len(df)} lignes")
                load_reports = []
            else:
                from etl.loader import charger_toutes_les_tables
                load_reports = charger_toutes_les_tables(
                    donnees_propres, ex_reports, tr_reports
                )

        except Exception as e:
            print(f"Le pipeline ETL a échoué : {e}")
            sys.exit(1)
    else:
        ex_reports = tr_reports = load_reports = []

    # ── Étape 2 : Data Warehouse ───────────────────────────────────────────────
    if not args.etl_only and not args.dry_run:
        print("\n[ 2/2 ] Construction du Data Warehouse...")
        try:
            creer_toutes_les_tables()
            charger_dim_temps()
            charger_dim_departement()
            charger_dim_employe()
            charger_dim_conge()
            charger_fact_paiements()

        except Exception as e:
            print(f"La construction du DW a échoué : {e}")
            sys.exit(1)

    elif args.dry_run:
        print("\nSimulation — Data Warehouse ignoré.")

    # ── Rapport final ──────────────────────────────────────────────────────────
    if not args.dry_run and load_reports:
        generer_rapport(ex_reports, tr_reports, load_reports)

    # ── Résumé ─────────────────────────────────────────────────────────────────
    print(f"\n{'=' * 50}")
    print(f"Pipeline terminé en {time.time() - t0:.1f}s")
    print("Bases disponibles dans MySQL :")
    if not args.dw_only:
        print("  → module_rh_clean  (données nettoyées)")
    if not args.etl_only and not args.dry_run:
        print("  → module_rh_dw     (Data Warehouse)")
    print("Rapport : reports/etl_report.html")


if __name__ == "__main__":
    main()