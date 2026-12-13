"""Génère les données marketing d'Ondine, de façon déterministe.

Modèle en étoile pour le pilotage des campagnes d'une boutique en
ligne fictive (articles pour la maison) :

- ``FaitsCampagnes`` au grain « un mois, une campagne » : impressions,
  clics, leads, conversions, nouveaux clients, dépense et revenu
  attribué. Le canal est porté par la campagne, mais ``CanalId`` est
  aussi présent dans les faits pour filtrer directement par canal
  dans Power BI ; la cohérence campagne -> canal est contrôlée par
  le script de validation.
- Trois dimensions : ``DimMois`` (24 mois, 2024 et 2025),
  ``DimCanal`` (5 canaux regroupés en familles) et ``DimCampagne``
  (10 campagnes, avec objectif et type).

L'entonnoir est construit de haut en bas à partir de la dépense : le
coût par clic donne les clics, le taux de clic (CTR) donne les
impressions, puis chaque étape applique son taux de passage
(clic -> lead -> conversion -> nouveau client). Un « lead » est une
visite qualifiée (ajout au panier ou inscription) et une
« conversion » un achat. L'attribution est au dernier clic, de façon
simplifiée : tout le revenu d'un achat est rattaché à la campagne
qui a produit le clic.

Les données sont fictives, avec une saisonnalité marquée (creux
d'août, rentrée de septembre, pic de novembre-décembre, soldes de
janvier) et quelques écarts volontaires à interpréter :

- le display programmatique en prospection se dégrade tout au long
  de 2025 : coût par clic en hausse, taux de clic et taux de
  conversion en baisse, alors que le budget continue d'augmenter ;
- l'emailing est le canal le plus rentable (coût quasi fixe,
  audience déjà acquise), mais son volume reste limité ;
- la recherche payante sur la marque convertit très bien, la
  générique beaucoup moins, à coût par clic plus élevé ;
- les codes promo en affiliation vendent, mais avec un panier
  moyen faible et peu de nouveaux clients.

La graine fixe garantit que deux exécutions produisent les mêmes
CSV. Bibliothèque standard uniquement.
"""

import csv
import random
from datetime import date
from pathlib import Path

# Graine fixe : la génération est reproductible à l'identique.
SEED = 20261213

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "donnees"

MONTH_NAMES = [
    "janvier", "février", "mars", "avril", "mai", "juin",
    "juillet", "août", "septembre", "octobre", "novembre", "décembre",
]

# Saisonnalité du budget et de l'activité, par mois calendaire :
# creux d'été, rentrée, puis pic des fêtes de fin d'année.
SEASONALITY = {
    1: 0.92, 2: 0.90, 3: 1.00, 4: 1.02, 5: 1.05, 6: 1.03,
    7: 0.88, 8: 0.80, 9: 1.08, 10: 1.12, 11: 1.35, 12: 1.45,
}

# Effet des soldes sur le taux de conversion (janvier, juillet) et
# effet des fêtes sur le panier moyen (novembre, décembre).
CONVERSION_SEASON = {1: 1.15, 7: 1.10, 11: 1.08, 12: 1.10}
BASKET_SEASON = {1: 0.95, 8: 0.97, 11: 1.06, 12: 1.08}

CHANNELS = [
    # (id, canal, famille)
    (1, "Recherche payante", "Média payant"),
    (2, "Réseaux sociaux", "Média payant"),
    (3, "Emailing", "Canal propriétaire"),
    (4, "Affiliation", "Partenaires"),
    (5, "Display programmatique", "Média payant"),
]

