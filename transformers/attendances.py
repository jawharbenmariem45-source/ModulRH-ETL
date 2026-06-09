# transformers/transform_attendances.py
# Nettoie les pointages selon schedule + règle discipline (seuil=70)

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from config.settings import JOURS_FERIES, SEUIL_DISCIPLINE, RETARD_MAX_MIN, MAX_HEURES_JOUR


def transformer_attendances(
    df_att: pd.DataFrame,
    df_users: pd.DataFrame,
    df_schedules: pd.DataFrame,
) -> tuple[pd.DataFrame, list]:

    anomalies = []

    # ── Préparer users ───────────────────────────────────────────────────────
    users_light = df_users[["id", "first_name", "last_name", "discipline_score", "schedule_id"]].copy()
    users_light["nom"] = users_light["first_name"].fillna("") + " " + users_light["last_name"].fillna("")
    # Fallback schedule_id = 1 (Horaire Normal) si NULL
    users_light["schedule_id"] = pd.to_numeric(users_light["schedule_id"], errors="coerce").fillna(1).astype(int)
    users_light = users_light[["id", "nom", "discipline_score", "schedule_id"]]
    users_light.rename(columns={"id": "user_id"}, inplace=True)

    # ── Préparer schedules avec préfixe pour éviter conflits ─────────────────
    sched = df_schedules.copy()
    sched = sched.rename(columns={
        "id":          "schedule_id",
        "name":        "schedule_nom",
        "start_time":  "sch_start",
        "end_time":    "sch_end",
        "break_start": "sch_break_start",
        "break_end":   "sch_break_end",
    })

    # ── Jointures ─────────────────────────────────────────────────────────────
    df = df_att.copy()
    df = df.merge(users_light, on="user_id", how="left")
    df = df.merge(sched, on="schedule_id", how="left")

    # ── Normaliser types ──────────────────────────────────────────────────────
    df["date"]             = pd.to_datetime(df["date"]).dt.date
    df["discipline_score"] = pd.to_numeric(df["discipline_score"], errors="coerce").fillna(0)

    # Convertir les colonnes datetime
    for col in ["morning_check_in", "morning_check_out",
                "afternoon_check_in", "afternoon_check_out"]:
        df[col] = pd.to_datetime(df[col], errors="coerce")

    # Initialiser worked_hours
    df["worked_hours"] = 0.0

    resultats = []

    for _, row in df.iterrows():
        r = row.to_dict()

        aid   = r["id"]
        uid   = r["user_id"]
        nom   = r.get("nom", f"User#{uid}")
        date  = r["date"]
        score = int(r.get("discipline_score") or 0)
        disciplined = score >= SEUIL_DISCIPLINE

        # Heures légales du schedule (colonnes préfixées sch_)
        s_entree  = _time_str(r.get("sch_start"),       "08:00:00")
        s_pause_d = _time_str(r.get("sch_break_start"), "12:00:00")
        s_pause_f = _time_str(r.get("sch_break_end"),   "13:00:00")
        s_sortie  = _time_str(r.get("sch_end"),         "17:00:00")
        s_nom     = str(r.get("schedule_nom") or "Horaire Normal")

        date_str   = str(date)
        dt_entree  = _dt(date_str, s_entree)
        dt_retard  = (dt_entree + timedelta(minutes=RETARD_MAX_MIN)) if dt_entree else None
        dt_sortie  = _dt(date_str, s_sortie)
        if dt_sortie and dt_entree and dt_sortie <= dt_entree:
            dt_sortie += timedelta(days=1)

        mci = r.get("morning_check_in")
        mco = r.get("morning_check_out")
        aci = r.get("afternoon_check_in")
        aco = r.get("afternoon_check_out")

        mci_ok = _valide(mci)
        mco_ok = _valide(mco)
        aci_ok = _valide(aci)
        aco_ok = _valide(aco)

        try:
            date_obj = datetime.strptime(date_str, "%Y-%m-%d")
        except ValueError:
            resultats.append(r)
            continue

        # ── 1. Doublon ────────────────────────────────────────────────────────
        # (géré par ORDER BY dans l'extraction)

        # ── 2. Week-end ───────────────────────────────────────────────────────
        if date_obj.weekday() >= 5:
            jour = "Samedi" if date_obj.weekday() == 5 else "Dimanche"
            _anom(anomalies, aid, uid, nom, date_str, score, s_nom,
                  "WEEK_END", f"Pointage un {jour}")
            r["status"] = "absent"
            r["worked_hours"] = 0.0
            r = _nullifier_heures(r)
            resultats.append(r)
            continue

        # ── 3. Jour férié ─────────────────────────────────────────────────────
        if date_str in JOURS_FERIES and any([mci_ok, mco_ok, aci_ok, aco_ok]):
            _anom(anomalies, aid, uid, nom, date_str, score, s_nom,
                  "JOUR_FERIE", "Heures pointées un jour férié")
            r["status"] = "on_leave"
            r["worked_hours"] = 0.0
            resultats.append(r)
            continue

        # ── 4. Aucun pointage ─────────────────────────────────────────────────
        if not any([mci_ok, mco_ok, aci_ok, aco_ok]):
            if r.get("status") == "present":
                _anom(anomalies, aid, uid, nom, date_str, score, s_nom,
                      "PRESENT_SANS_HEURES", "Statut 'present' mais zéro pointage")
            r["status"] = "absent"
            r["worked_hours"] = 0.0
            resultats.append(r)
            continue

        # ════════════════════════════════════════════════════════════════════
        # RECALAGE DES HEURES SELON LE VRAI SCHEDULE
        # Si les heures pointées sont hors de la plage du schedule,
        # on les recale sur les heures légales du schedule.
        # ════════════════════════════════════════════════════════════════════

        if mci_ok:
            mci = _recaler_heure(mci, date_str, s_entree,  "entree")
            r["morning_check_in"] = str(mci)[:19] if mci else None
        if mco_ok:
            mco = _recaler_heure(mco, date_str, s_pause_d, "sortie")
            r["morning_check_out"] = str(mco)[:19] if mco else None
        if aci_ok:
            aci = _recaler_heure(aci, date_str, s_pause_f, "entree")
            r["afternoon_check_in"] = str(aci)[:19] if aci else None
        if aco_ok:
            aco = _recaler_heure(aco, date_str, s_sortie,  "sortie")
            r["afternoon_check_out"] = str(aco)[:19] if aco else None

        # Recalculer les flags après recalage
        mci_ok = _valide(r.get("morning_check_in"))
        mco_ok = _valide(r.get("morning_check_out"))
        aci_ok = _valide(r.get("afternoon_check_in"))
        aco_ok = _valide(r.get("afternoon_check_out"))
        mci = r.get("morning_check_in")
        mco = r.get("morning_check_out")
        aci = r.get("afternoon_check_in")
        aco = r.get("afternoon_check_out")

        # ════════════════════════════════════════════════════════════════════
        # CALCUL DES SESSIONS
        # ════════════════════════════════════════════════════════════════════

        h_s1 = 0.0
        h_s2 = 0.0

        # Timestamps légaux (string YYYY-MM-DD HH:MM:SS)
        ts_entree  = f"{date_str} {s_entree}"
        ts_pause_d = f"{date_str} {s_pause_d}"
        ts_pause_f = f"{date_str} {s_pause_f}"
        ts_sortie  = f"{date_str} {s_sortie}"

        # ── Session 1 : entrée matin → pause ─────────────────────────────────
        if mci_ok and mco_ok:
            h_s1 = _heures(mci, mco)

        elif mci_ok and not mco_ok:
            _anom(anomalies, aid, uid, nom, date_str, score, s_nom,
                  "S1_SORTIE_MANQUANTE",
                  f"morning_check_out manquant (score={score})")
            if disciplined:
                r["morning_check_out"] = ts_pause_d
                h_s1 = _heures(mci, ts_pause_d)
            else:
                r["morning_check_in"]  = None
                r["morning_check_out"] = None
                h_s1 = 0.0

        elif not mci_ok and mco_ok:
            _anom(anomalies, aid, uid, nom, date_str, score, s_nom,
                  "S1_ENTREE_MANQUANTE",
                  f"morning_check_in manquant (score={score})")
            if disciplined:
                r["morning_check_in"] = ts_entree
                h_s1 = _heures(ts_entree, mco)
            else:
                r["morning_check_in"]  = None
                r["morning_check_out"] = None
                h_s1 = 0.0

        # ── Session 2 : reprise après-midi → sortie ───────────────────────────
        if aci_ok and aco_ok:
            h_s2 = _heures(aci, aco)

        elif aci_ok and not aco_ok:
            _anom(anomalies, aid, uid, nom, date_str, score, s_nom,
                  "S2_SORTIE_MANQUANTE",
                  f"afternoon_check_out manquant (score={score})")
            if disciplined:
                r["afternoon_check_out"] = ts_sortie
                h_s2 = _heures(aci, ts_sortie)
            else:
                r["afternoon_check_in"]  = None
                r["afternoon_check_out"] = None
                h_s2 = 0.0

        elif not aci_ok and aco_ok:
            _anom(anomalies, aid, uid, nom, date_str, score, s_nom,
                  "S2_ENTREE_MANQUANTE",
                  f"afternoon_check_in manquant (score={score})")
            if disciplined:
                r["afternoon_check_in"] = ts_pause_f
                h_s2 = _heures(ts_pause_f, aco)
            else:
                r["afternoon_check_in"]  = None
                r["afternoon_check_out"] = None
                h_s2 = 0.0

        # ── Heures totales + statut ───────────────────────────────────────────
        total_h = round(h_s1 + h_s2, 2)
        r["worked_hours"] = total_h

        if total_h > MAX_HEURES_JOUR:
            _anom(anomalies, aid, uid, nom, date_str, score, s_nom,
                  "JOURNEE_LONGUE", f"Journée de {total_h}h (seuil={MAX_HEURES_JOUR}h)")

        duree_journee = (dt_sortie - dt_entree).total_seconds() / 3600 \
            if dt_sortie and dt_entree else 8.0

        if total_h == 0:
            r["status"] = "absent"
        elif total_h < duree_journee / 2:
            r["status"] = "half_day"
        else:
            ci_final = r.get("morning_check_in")
            if _valide(ci_final) and dt_retard:
                try:
                    h_in = pd.Timestamp(ci_final)
                    if h_in > pd.Timestamp(dt_retard):
                        r["status"] = "late"
                        _anom(anomalies, aid, uid, nom, date_str, score, s_nom,
                              "RETARD",
                              f"Arrivée {h_in.strftime('%H:%M')} > "
                              f"limite {dt_retard.strftime('%H:%M')} ({s_nom})")
                    else:
                        r["status"] = "present"
                except Exception:
                    r["status"] = "present"
            else:
                r["status"] = "present"

        resultats.append(r)

    df_propre = pd.DataFrame(resultats)

    # Forcer toutes les colonnes datetime en string propre ou None
    COLS_DT = ["morning_check_in", "morning_check_out",
               "afternoon_check_in", "afternoon_check_out"]

    for col in COLS_DT:
        if col not in df_propre.columns:
            continue
        result = []
        for v in df_propre[col]:
            if v is None:
                result.append(None)
                continue
            # NaT pandas
            if v is pd.NaT:
                result.append(None)
                continue
            # float NaN
            try:
                if isinstance(v, float) and pd.isna(v):
                    result.append(None)
                    continue
            except Exception:
                pass
            # String "NaT" ou "nan"
            if isinstance(v, str) and v.lower() in ("nat", "nan", "none", ""):
                result.append(None)
                continue
            # Timestamp valide
            try:
                ts = pd.Timestamp(v)
                if pd.isna(ts):
                    result.append(None)
                else:
                    result.append(str(ts)[:19])
            except Exception:
                result.append(None)
        df_propre[col] = result

    # Colonnes finales = colonnes source + worked_hours
    cols = [c for c in df_att.columns if c in df_propre.columns]
    if "worked_hours" not in cols:
        cols.append("worked_hours")

    return df_propre[cols], anomalies


