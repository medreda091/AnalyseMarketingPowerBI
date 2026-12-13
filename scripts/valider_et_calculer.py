"""Valide le modèle marketing d'Ondine et calcule ses KPI.

Contrôles effectués avant tout calcul :

- grain des faits : une ligne par mois et par campagne, sans doublon
  ni trou (24 mois x 10 campagnes = 240 lignes) ;
- intégrité référentielle : chaque clé des faits existe dans sa
  dimension, et le canal porté par les faits est bien celui de la
  campagne ;
- cohérence de l'entonnoir, ligne par ligne :
  impressions >= clics >= leads >= conversions >= nouveaux clients ;
- montants strictement positifs (dépense et revenu) et compteurs
  positifs.

Si un contrôle échoue, le script s'arrête avec le détail des erreurs
et un code de sortie non nul : on ne publie pas de KPI sur des
données incohérentes. Sinon, il affiche les indicateurs globaux, par
année, par canal et par campagne. Bibliothèque standard uniquement.
"""

import csv
import sys
from collections import defaultdict
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "donnees"

FUNNEL = ["Impressions", "Clics", "Leads", "Conversions", "NouveauxClients"]


def read_csv(filename):
    with (DATA_DIR / filename).open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def load_model():
    """Charge les quatre tables et convertit les types numériques."""
    months = read_csv("DimMois.csv")
    channels = read_csv("DimCanal.csv")
    campaigns = read_csv("DimCampagne.csv")
    facts = read_csv("FaitsCampagnes.csv")

    for row in months:
        for key in ("MoisId", "Annee", "Trimestre", "Mois"):
            row[key] = int(row[key])
    for row in channels:
        row["CanalId"] = int(row["CanalId"])
    for row in campaigns:
        row["CampagneId"] = int(row["CampagneId"])
        row["CanalId"] = int(row["CanalId"])
    for row in facts:
        for key in ("MoisId", "CampagneId", "CanalId", *FUNNEL):
            row[key] = int(row[key])
        row["Depense"] = float(row["Depense"])
        row["Revenu"] = float(row["Revenu"])

    return months, channels, campaigns, facts


def validate(months, channels, campaigns, facts):
    """Retourne la liste des erreurs trouvées (vide si tout va bien)."""
    errors = []

    month_ids = [row["MoisId"] for row in months]
    channel_ids = {row["CanalId"] for row in channels}
    campaign_channel = {row["CampagneId"]: row["CanalId"] for row in campaigns}

    if len(month_ids) != len(set(month_ids)):
        errors.append("DimMois : MoisId en double")
    if len(campaign_channel) != len(campaigns):
        errors.append("DimCampagne : CampagneId en double")
    for row in campaigns:
        if row["CanalId"] not in channel_ids:
            errors.append(
                f"DimCampagne {row['CampagneId']} : canal inconnu "
                f"{row['CanalId']}"
            )

    # Grain : exactement une ligne par mois et par campagne.
    seen = set()
    for row in facts:
        key = (row["MoisId"], row["CampagneId"])
        if key in seen:
            errors.append(f"FaitsCampagnes : doublon mois/campagne {key}")
        seen.add(key)
    expected = {
        (month_id, campaign_id)
        for month_id in month_ids
        for campaign_id in campaign_channel
    }
    if seen != expected:
        errors.append(
            f"FaitsCampagnes : grain incomplet, {len(seen)} lignes "
            f"pour {len(expected)} attendues"
        )

    for row in facts:
        label = f"mois {row['MoisId']}, campagne {row['CampagneId']}"
        if row["MoisId"] not in set(month_ids):
            errors.append(f"{label} : mois inconnu")
        if row["CampagneId"] not in campaign_channel:
            errors.append(f"{label} : campagne inconnue")
        elif campaign_channel[row["CampagneId"]] != row["CanalId"]:
            errors.append(
                f"{label} : canal {row['CanalId']} incohérent avec la "
                f"campagne (canal {campaign_channel[row['CampagneId']]})"
            )
        if row["CanalId"] not in channel_ids:
            errors.append(f"{label} : canal inconnu")

        # Entonnoir décroissant, étape par étape.
        for upper, lower in zip(FUNNEL, FUNNEL[1:]):
            if row[upper] < row[lower]:
                errors.append(
                    f"{label} : {upper} ({row[upper]}) < "
                    f"{lower} ({row[lower]})"
                )
        if any(row[key] <= 0 for key in FUNNEL):
            errors.append(f"{label} : compteur nul ou négatif")
        if row["Depense"] <= 0 or row["Revenu"] <= 0:
            errors.append(f"{label} : dépense ou revenu non positif")

    return errors


