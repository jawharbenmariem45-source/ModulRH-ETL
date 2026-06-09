import sys
sys.path.insert(0, 'D:/Module_RH')

import pandas as pd
from datetime import date
from datawarehouse.db import get_engine_clean

engine = get_engine_clean()
today = str(date.today())
print(f"Aujourd'hui : {today}")

df = pd.read_sql(f"""
    SELECT user_id, date, status, morning_check_in, worked_hours
    FROM attendances
    WHERE date = '{today}'
    LIMIT 5
""", engine)

print(f"Pointages trouvés : {len(df)}")
print(df)

# Vérifier les dernières dates disponibles
df2 = pd.read_sql("""
    SELECT DISTINCT date 
    FROM attendances 
    ORDER BY date DESC 
    LIMIT 5
""", engine)
print("\nDernières dates disponibles :")
print(df2)
