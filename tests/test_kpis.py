"""Tests des KPI marketing, recalculés indépendamment depuis les CSV.

Les valeurs attendues viennent du script de validation ; les tests
les retrouvent par un calcul séparé et vérifient aussi les écarts
volontaires du jeu de données (display qui se dégrade, emailing très
rentable, saisonnalité de fin d'année...).
"""

import csv
import unittest
from collections import defaultdict
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "donnees"


def read_csv(filename):
    with (DATA_DIR / filename).open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def load_all():
    months = {int(row["MoisId"]): row for row in read_csv("DimMois.csv")}
    channels = {int(row["CanalId"]): row["Canal"]
                for row in read_csv("DimCanal.csv")}
    campaigns = {int(row["CampagneId"]): row["Campagne"]
                 for row in read_csv("DimCampagne.csv")}
    facts = read_csv("FaitsCampagnes.csv")
    for row in facts:
        for key in ("MoisId", "CampagneId", "CanalId", "Impressions",
                    "Clics", "Leads", "Conversions", "NouveauxClients"):
            row[key] = int(row[key])
        row["Depense"] = float(row["Depense"])
        row["Revenu"] = float(row["Revenu"])
        row["Annee"] = int(months[row["MoisId"]]["Annee"])
        row["MoisCalendaire"] = int(months[row["MoisId"]]["Mois"])
    return months, channels, campaigns, facts


def aggregate(rows):
    total = {key: sum(row[key] for row in rows)
             for key in ("Impressions", "Clics", "Leads", "Conversions",
                         "NouveauxClients", "Depense", "Revenu")}
    total["ctr"] = total["Clics"] / total["Impressions"]
    total["cpc"] = total["Depense"] / total["Clics"]
    total["taux_conversion_clic"] = total["Conversions"] / total["Clics"]
    total["cout_par_lead"] = total["Depense"] / total["Leads"]
    total["cac"] = total["Depense"] / total["NouveauxClients"]
    total["roas"] = total["Revenu"] / total["Depense"]
    total["revenu_par_conversion"] = total["Revenu"] / total["Conversions"]
    total["part_nouveaux"] = total["NouveauxClients"] / total["Conversions"]
    return total


