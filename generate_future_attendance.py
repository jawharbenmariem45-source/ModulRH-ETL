"""
Génère des pointages réalistes pour les 30 prochains jours
et les insère dans module_rh (table attendances).
"""

import sys
sys.path.insert(0, 'D:/Module_RH')

import mysql.connector
import random
from datetime import date, timedelta
from config.settings import DB_SOURCE

# Schedules
SCHEDULES = {
    1: {"start": (8, 0),  "end": (17, 0)},   # Normal
    2: {"start": (6, 0),  "end": (14, 0)},   # Matin
    3: {"start": (14, 0), "end": (22, 0)},   # Après-midi
    4: {"start": (22, 0), "end": (6, 0)},    # Nuit
}

JOURS_FERIES = {
    "2026-06-01", "2026-06-10", "2026-06-25",
}

conn = mysql.connector.connect(**DB_SOURCE)
cursor = conn.cursor(dictionary=True)

# Récupérer les employés avec leur schedule
cursor.execute("""
    SELECT u.id, u.schedule_id, u.discipline_score
    FROM users u
    JOIN model_has_roles mr ON mr.model_id = u.id
        AND mr.model_type = 'App\\\\Models\\\\User'
    JOIN roles r ON r.id = mr.role_id
    WHERE r.name = 'employer'
""")
employees = cursor.fetchall()
print(f"Employés trouvés : {len(employees)}")

today      = date.today()
end_date   = today + timedelta(days=30)
inserted   = 0
skipped    = 0

cur_date = today
while cur_date <= end_date:
    date_str = str(cur_date)

    # Ignorer week-ends
    if cur_date.weekday() >= 5:
        cur_date += timedelta(days=1)
        continue

    # Ignorer jours fériés
    if date_str in JOURS_FERIES:
        cur_date += timedelta(days=1)
        continue

    for emp in employees:
        uid       = emp["id"]
        sched_id  = emp["schedule_id"] or 1
        score     = emp["discipline_score"] or 50
        sched     = SCHEDULES.get(sched_id, SCHEDULES[1])

        # Vérifier si pointage existe déjà
        cursor.execute(
            "SELECT id FROM attendances WHERE user_id = %s AND date = %s",
            (uid, date_str)
        )
        if cursor.fetchone():
            skipped += 1
            continue

        # Probabilité présence selon discipline
        present_prob = 0.85 if score >= 70 else 0.70
        rand = random.random()

        if rand > present_prob:
            # Absent
            cursor.execute("""
                INSERT INTO attendances
                    (user_id, date, status,
                     morning_check_in, morning_check_out,
                     afternoon_check_in, afternoon_check_out)
                VALUES (%s, %s, 'absent', NULL, NULL, NULL, NULL)
            """, (uid, date_str))
        else:
            # Présent — générer les heures
            sh, sm = sched["start"]
            eh, em = sched["end"]

            # Retard aléatoire (0-45 min)
            retard = random.randint(0, 45) if score < 70 else random.randint(0, 15)
            ci_h   = sh
            ci_m   = sm + retard
            if ci_m >= 60:
                ci_h += 1
                ci_m -= 60

            # Pause (2h après entrée)
            pause_d_h = ci_h + 3
            pause_d_m = ci_m
            pause_f_h = pause_d_h + 1
            pause_f_m = pause_d_m

            # Sortie
            co_h = eh
            co_m = em + random.randint(-10, 20)
            if co_m < 0:
                co_h -= 1
                co_m += 60
            elif co_m >= 60:
                co_h += 1
                co_m -= 60

            status = "late" if retard > 30 else "present"

            mci = f"{date_str} {ci_h:02d}:{ci_m:02d}:00"
            mco = f"{date_str} {pause_d_h:02d}:{pause_d_m:02d}:00"
            aci = f"{date_str} {pause_f_h:02d}:{pause_f_m:02d}:00"
            aco = f"{date_str} {co_h:02d}:{co_m:02d}:00"

            cursor.execute("""
                INSERT INTO attendances
                    (user_id, date, status,
                     morning_check_in, morning_check_out,
                     afternoon_check_in, afternoon_check_out)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
            """, (uid, date_str, status, mci, mco, aci, aco))

        inserted += 1

    conn.commit()
    print(f"  ✔ {date_str} — {len(employees)} employés traités")
    cur_date += timedelta(days=1)

cursor.close()
conn.close()

print(f"\n✅ {inserted} pointages insérés, {skipped} ignorés (existants)")
print("Relancez python main.py pour mettre à jour le DW !")
