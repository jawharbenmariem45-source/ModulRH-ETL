# reports/rapport.py
# Génère un rapport HTML horodaté dans reports/

import os
from datetime import datetime


def generer_rapport(ex_reports: list, tr_reports: list, load_reports: list):
    """Génère reports/etl_report.html"""

    os.makedirs("reports", exist_ok=True)
    ts = datetime.now().strftime("%d/%m/%Y à %H:%M:%S")

    # Toutes les anomalies
    anomalies = []
    for r in tr_reports:
        anomalies.extend(r.get("anomalies", []))

    # Résumé par module
    modules: dict[str, dict] = {}
    for a in anomalies:
        m = a.get("module", "?")
        if m not in modules:
            modules[m] = {"total": 0, "codes": {}}
        modules[m]["total"] += 1
        code = a.get("code", "?")
        modules[m]["codes"][code] = modules[m]["codes"].get(code, 0) + 1

    # ── HTML ──────────────────────────────────────────────────────────────────
    lignes_modules = ""
    for mod, stats in modules.items():
        codes_html = "".join(
            f"<tr><td>{c}</td><td>{n}</td></tr>"
            for c, n in sorted(stats["codes"].items())
        )
        lignes_modules += f"""
        <div class="module">
            <h3>Module : {mod.upper()}</h3>
            <p><strong>{stats['total']}</strong> anomalie(s) détectée(s)</p>
            <table>
                <tr><th>Code</th><th>Occurrences</th></tr>
                {codes_html}
            </table>
        </div>"""

    lignes_anomalies = ""
    for a in anomalies:
        couleur = {
            "DOUBLON":           "#fff3cd",
            "WEEK_END":          "#d1ecf1",
            "JOUR_FERIE":        "#d1ecf1",
            "RETARD":            "#ffeeba",
            "CONTRAT_EXPIRE":    "#f8d7da",
            "SALAIRE_ZERO":      "#f8d7da",
            "GENRE_INCORRECT":   "#f8d7da",
            "CIVP_SANS_DROIT":   "#f8d7da",
            "CHEVAUCHEMENT":     "#f8d7da",
        }.get(a.get("code", ""), "#ffffff")

        lignes_anomalies += f"""
        <tr style="background:{couleur}">
            <td>{a.get('module','')}</td>
            <td>{a.get('user_id','')}</td>
            <td>{a.get('nom', a.get('nom',''))}</td>
            <td>{a.get('date', a.get('periode',''))}</td>
            <td><strong>{a.get('code','')}</strong></td>
            <td>{a.get('message','')}</td>
        </tr>"""

    total_charge = sum(r.get("lignes", 0) for r in load_reports if r.get("statut") == "OK")

    html = f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="UTF-8">
<title>Rapport ETL — Module RH</title>
<style>
  body       {{ font-family: Arial, sans-serif; margin: 30px; color: #333; }}
  h1         {{ color: #2c3e50; border-bottom: 3px solid #3498db; padding-bottom:10px; }}
  h2         {{ color: #2980b9; margin-top: 30px; }}
  h3         {{ color: #16a085; }}
  .module    {{ background: #f9f9f9; border-left: 4px solid #3498db;
               padding: 15px; margin: 10px 0; border-radius: 4px; }}
  .badge     {{ display:inline-block; padding:4px 10px; border-radius:12px;
               background:#3498db; color:#fff; font-weight:bold; }}
  table      {{ border-collapse: collapse; width: 100%; margin-top: 10px; }}
  th         {{ background: #2c3e50; color: #fff; padding: 8px; text-align:left; }}
  td         {{ border: 1px solid #ddd; padding: 7px; font-size: 13px; }}
  tr:hover   {{ opacity: 0.9; }}
  .ok        {{ color: #27ae60; font-weight: bold; }}
  .err       {{ color: #e74c3c; font-weight: bold; }}
</style>
</head>
<body>

<h1>Rapport ETL — Module RH</h1>
<p>Généré le <strong>{ts}</strong></p>

<h2>Résumé</h2>
<p>
  Anomalies détectées : <span class="badge">{len(anomalies)}</span> &nbsp;|&nbsp;
  Lignes chargées dans module_rh_clean : <span class="badge">{total_charge}</span>
</p>

<h2>Par module</h2>
{lignes_modules}

<h2>Chargement (module_rh_clean)</h2>
<table>
  <tr><th>Table</th><th>Statut</th><th>Lignes</th><th>Durée</th></tr>
  {"".join(
      f"<tr><td>{r.get('table','')}</td>"
      f"<td class='{'ok' if r.get('statut')=='OK' else 'err'}'>{r.get('statut','')}</td>"
      f"<td>{r.get('lignes','')}</td>"
      f"<td>{r.get('duree_s','')}s</td></tr>"
      for r in load_reports
  )}
</table>

<h2>Détail des anomalies</h2>
<table>
  <tr>
    <th>Module</th><th>User ID</th><th>Nom</th>
    <th>Date / Période</th><th>Code</th><th>Message</th>
  </tr>
  {lignes_anomalies if lignes_anomalies else "<tr><td colspan='6'>Aucune anomalie</td></tr>"}
</table>

</body>
</html>"""

    path = "reports/etl_report.html"
    with open(path, "w", encoding="utf-8") as f:
        f.write(html)

    print(f"\n  Rapport HTML généré : {path}")