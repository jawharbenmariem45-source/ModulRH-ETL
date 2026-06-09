# datawarehouse/create_tables.py

from datawarehouse.db import creer_base_dw, exec_dw, exec_dw_multi


def creer_toutes_les_tables():
    print("\nCréation du schéma étoile — module_rh_dw")
    print("-" * 45)

    creer_base_dw()

    exec_dw_multi(
        "SET FOREIGN_KEY_CHECKS = 0",
        "DROP TABLE IF EXISTS fait_rh_central",
        "DROP TABLE IF EXISTS fact_pointage",
        "DROP TABLE IF EXISTS fact_paiements",
        "DROP TABLE IF EXISTS fact_rh",
        "DROP TABLE IF EXISTS dim_pointage",
        "DROP TABLE IF EXISTS dim_employe",
        "DROP TABLE IF EXISTS dim_conge",
        "DROP TABLE IF EXISTS dim_departement",
        "DROP TABLE IF EXISTS dim_temps",
        "SET FOREIGN_KEY_CHECKS = 1",
    )

    # ------------------------------------------------------------------ #
    #  DIMENSIONS                                                          #
    # ------------------------------------------------------------------ #

    exec_dw("""
        CREATE TABLE dim_temps (
            id_temps      INT         NOT NULL AUTO_INCREMENT,
            date_complete DATE        NOT NULL,
            jour          TINYINT     NOT NULL,
            mois          TINYINT     NOT NULL,
            trimestre     TINYINT     NOT NULL,
            annee         SMALLINT    NOT NULL,
            nom_jour      VARCHAR(20) NOT NULL,
            nom_mois      VARCHAR(20) NOT NULL,
            est_ferie     TINYINT(1)  NOT NULL DEFAULT 0,
            est_weekend   TINYINT(1)  NOT NULL DEFAULT 0,
            PRIMARY KEY (id_temps),
            UNIQUE KEY uq_date (date_complete)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """)
    print("  ✔ dim_temps")

    exec_dw("""
        CREATE TABLE dim_departement (
            id_departement  INT          NOT NULL AUTO_INCREMENT,
            source_id       INT          NOT NULL,
            nom_departement VARCHAR(100) NOT NULL,
            PRIMARY KEY (id_departement),
            UNIQUE KEY uq_source (source_id)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """)
    print("  ✔ dim_departement")

    exec_dw("""
        CREATE TABLE dim_conge (
            id_conge        INT         NOT NULL AUTO_INCREMENT,
            type_conge      VARCHAR(50) NOT NULL,
            est_paye        TINYINT(1)  NOT NULL DEFAULT 1,
            duree_max_jours INT,
            PRIMARY KEY (id_conge),
            UNIQUE KEY uq_type (type_conge)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """)
    print("  ✔ dim_conge")

    exec_dw("""
        CREATE TABLE dim_employe (
            id_employe       INT           NOT NULL AUTO_INCREMENT,
            source_id        INT           NOT NULL,
            nom_complet      VARCHAR(200)  NOT NULL,
            email            VARCHAR(200),
            genre            VARCHAR(10),
            type_contrat     VARCHAR(50),
            schedule_nom     VARCHAR(100),
            id_departement   INT,
            poste            VARCHAR(100),
            date_embauche    DATE,
            discipline_score INT           DEFAULT 0,
            salaire_base     DECIMAL(10,3) DEFAULT 0,
            nom_company      VARCHAR(100),
            PRIMARY KEY (id_employe),
            UNIQUE KEY uq_source (source_id),
            CONSTRAINT fk_emp_dept
                FOREIGN KEY (id_departement)
                REFERENCES dim_departement (id_departement)
                ON DELETE SET NULL ON UPDATE CASCADE
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """)
    print("  ✔ dim_employe")

    # ------------------------------------------------------------------ #
    #  FACT  (grain = 1 employé × 1 jour)                                 #
    #  4 dimensions : temps, employe, departement, conge                  #
    # ------------------------------------------------------------------ #

    exec_dw("""
        CREATE TABLE fact_paiements (
            id_fait            INT           NOT NULL AUTO_INCREMENT,

            -- clés étrangères vers les 4 dimensions
            id_employe         INT           NOT NULL,
            id_temps           INT           NOT NULL,   -- date exacte du jour
            id_departement     INT,
            id_conge           INT,                      -- rempli si jour de congé

            -- statut et heures du jour
            statut_jour        VARCHAR(20)   DEFAULT NULL,
            heures_matin       DECIMAL(5,2)  DEFAULT 0,
            heures_aprem       DECIMAL(5,2)  DEFAULT 0,
            heures_travaillees DECIMAL(5,2)  DEFAULT 0,

            -- mesures paie mensuelles (répétées sur chaque jour du mois)
            salaire_base       DECIMAL(10,3) DEFAULT 0,
            salaire_brut       DECIMAL(10,3) DEFAULT 0,
            cnss               DECIMAL(10,3) DEFAULT 0,
            irpp               DECIMAL(10,3) DEFAULT 0,
            css                DECIMAL(10,3) DEFAULT 0,
            net_a_payer        DECIMAL(10,3) DEFAULT 0,
            heures_sup         DECIMAL(5,2)  DEFAULT 0,
            primes             DECIMAL(10,3) DEFAULT 0,

            -- dénormalisations
            nom_company        VARCHAR(100),
            type_contrat       VARCHAR(50),

            PRIMARY KEY (id_fait),
            CONSTRAINT fk_fp_emp    FOREIGN KEY (id_employe)     REFERENCES dim_employe     (id_employe)     ON DELETE CASCADE,
            CONSTRAINT fk_fp_temps  FOREIGN KEY (id_temps)       REFERENCES dim_temps        (id_temps)       ON DELETE CASCADE,
            CONSTRAINT fk_fp_dept   FOREIGN KEY (id_departement) REFERENCES dim_departement  (id_departement) ON DELETE SET NULL,
            CONSTRAINT fk_fp_conge  FOREIGN KEY (id_conge)       REFERENCES dim_conge        (id_conge)       ON DELETE SET NULL
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """)
    print("  ✔ fact_paiements")
    print("  5 tables créées (4 dim + 1 fact) dans module_rh_dw")