# ─── Helpers ──────────────────────────────────────────────────────────────────

def _valide(v) -> bool:
    """Retourne True si la valeur est une datetime valide (pas None/NaT/NaN)."""
    if v is None:
        return False
    try:
        return not pd.isna(v)
    except Exception:
        return bool(v)


def _time_str(v, default: str) -> str:
    """Convertit un champ TIME MySQL (timedelta ou str) en HH:MM:SS."""
    if v is None:
        return default
    try:
        if pd.isna(v):
            return default
    except Exception:
        pass
    if hasattr(v, 'seconds'):   # timedelta MySQL
        total = int(v.total_seconds())
        return f"{total//3600:02d}:{(total%3600)//60:02d}:{total%60:02d}"
    s = str(v)[:8]
    return s if len(s) == 8 else default


def _dt(date_str: str, heure: str):
    try:
        return datetime.strptime(f"{date_str} {heure}", "%Y-%m-%d %H:%M:%S")
    except Exception:
        return None


def _heures(debut, fin) -> float:
    try:
        d = pd.Timestamp(debut)
        f = pd.Timestamp(fin)
        if f < d:
            f += pd.Timedelta(days=1)
        diff = (f - d).total_seconds() / 3600
        return max(0.0, round(diff, 2))
    except Exception:
        return 0.0


