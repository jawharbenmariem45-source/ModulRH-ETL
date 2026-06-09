# datawarehouse/db.py

import mysql.connector
from sqlalchemy import create_engine
from config.settings import DB_CLEAN, DB_DW


def get_engine_clean():
    cfg = DB_CLEAN
    url = (f"mysql+mysqlconnector://{cfg['user']}:{cfg['password']}"
           f"@{cfg['host']}:{cfg['port']}/{cfg['database']}"
           f"?charset={cfg['charset']}")
    return create_engine(url)


def get_engine_dw():
    cfg = DB_DW
    url = (f"mysql+mysqlconnector://{cfg['user']}:{cfg['password']}"
           f"@{cfg['host']}:{cfg['port']}/{cfg['database']}"
           f"?charset={cfg['charset']}")
    return create_engine(url)


def get_conn_dw():
    return mysql.connector.connect(**DB_DW)


def creer_base_dw():
    cfg = DB_DW.copy()
    cfg.pop("database")
    conn = mysql.connector.connect(**cfg)
    cursor = conn.cursor()
    cursor.execute(
        "CREATE DATABASE IF NOT EXISTS module_rh_dw "
        "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
    )
    conn.commit()
    cursor.close()
    conn.close()


def exec_dw(sql: str, params: tuple = ()):
    conn = get_conn_dw()
    cursor = conn.cursor()
    cursor.execute(sql, params)
    conn.commit()
    cursor.close()
    conn.close()


def exec_dw_multi(*statements: str):
    """Exécute plusieurs SQL dans la MÊME connexion (SET FK + TRUNCATE)."""
    conn = get_conn_dw()
    cursor = conn.cursor()
    for sql in statements:
        cursor.execute(sql)
    conn.commit()
    cursor.close()
    conn.close()


def exec_many_dw(sql: str, data: list, chunk: int = 500):
    """Insert par chunks pour éviter max_allowed_packet."""
    if not data:
        return
    conn = get_conn_dw()
    cursor = conn.cursor()
    for i in range(0, len(data), chunk):
        cursor.executemany(sql, data[i:i+chunk])
    conn.commit()
    cursor.close()
    conn.close()