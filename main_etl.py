# main_etl.py
# Lance le pipeline ETL complet :
#   MySQL source → nettoyage → module_rh_clean
#
# Usage :
#   python main_etl.py             # pipeline complet
#   python main_etl.py --dry-run   # test sans écrire en base

import argparse
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from extractors.extract  import extraire_toutes_les_tables
from etl.transform_data  import transformer_toutes_les_tables
from etl.loader          import charger_toutes_les_tables


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--dry-run", action="store_true",
        help="Simule le pipeline sans rien écrire en base"
    )
    args = parser.parse_args()

    print("Pipeline ETL — module_rh → module_rh_clean")
    print(f"Démarrage : {datetime.now().strftime('%d/%m/%Y à %H:%M:%S')}")
    if args.dry_run:
        print("Mode simulation activé — aucune écriture en base.\n")

    t0 = time.time()

    try:
        # Étape 1 — on lit toutes les tables depuis MySQL
        dataframes, ex_reports = extraire_toutes_les_tables()

        # Étape 2 — on nettoie et on transforme les données
        donnees_propres, tr_reports = transformer_toutes_les_tables(dataframes)

        # Étape 3 — on charge les données propres dans module_rh_clean
        if args.dry_run:
            print("Simulation — aperçu des données qui seraient chargées :")
            for nom, df in donnees_propres.items():
                print(f"  {nom} : {len(df)} lignes")
        else:
            charger_toutes_les_tables(donnees_propres, ex_reports, tr_reports)

    except ConnectionError as e:
        print(str(e))
        sys.exit(1)
    except Exception as e:
        print(f"Erreur inattendue : {e}")
        sys.exit(1)

    print(f"\nTerminé en {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()