def totals(rows):
    """Sommes de l'entonnoir et des montants pour un ensemble de lignes."""
    result = {key: sum(row[key] for row in rows) for key in FUNNEL}
    result["Depense"] = sum(row["Depense"] for row in rows)
    result["Revenu"] = sum(row["Revenu"] for row in rows)
    return result


def kpis(rows):
    """KPI marketing d'un ensemble de lignes de faits."""
    total = totals(rows)
    return {
        **total,
        "ctr": total["Clics"] / total["Impressions"],
        "cpc": total["Depense"] / total["Clics"],
        "taux_lead": total["Leads"] / total["Clics"],
        "taux_conversion_clic": total["Conversions"] / total["Clics"],
        "cout_par_lead": total["Depense"] / total["Leads"],
        "cout_par_conversion": total["Depense"] / total["Conversions"],
        "cac": total["Depense"] / total["NouveauxClients"],
        "roas": total["Revenu"] / total["Depense"],
        "revenu_par_conversion": total["Revenu"] / total["Conversions"],
        "part_nouveaux": total["NouveauxClients"] / total["Conversions"],
    }


def fmt_eur(value):
    return f"{value:,.0f} €".replace(",", " ")


def fmt_int(value):
    return f"{value:,}".replace(",", " ")


def fmt_pct(value, digits=2):
    return f"{value * 100:.{digits}f} %".replace(".", ",")


def fmt_ratio(value, digits=2):
    return f"{value:.{digits}f}".replace(".", ",")


def group_by(rows, key_of):
    groups = defaultdict(list)
    for row in rows:
        groups[key_of(row)].append(row)
    return groups


