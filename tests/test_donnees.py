"""Tests d'intégrité du modèle marketing : grain, clés, entonnoir.

Les CSV sont relus directement, sans passer par les scripts du
projet, pour contrôler les données livrées telles quelles.
"""

import csv
import importlib.util
import unittest
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "donnees"

FUNNEL = ["Impressions", "Clics", "Leads", "Conversions", "NouveauxClients"]


def read_csv(filename):
    with (DATA_DIR / filename).open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def load_facts():
    facts = read_csv("FaitsCampagnes.csv")
    for row in facts:
        for key in ("MoisId", "CampagneId", "CanalId", *FUNNEL):
            row[key] = int(row[key])
        row["Depense"] = float(row["Depense"])
        row["Revenu"] = float(row["Revenu"])
    return facts


class TestDimensions(unittest.TestCase):
    def test_dim_mois_24_mois_continus(self):
        months = read_csv("DimMois.csv")
        self.assertEqual(len(months), 24)
        self.assertEqual([int(row["MoisId"]) for row in months],
                         list(range(1, 25)))
        self.assertEqual(months[0]["AnneeMois"], "2024-01")
        self.assertEqual(months[-1]["AnneeMois"], "2025-12")
        years = {int(row["Annee"]) for row in months}
        self.assertEqual(years, {2024, 2025})

    def test_dim_canal_et_campagne(self):
        channels = read_csv("DimCanal.csv")
        campaigns = read_csv("DimCampagne.csv")
        self.assertEqual(len(channels), 5)
        self.assertEqual(len(campaigns), 10)
        channel_ids = {int(row["CanalId"]) for row in channels}
        for row in campaigns:
            self.assertIn(int(row["CanalId"]), channel_ids)
            self.assertTrue(row["Objectif"])
            self.assertTrue(row["TypeCampagne"])
        # Chaque canal porte exactement deux campagnes.
        counts = {}
        for row in campaigns:
            counts[int(row["CanalId"])] = counts.get(int(row["CanalId"]), 0) + 1
        self.assertEqual(set(counts.values()), {2})


class TestFaits(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.facts = load_facts()
        cls.campaigns = {
            int(row["CampagneId"]): int(row["CanalId"])
            for row in read_csv("DimCampagne.csv")
        }

    def test_grain_complet_sans_doublon(self):
        keys = [(row["MoisId"], row["CampagneId"]) for row in self.facts]
        self.assertEqual(len(keys), 240)
        self.assertEqual(len(set(keys)), 240)
        expected = {(month, campaign)
                    for month in range(1, 25)
                    for campaign in self.campaigns}
        self.assertEqual(set(keys), expected)

    def test_integrite_referentielle(self):
        month_ids = {int(row["MoisId"]) for row in read_csv("DimMois.csv")}
        channel_ids = {int(row["CanalId"]) for row in read_csv("DimCanal.csv")}
        for row in self.facts:
            self.assertIn(row["MoisId"], month_ids)
            self.assertIn(row["CampagneId"], self.campaigns)
            self.assertIn(row["CanalId"], channel_ids)

    def test_canal_coherent_avec_la_campagne(self):
        for row in self.facts:
            self.assertEqual(row["CanalId"],
                             self.campaigns[row["CampagneId"]])

    def test_entonnoir_decroissant_partout(self):
        for row in self.facts:
            values = [row[key] for key in FUNNEL]
            self.assertEqual(values, sorted(values, reverse=True),
                             f"entonnoir incohérent : {row}")

    def test_compteurs_et_montants_positifs(self):
        for row in self.facts:
            for key in FUNNEL:
                self.assertGreater(row[key], 0)
            self.assertGreater(row["Depense"], 0)
            self.assertGreater(row["Revenu"], 0)

    def test_chaque_campagne_presente_chaque_annee(self):
        for campaign_id in self.campaigns:
            months = {row["MoisId"] for row in self.facts
                      if row["CampagneId"] == campaign_id}
            self.assertEqual(len(months), 24)


class TestDeterminisme(unittest.TestCase):
    def test_regeneration_identique(self):
        # Le générateur, relancé avec sa graine fixe, doit reproduire
        # exactement les lignes des CSV versionnés.
        spec = importlib.util.spec_from_file_location(
            "generer_donnees", BASE_DIR / "scripts" / "generer_donnees.py"
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        import random

        generated = module.fact_rows(random.Random(module.SEED))
        delivered = read_csv("FaitsCampagnes.csv")
        self.assertEqual(len(generated), len(delivered))
        for generated_row, delivered_row in zip(generated, delivered):
            for key, value in generated_row.items():
                self.assertEqual(str(value), delivered_row[key])


if __name__ == "__main__":
    unittest.main()