# Paramètres de référence 2024 de chaque campagne. La dépense
# mensuelle de base est répartie selon la saisonnalité ; le reste de
# l'entonnoir en découle (voir l'en-tête du fichier).
# - monthly_spend : dépense mensuelle de base, en euros
# - cpc : coût par clic de référence, en euros (pour l'emailing et
#   l'affiliation, c'est un coût effectif : outil, production et
#   commissions rapportés aux clics)
# - ctr : clics / impressions
# - lead_rate : leads / clics
# - conversion_rate : conversions / leads
# - new_customer_share : nouveaux clients / conversions
# - average_basket : revenu moyen par conversion, en euros
# - spend_growth_2025 : évolution du budget en 2025 (1 = stable)
CAMPAIGNS = [
    # id, campagne, canal, objectif, type, paramètres
    (1, "Marque", 1, "Acquisition", "Recherche de marque",
     dict(monthly_spend=6000, cpc=0.60, ctr=0.12, lead_rate=0.30,
          conversion_rate=0.17, new_customer_share=0.45,
          average_basket=95, spend_growth_2025=1.08)),
    (2, "Générique maison", 1, "Acquisition", "Recherche générique",
     dict(monthly_spend=14000, cpc=0.70, ctr=0.045, lead_rate=0.20,
          conversion_rate=0.10, new_customer_share=0.78,
          average_basket=85, spend_growth_2025=1.08)),
    (3, "Prospection sociale", 2, "Acquisition", "Prospection",
     dict(monthly_spend=11000, cpc=0.55, ctr=0.012, lead_rate=0.12,
          conversion_rate=0.10, new_customer_share=0.85,
          average_basket=80, spend_growth_2025=1.25)),
    (4, "Retargeting social", 2, "Retargeting", "Retargeting",
     dict(monthly_spend=5000, cpc=0.80, ctr=0.025, lead_rate=0.25,
          conversion_rate=0.16, new_customer_share=0.30,
          average_basket=90, spend_growth_2025=1.25)),
    (5, "Newsletter", 3, "Fidélisation", "Newsletter",
     dict(monthly_spend=2500, cpc=0.55, ctr=0.025, lead_rate=0.30,
          conversion_rate=0.25, new_customer_share=0.25,
          average_basket=85, spend_growth_2025=1.05)),
    (6, "Relance panier", 3, "Retargeting", "Relance panier",
     dict(monthly_spend=700, cpc=0.45, ctr=0.11, lead_rate=0.40,
          conversion_rate=0.20, new_customer_share=0.20,
          average_basket=78, spend_growth_2025=1.05)),
    (7, "Comparateurs", 4, "Acquisition", "Comparateurs de prix",
     dict(monthly_spend=7000, cpc=0.65, ctr=0.06, lead_rate=0.22,
          conversion_rate=0.14, new_customer_share=0.70,
          average_basket=88, spend_growth_2025=1.10)),
    (8, "Codes promo", 4, "Acquisition", "Codes promo",
     dict(monthly_spend=4500, cpc=0.50, ctr=0.08, lead_rate=0.25,
          conversion_rate=0.16, new_customer_share=0.35,
          average_basket=62, spend_growth_2025=1.10)),
    (9, "Bannières prospection", 5, "Notoriété", "Prospection",
     dict(monthly_spend=9000, cpc=0.40, ctr=0.004, lead_rate=0.08,
          conversion_rate=0.10, new_customer_share=0.80,
          average_basket=80, spend_growth_2025=1.15)),
    (10, "Bannières retargeting", 5, "Retargeting", "Retargeting",
     dict(monthly_spend=4000, cpc=0.65, ctr=0.010, lead_rate=0.18,
          conversion_rate=0.14, new_customer_share=0.28,
          average_basket=88, spend_growth_2025=1.15)),
]

# Campagne dont la performance se dégrade en 2025 (voir en-tête).
DEGRADING_CAMPAIGN_ID = 9


def month_rows():
    """Les 24 mois de 2024-2025, id de 1 à 24 dans l'ordre."""
    rows = []
    month_id = 0
    for year in (2024, 2025):
        for month in range(1, 13):
            month_id += 1
            rows.append({
                "MoisId": month_id,
                "DateDebut": date(year, month, 1).isoformat(),
                "Annee": year,
                "Trimestre": (month - 1) // 3 + 1,
                "Mois": month,
                "NomMois": MONTH_NAMES[month - 1],
                "AnneeMois": f"{year}-{month:02d}",
            })
    return rows


def channel_rows():
    return [
        {"CanalId": channel_id, "Canal": name, "Famille": family}
        for channel_id, name, family in CHANNELS
    ]