def print_summary(months, channels, campaigns, facts):
    month_year = {row["MoisId"]: row["Annee"] for row in months}
    month_label = {row["MoisId"]: row["AnneeMois"] for row in months}
    channel_name = {row["CanalId"]: row["Canal"] for row in channels}
    campaign_name = {row["CampagneId"]: row["Campagne"] for row in campaigns}

    global_kpi = kpis(facts)
    print("=== Vue d'ensemble (janvier 2024 - décembre 2025) ===")
    print(f"Impressions      : {fmt_int(global_kpi['Impressions'])}")
    print(f"Clics            : {fmt_int(global_kpi['Clics'])}"
          f"  (CTR {fmt_pct(global_kpi['ctr'])},"
          f" CPC {fmt_ratio(global_kpi['cpc'])} €)")
    print(f"Leads            : {fmt_int(global_kpi['Leads'])}"
          f"  (taux de lead {fmt_pct(global_kpi['taux_lead'], 1)},"
          f" coût par lead {fmt_ratio(global_kpi['cout_par_lead'])} €)")
    print(f"Conversions      : {fmt_int(global_kpi['Conversions'])}"
          f"  (taux de conversion clic"
          f" {fmt_pct(global_kpi['taux_conversion_clic'])},"
          f" coût par conversion"
          f" {fmt_ratio(global_kpi['cout_par_conversion'])} €)")
    print(f"Nouveaux clients : {fmt_int(global_kpi['NouveauxClients'])}"
          f"  (CAC {fmt_ratio(global_kpi['cac'])} €)")
    print(f"Dépense          : {fmt_eur(global_kpi['Depense'])}")
    print(f"Revenu attribué  : {fmt_eur(global_kpi['Revenu'])}"
          f"  (ROAS {fmt_ratio(global_kpi['roas'])},"
          f" revenu par conversion"
          f" {fmt_ratio(global_kpi['revenu_par_conversion'])} €)")

    print("\n=== Par année ===")
    by_year = group_by(facts, lambda row: month_year[row["MoisId"]])
    year_kpi = {}
    for year in sorted(by_year):
        year_kpi[year] = kpis(by_year[year])
        kpi = year_kpi[year]
        print(
            f"{year} : dépense {fmt_eur(kpi['Depense'])}, "
            f"revenu {fmt_eur(kpi['Revenu'])}, "
            f"ROAS {fmt_ratio(kpi['roas'])}, "
            f"conversions {fmt_int(kpi['Conversions'])}, "
            f"nouveaux clients {fmt_int(kpi['NouveauxClients'])}, "
            f"CAC {fmt_ratio(kpi['cac'])} €, "
            f"CPC {fmt_ratio(kpi['cpc'])} €"
        )
    if 2024 in year_kpi and 2025 in year_kpi:
        for label, key in (("dépense", "Depense"), ("revenu", "Revenu"),
                           ("conversions", "Conversions"),
                           ("nouveaux clients", "NouveauxClients")):
            change = year_kpi[2025][key] / year_kpi[2024][key] - 1
            print(f"Évolution 2025/2024, {label} : {change * 100:+.1f} %"
                  .replace(".", ","))
        print(f"ROAS : {fmt_ratio(year_kpi[2024]['roas'])} en 2024, "
              f"{fmt_ratio(year_kpi[2025]['roas'])} en 2025 ; "
              f"CAC : {fmt_ratio(year_kpi[2024]['cac'])} € en 2024, "
              f"{fmt_ratio(year_kpi[2025]['cac'])} € en 2025")

    print("\n=== Par canal (2024-2025) ===")
    by_channel = group_by(facts, lambda row: row["CanalId"])
    for channel_id in sorted(by_channel,
                             key=lambda cid: -totals(by_channel[cid])["Depense"]):
        kpi = kpis(by_channel[channel_id])
        share = kpi["Depense"] / global_kpi["Depense"]
        print(
            f"{channel_name[channel_id]:<26} dépense {fmt_eur(kpi['Depense'])}"
            f" ({fmt_pct(share, 1)} du budget), "
            f"revenu {fmt_eur(kpi['Revenu'])}, "
            f"ROAS {fmt_ratio(kpi['roas'])}, "
            f"CAC {fmt_ratio(kpi['cac'])} €, "
            f"CTR {fmt_pct(kpi['ctr'])}, "
            f"conv. clic {fmt_pct(kpi['taux_conversion_clic'])}"
        )

    print("\n=== Par canal et par année (ROAS, CAC) ===")
    for channel_id in sorted(by_channel):
        cells = []
        for year in (2024, 2025):
            rows = [row for row in by_channel[channel_id]
                    if month_year[row["MoisId"]] == year]
            kpi = kpis(rows)
            cells.append(
                f"{year} : ROAS {fmt_ratio(kpi['roas'])}, "
                f"CAC {fmt_ratio(kpi['cac'])} €, "
                f"dépense {fmt_eur(kpi['Depense'])}"
            )
        print(f"{channel_name[channel_id]:<26} " + " | ".join(cells))

    print("\n=== Par campagne (2024-2025, triées par ROAS) ===")
    by_campaign = group_by(facts, lambda row: row["CampagneId"])
    campaign_kpi = {cid: kpis(rows) for cid, rows in by_campaign.items()}
    for campaign_id in sorted(campaign_kpi,
                              key=lambda cid: -campaign_kpi[cid]["roas"]):
        kpi = campaign_kpi[campaign_id]
        print(
            f"{campaign_name[campaign_id]:<24} dépense {fmt_eur(kpi['Depense'])}, "
            f"revenu {fmt_eur(kpi['Revenu'])}, "
            f"ROAS {fmt_ratio(kpi['roas'])}, "
            f"CAC {fmt_ratio(kpi['cac'])} €, "
            f"CPC {fmt_ratio(kpi['cpc'])} €, "
            f"conv. clic {fmt_pct(kpi['taux_conversion_clic'])}, "
            f"panier {fmt_ratio(kpi['revenu_par_conversion'])} €, "
            f"nouveaux {fmt_pct(kpi['part_nouveaux'], 0)}"
        )

    print("\n=== Saisonnalité (revenu par mois, tous canaux) ===")
    by_month = group_by(facts, lambda row: row["MoisId"])
    month_kpi = {mid: kpis(rows) for mid, rows in by_month.items()}
    best = max(month_kpi, key=lambda mid: month_kpi[mid]["Revenu"])
    worst = min(month_kpi, key=lambda mid: month_kpi[mid]["Revenu"])
    print(f"Meilleur mois : {month_label[best]}, "
          f"revenu {fmt_eur(month_kpi[best]['Revenu'])}, "
          f"dépense {fmt_eur(month_kpi[best]['Depense'])}, "
          f"ROAS {fmt_ratio(month_kpi[best]['roas'])}")
    print(f"Mois le plus faible : {month_label[worst]}, "
          f"revenu {fmt_eur(month_kpi[worst]['Revenu'])}, "
          f"dépense {fmt_eur(month_kpi[worst]['Depense'])}, "
          f"ROAS {fmt_ratio(month_kpi[worst]['roas'])}")
    for calendar_month, label in ((8, "août"), (11, "novembre"),
                                  (12, "décembre")):
        rows = [row for row in facts
                if next(m for m in months
                        if m["MoisId"] == row["MoisId"])["Mois"]
                == calendar_month]
        kpi = kpis(rows)
        print(f"Mois de {label} (2024+2025) : revenu {fmt_eur(kpi['Revenu'])}, "
              f"dépense {fmt_eur(kpi['Depense'])}, "
              f"ROAS {fmt_ratio(kpi['roas'])}")

    print("\n=== Focus display programmatique, prospection ===")
    display_id = next(
        row["CampagneId"] for row in campaigns
        if row["Campagne"] == "Bannières prospection"
    )
    display_rows = by_campaign[display_id]
    for year in (2024, 2025):
        rows = [row for row in display_rows
                if month_year[row["MoisId"]] == year]
        kpi = kpis(rows)
        print(
            f"{year} : dépense {fmt_eur(kpi['Depense'])}, "
            f"revenu {fmt_eur(kpi['Revenu'])}, "
            f"ROAS {fmt_ratio(kpi['roas'])}, "
            f"CPC {fmt_ratio(kpi['cpc'])} €, "
            f"CTR {fmt_pct(kpi['ctr'], 3)}, "
            f"conv. clic {fmt_pct(kpi['taux_conversion_clic'])}, "
            f"CAC {fmt_ratio(kpi['cac'])} €"
        )
    # Dernier trimestre 2025 : le point bas de la dégradation.
    last_quarter = [row for row in display_rows if row["MoisId"] >= 22]
    kpi = kpis(last_quarter)
    print(
        f"T4 2025 : dépense {fmt_eur(kpi['Depense'])}, "
        f"revenu {fmt_eur(kpi['Revenu'])}, "
        f"ROAS {fmt_ratio(kpi['roas'])}, "
        f"CPC {fmt_ratio(kpi['cpc'])} €, "
        f"CAC {fmt_ratio(kpi['cac'])} €"
    )


def main():
    months, channels, campaigns, facts = load_model()
    errors = validate(months, channels, campaigns, facts)
    if errors:
        print(f"Validation échouée : {len(errors)} erreur(s)", file=sys.stderr)
        for error in errors[:20]:
            print(f"- {error}", file=sys.stderr)
        return 1
    print(
        f"Validation OK : {len(facts)} lignes de faits, "
        f"{len(months)} mois, {len(channels)} canaux, "
        f"{len(campaigns)} campagnes, entonnoir cohérent.\n"
    )
    print_summary(months, channels, campaigns, facts)
    return 0


if __name__ == "__main__":
    sys.exit(main())