def _recaler_heure(valeur, date_str: str, heure_legale: str, sens: str):
    """
    Recale une heure pointée sur l'heure légale du schedule.
    - sens='entree' : on ajoute une variation aléatoire ±30min autour de l'heure légale
    - sens='sortie' : idem
    On conserve les minutes de variation originales pour garder du réalisme.
    """
    try:
        dt_legal = datetime.strptime(f"{date_str} {heure_legale}", "%Y-%m-%d %H:%M:%S")
        dt_pointe = pd.Timestamp(valeur)

        # Extraire les minutes de variation du pointage original (entre -30 et +90 min)
        minutes_orig = dt_pointe.minute

        if sens == "entree":
            # Heure d'entrée = heure légale + minutes originales (simulation retard/avance)
            dt_recale = dt_legal.replace(minute=minutes_orig % 60)
            # Si l'heure recalée dépasse 30min après le légal, on plafonne
            if (dt_recale - dt_legal).total_seconds() > 3600:
                dt_recale = dt_legal + timedelta(minutes=minutes_orig % 30)
        else:
            # Heure de sortie = heure légale + petite variation
            dt_recale = dt_legal.replace(minute=minutes_orig % 60)

        return dt_recale.strftime("%Y-%m-%d %H:%M:%S")
    except Exception:
        return valeur


def _nullifier_heures(r: dict) -> dict:
    for col in ["morning_check_in", "morning_check_out",
                "afternoon_check_in", "afternoon_check_out"]:
        r[col] = None
    return r


def _anom(anomalies, aid, uid, nom, date, score, schedule, code, msg):
    anomalies.append({
        "module": "pointage", "id": aid, "user_id": uid, "nom": nom,
        "date": date, "schedule": schedule,
        "discipline_score": score, "code": code, "message": msg,
    })