def campaign_rows():
    return [
        {
            "CampagneId": campaign_id,
            "Campagne": name,
            "CanalId": channel_id,
            "Objectif": objective,
            "TypeCampagne": campaign_type,
        }
        for campaign_id, name, channel_id, objective, campaign_type, _ in CAMPAIGNS
    ]


def degradation_factors(year, month):
    """Facteurs de dégradation du display prospection en 2025.

    Le coût par clic monte chaque mois, le taux de clic et le taux
    de conversion baissent : à budget égal, la campagne rapporte de
    moins en moins. En 2024, aucun effet.
    """
    if year != 2025:
        return 1.0, 1.0, 1.0
    step = month - 1  # 0 en janvier 2025, 11 en décembre 2025
    cpc_factor = 1 + 0.06 * step
    ctr_factor = 1 - 0.03 * step
    conversion_factor = 1 - 0.035 * step
    return cpc_factor, ctr_factor, conversion_factor


def fact_rows(rng):
    rows = []
    for month in month_rows():
        year, calendar_month = month["Annee"], month["Mois"]
        season = SEASONALITY[calendar_month]
        for campaign_id, _name, channel_id, _obj, _type, params in CAMPAIGNS:
            growth = params["spend_growth_2025"] if year == 2025 else 1.0
            spend = (
                params["monthly_spend"] * season * growth
                * rng.uniform(0.94, 1.06)
            )

            cpc = params["cpc"] * rng.uniform(0.95, 1.05)
            ctr = params["ctr"] * rng.uniform(0.92, 1.08)
            lead_rate = params["lead_rate"] * rng.uniform(0.94, 1.06)
            conversion_rate = (
                params["conversion_rate"]
                * CONVERSION_SEASON.get(calendar_month, 1.0)
                * rng.uniform(0.94, 1.06)
            )
            basket = (
                params["average_basket"]
                * BASKET_SEASON.get(calendar_month, 1.0)
                * rng.uniform(0.97, 1.03)
            )

            if campaign_id == DEGRADING_CAMPAIGN_ID:
                cpc_factor, ctr_factor, conversion_factor = (
                    degradation_factors(year, calendar_month)
                )
                cpc *= cpc_factor
                ctr *= ctr_factor
                conversion_rate *= conversion_factor

            # Entonnoir, de la dépense vers les nouveaux clients.
            clicks = max(1, round(spend / cpc))
            impressions = max(clicks, round(clicks / ctr))
            leads = min(clicks, round(clicks * lead_rate))
            conversions = min(leads, round(leads * conversion_rate))
            new_customers = min(
                conversions,
                round(conversions * params["new_customer_share"]
                      * rng.uniform(0.95, 1.05)),
            )
            revenue = conversions * basket

            rows.append({
                "MoisId": month["MoisId"],
                "CampagneId": campaign_id,
                "CanalId": channel_id,
                "Impressions": impressions,
                "Clics": clicks,
                "Leads": leads,
                "Conversions": conversions,
                "NouveauxClients": new_customers,
                "Depense": f"{spend:.2f}",
                "Revenu": f"{revenue:.2f}",
            })
    return rows


def write_csv(filename, rows, fieldnames):
    path = DATA_DIR / filename
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    print(f"{filename} : {len(rows)} lignes")


def main():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    rng = random.Random(SEED)

    write_csv(
        "DimMois.csv", month_rows(),
        ["MoisId", "DateDebut", "Annee", "Trimestre", "Mois",
         "NomMois", "AnneeMois"],
    )
    write_csv(
        "DimCanal.csv", channel_rows(),
        ["CanalId", "Canal", "Famille"],
    )
    write_csv(
        "DimCampagne.csv", campaign_rows(),
        ["CampagneId", "Campagne", "CanalId", "Objectif", "TypeCampagne"],
    )
    write_csv(
        "FaitsCampagnes.csv", fact_rows(rng),
        ["MoisId", "CampagneId", "CanalId", "Impressions", "Clics",
         "Leads", "Conversions", "NouveauxClients", "Depense", "Revenu"],
    )


if __name__ == "__main__":
    main()