class TestKpisGlobaux(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.months, cls.channels, cls.campaigns, cls.facts = load_all()
        cls.global_kpi = aggregate(cls.facts)

    def by_channel(self, name):
        channel_id = next(cid for cid, label in self.channels.items()
                          if label == name)
        return aggregate([row for row in self.facts
                          if row["CanalId"] == channel_id])

    def by_campaign(self, name, rows=None):
        campaign_id = next(cid for cid, label in self.campaigns.items()
                           if label == name)
        source = self.facts if rows is None else rows
        return aggregate([row for row in source
                          if row["CampagneId"] == campaign_id])

    def test_totaux_globaux(self):
        self.assertAlmostEqual(self.global_kpi["Depense"], 1708384, delta=2)
        self.assertAlmostEqual(self.global_kpi["Revenu"], 6650000, delta=2)
        self.assertEqual(self.global_kpi["Conversions"], 78526)
        self.assertEqual(self.global_kpi["NouveauxClients"], 39994)

    def test_ratios_globaux(self):
        self.assertAlmostEqual(self.global_kpi["roas"], 3.89, places=2)
        self.assertAlmostEqual(self.global_kpi["cac"], 42.72, places=2)
        self.assertAlmostEqual(self.global_kpi["ctr"], 0.0118, places=4)
        self.assertAlmostEqual(self.global_kpi["cpc"], 0.59, places=2)
        self.assertAlmostEqual(
            self.global_kpi["taux_conversion_clic"], 0.0271, places=4)
        self.assertAlmostEqual(self.global_kpi["cout_par_lead"], 3.17,
                               places=2)
        self.assertAlmostEqual(
            self.global_kpi["revenu_par_conversion"], 84.69, places=2)

    def test_somme_des_canaux_egale_total(self):
        by_channel = defaultdict(list)
        for row in self.facts:
            by_channel[row["CanalId"]].append(row)
        spend = sum(aggregate(rows)["Depense"]
                    for rows in by_channel.values())
        revenue = sum(aggregate(rows)["Revenu"]
                      for rows in by_channel.values())
        self.assertAlmostEqual(spend, self.global_kpi["Depense"], places=2)
        self.assertAlmostEqual(revenue, self.global_kpi["Revenu"], places=2)

    def test_2025_depense_croit_plus_vite_que_revenu(self):
        kpi_2024 = aggregate([row for row in self.facts
                              if row["Annee"] == 2024])
        kpi_2025 = aggregate([row for row in self.facts
                              if row["Annee"] == 2025])
        spend_growth = kpi_2025["Depense"] / kpi_2024["Depense"] - 1
        revenue_growth = kpi_2025["Revenu"] / kpi_2024["Revenu"] - 1
        self.assertAlmostEqual(spend_growth, 0.144, places=3)
        self.assertAlmostEqual(revenue_growth, 0.088, places=3)
        self.assertGreater(spend_growth, revenue_growth)
        self.assertLess(kpi_2025["roas"], kpi_2024["roas"])
        self.assertGreater(kpi_2025["cac"], kpi_2024["cac"])

    def test_emailing_canal_le_plus_rentable(self):
        email = self.by_channel("Emailing")
        self.assertGreater(email["roas"], 10)
        for name in self.channels.values():
            if name != "Emailing":
                self.assertGreater(email["roas"], self.by_channel(name)["roas"])
        # ... mais avec une petite part du budget.
        share = email["Depense"] / self.global_kpi["Depense"]
        self.assertLess(share, 0.06)

    def test_display_canal_le_moins_rentable(self):
        display = self.by_channel("Display programmatique")
        for name in self.channels.values():
            if name != "Display programmatique":
                self.assertLess(display["roas"],
                                self.by_channel(name)["roas"])
        self.assertGreater(display["cac"], 75)

    def test_degradation_bannieres_prospection(self):
        rows_2024 = [row for row in self.facts if row["Annee"] == 2024]
        rows_2025 = [row for row in self.facts if row["Annee"] == 2025]
        kpi_2024 = self.by_campaign("Bannières prospection", rows_2024)
        kpi_2025 = self.by_campaign("Bannières prospection", rows_2025)
        self.assertAlmostEqual(kpi_2024["roas"], 1.68, places=2)
        self.assertAlmostEqual(kpi_2025["roas"], 1.01, places=2)
        self.assertGreater(kpi_2025["cpc"], kpi_2024["cpc"] * 1.25)
        self.assertLess(kpi_2025["ctr"], kpi_2024["ctr"])
        self.assertGreater(kpi_2025["cac"], kpi_2024["cac"] * 1.5)
        # Le budget a pourtant augmenté.
        self.assertGreater(kpi_2025["Depense"], kpi_2024["Depense"])

    def test_bannieres_prospection_sous_1_en_fin_2025(self):
        last_quarter = [row for row in self.facts if row["MoisId"] >= 22]
        kpi = self.by_campaign("Bannières prospection", last_quarter)
        self.assertLess(kpi["roas"], 1)
        self.assertAlmostEqual(kpi["roas"], 0.72, places=2)
        self.assertGreater(kpi["cac"], 140)

    def test_marque_beaucoup_plus_rentable_que_generique(self):
        brand = self.by_campaign("Marque")
        generic = self.by_campaign("Générique maison")
        self.assertGreater(brand["roas"], generic["roas"] * 3)
        self.assertGreater(
            brand["taux_conversion_clic"],
            generic["taux_conversion_clic"] * 2,
        )
        # La générique recrute en revanche bien plus de nouveaux clients.
        self.assertGreater(generic["part_nouveaux"], brand["part_nouveaux"])

    def test_relance_panier_meilleur_roas_campagne(self):
        relance = self.by_campaign("Relance panier")
        for name in self.campaigns.values():
            if name != "Relance panier":
                self.assertGreater(relance["roas"],
                                   self.by_campaign(name)["roas"])
        # Petit volume : c'est un levier de fin d'entonnoir, pas
        # un canal d'acquisition.
        self.assertLess(relance["Depense"] / self.global_kpi["Depense"],
                        0.02)

    def test_codes_promo_panier_faible(self):
        promo = self.by_campaign("Codes promo")
        comparators = self.by_campaign("Comparateurs")
        self.assertLess(promo["revenu_par_conversion"], 70)
        self.assertGreater(comparators["revenu_par_conversion"], 85)
        self.assertLess(promo["part_nouveaux"],
                        comparators["part_nouveaux"])

    def test_prospection_sociale_role_acquisition(self):
        social = self.by_campaign("Prospection sociale")
        # ROAS faible, mais la quasi-totalité des conversions sont de
        # nouveaux clients : c'est son rôle dans le mix.
        self.assertLess(social["roas"], 2)
        self.assertGreater(social["part_nouveaux"], 0.80)

    def test_saisonnalite_fin_annee(self):
        december = aggregate([row for row in self.facts
                              if row["MoisCalendaire"] == 12])
        august = aggregate([row for row in self.facts
                            if row["MoisCalendaire"] == 8])
        self.assertGreater(december["Revenu"], august["Revenu"] * 2)
        self.assertGreater(december["roas"], august["roas"])
        # Le meilleur mois des deux années est un mois de décembre.
        by_month = defaultdict(list)
        for row in self.facts:
            by_month[row["MoisId"]].append(row)
        best_month = max(by_month,
                         key=lambda mid: aggregate(by_month[mid])["Revenu"])
        self.assertEqual(int(self.months[best_month]["Mois"]), 12)
        worst_month = min(by_month,
                          key=lambda mid: aggregate(by_month[mid])["Revenu"])
        self.assertEqual(int(self.months[worst_month]["Mois"]), 8)


if __name__ == "__main__":
    unittest.main()
