# Module RH — Pipeline ETL + Data Warehouse

## Description
Module RH est un projet de Business Intelligence (BI) réalisé dans le cadre du PFE 2026.
Il consiste à nettoyer, transformer et charger les données RH d'une plateforme ERP SaaS
générées avec des factories Laravel (données fake),
afin de les rendre réelles et exploitables dans un DataWarehouse.

## Architecture : ETL Pipeline — Layered Architecture
J'ai opté pour une approche modulaire (Layered Architecture) afin de séparer proprement l'extraction, la logique de nettoyage et le chargement dans le DataWarehouse.

```
ModulRH-ETL/
│
├── config/             # Connexion BDD (MySQL)
├── extraction/         # Récupération des données brutes
├── transformation/     # Scripts de nettoyage par domaine (Users, Payments, Congés...)
│   └── etl/            # Nettoyage qualité + calculs métier
├── datawarehouse/      # Chargement des tables de dimensions et faits
├── data/               # Logs et rapports d'exécution (CSV)
├── main.py             # Nettoyage des données
├── main_etl.py         # ETL qualité
├── main_dw.py          # DataWarehouse
└── README.md
```

## Technologies utilisées

| Outil | Version | Rôle |
|---|---|---|
| Python | 3.12 | Langage principal |
| SQLAlchemy | — | Connexion MySQL |
| pandas | — | Manipulation données |
| pymysql | — | Driver MySQL |
| phpMyAdmin | — | Vérification visuelle |
| MySQL (XAMPP) | MariaDB 10.4 | Base de données source |
| Power BI Desktop | — | Dashboards BI |
| VS Code | — | Environnement de développement |

## Base de données source
**Nom :** `module_rh`  
**Hôte :** `127.0.0.1`

| Table | Action | Statut |
|---|---|---|
| users | Nettoyage + rôles | 
| departements | Extract (référence) | 
| postes | Extract (référence) | 
| contract_types | Extract (référence) | 
| contracts | Nettoyage cohérence | 
| attendances | Nettoyage + calcul heures |
| leaves | Vérification règles légales | 
| payments | Normalisation paie TND | 

## Pipeline ETL

| Étape | Fichier | Action |
|---|---|---|
| 1 | `main.py` | Nettoyage données fake → réelles |
| 2 | `main_etl.py` | Qualité : doublons, incohérences, calculs |
| 3 | `main_dw.py` | Chargement DataWarehouse |

## DataWarehouse
Base de données : `module_rh_dw`

```
dim_temps
dim_employe
dim_departement
dim_conge
FACT_PAIEMENTS
```

## Comment exécuter

### 1. Prérequis
```bash
pip install -r requirements.txt
```

### 2. Lancer le pipeline
Lancer dans l'ordre :

1. `main.py`
2. `main_etl.py`
3. `main_dw.py`

### 3. Résultat attendu
```
Connexion réussie !
TERMINÉ AVEC SUCCÈS !
```
