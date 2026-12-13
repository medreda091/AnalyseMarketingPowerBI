"""Génère l'aperçu visuel des indicateurs marketing d'Ondine.

Quatre graphiques à partir des mêmes CSV que le modèle Power BI :
dépense et revenu mensuels, ROAS par canal, dégradation des
bannières de prospection en 2025 et entonnoir global.

C'est un aperçu produit en Python avec matplotlib, pour illustrer
les résultats dans le README : ce n'est pas une capture Power BI.
Le rapport Power BI se construit dans Power BI Desktop avec les
assets du dossier ``powerbi/``.
"""

import csv
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "donnees"
OUTPUT = BASE_DIR / "apercu" / "apercu_indicateurs.png"

TEAL = "#0f766e"
TEAL_LIGHT = "#5fb3ab"
ORANGE = "#d97706"
RED = "#b91c1c"
GREY = "#6b7280"


def read_csv(filename):
    with (DATA_DIR / filename).open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def load():
    months = read_csv("DimMois.csv")
    channels = {int(row["CanalId"]): row["Canal"]
                for row in read_csv("DimCanal.csv")}
    campaigns = {int(row["CampagneId"]): row["Campagne"]
                 for row in read_csv("DimCampagne.csv")}
    facts = read_csv("FaitsCampagnes.csv")
    for row in facts:
        row["MoisId"] = int(row["MoisId"])
        row["CanalId"] = int(row["CanalId"])
        row["CampagneId"] = int(row["CampagneId"])
        for key in ("Impressions", "Clics", "Leads", "Conversions",
                    "NouveauxClients"):
            row[key] = int(row[key])
        row["Depense"] = float(row["Depense"])
        row["Revenu"] = float(row["Revenu"])
    labels = [row["AnneeMois"] for row in months]
    return labels, channels, campaigns, facts


def euros(value, _position=None):
    if abs(value) >= 1000:
        return f"{value / 1000:.0f} k€"
    return f"{value:.0f} €"


def main():
    labels, channels, campaigns, facts = load()
    month_ids = sorted({row["MoisId"] for row in facts})
    x = range(len(month_ids))

    spend_by_month = defaultdict(float)
    revenue_by_month = defaultdict(float)
    for row in facts:
        spend_by_month[row["MoisId"]] += row["Depense"]
        revenue_by_month[row["MoisId"]] += row["Revenu"]

    fig, axes = plt.subplots(2, 2, figsize=(13, 8))
    fig.suptitle(
        "Ondine — pilotage des campagnes marketing (2024-2025)",
        fontsize=15, fontweight="bold",
    )

    # 1. Dépense et revenu mensuels : la saisonnalité saute aux yeux.
    ax = axes[0][0]
    ax.bar(x, [spend_by_month[m] for m in month_ids],
           color=TEAL_LIGHT, label="Dépense")
    ax.plot(x, [revenue_by_month[m] for m in month_ids],
            color=TEAL, marker="o", markersize=3, label="Revenu attribué")
    ax.set_title("Dépense et revenu par mois")
    ax.yaxis.set_major_formatter(FuncFormatter(euros))
    ax.set_xticks(list(x)[::3])
    ax.set_xticklabels([labels[i] for i in list(x)[::3]], rotation=45,
                       ha="right", fontsize=8)
    ax.legend(fontsize=8)
    ax.grid(axis="y", alpha=0.3)

    # 2. ROAS par canal, trié : l'emailing écrase le classement.
    ax = axes[0][1]
    spend_by_channel = defaultdict(float)
    revenue_by_channel = defaultdict(float)
    for row in facts:
        spend_by_channel[row["CanalId"]] += row["Depense"]
        revenue_by_channel[row["CanalId"]] += row["Revenu"]
    roas_by_channel = sorted(
        ((channels[cid], revenue_by_channel[cid] / spend_by_channel[cid])
         for cid in channels),
        key=lambda item: item[1],
    )
    colors = [RED if value < 2.5 else TEAL if value > 5 else TEAL_LIGHT
              for _name, value in roas_by_channel]
    ax.barh([name for name, _value in roas_by_channel],
            [value for _name, value in roas_by_channel], color=colors)
    ax.axvline(1, color=RED, linestyle="--", linewidth=1)
    ax.set_title("ROAS par canal (2024-2025)")
    ax.set_xlabel("Euros de revenu par euro dépensé")
    for index, (_name, value) in enumerate(roas_by_channel):
        ax.text(value + 0.15, index, f"{value:.2f}".replace(".", ","),
                va="center", fontsize=9)
    ax.set_xlim(0, max(value for _name, value in roas_by_channel) * 1.18)
    ax.grid(axis="x", alpha=0.3)

    # 3. Dégradation des bannières de prospection : le ROAS mensuel
    # passe sous 1 fin 2025, contrairement au ROAS global.
    ax = axes[1][0]
    display_id = next(cid for cid, name in campaigns.items()
                      if name == "Bannières prospection")
    display_rows = {row["MoisId"]: row for row in facts
                    if row["CampagneId"] == display_id}
    ax.plot(x, [display_rows[m]["Revenu"] / display_rows[m]["Depense"]
                for m in month_ids],
            color=RED, marker="o", markersize=3,
            label="Bannières prospection")
    ax.plot(x, [revenue_by_month[m] / spend_by_month[m]
                for m in month_ids],
            color=TEAL, marker="o", markersize=3, label="Tous canaux")
    ax.axhline(1, color=GREY, linestyle="--", linewidth=1)
    ax.annotate("ROAS = 1 : la campagne coûte\nplus qu'elle ne rapporte",
                xy=(12.5, 0.62), fontsize=8, color=GREY)
    ax.set_title("ROAS mensuel : le display prospection décroche en 2025")
    ax.set_xticks(list(x)[::3])
    ax.set_xticklabels([labels[i] for i in list(x)[::3]], rotation=45,
                       ha="right", fontsize=8)
    ax.legend(fontsize=8)
    ax.grid(axis="y", alpha=0.3)

    # 4. Entonnoir global, des clics aux nouveaux clients
    # (les impressions, 245 millions, écraseraient l'échelle).
    ax = axes[1][1]
    steps = [("Clics", "Clics"), ("Leads", "Leads"),
             ("Conversions", "Conversions"),
             ("Nouveaux clients", "NouveauxClients")]
    values = [sum(row[key] for row in facts) for _label, key in steps]
    ax.barh([label for label, _key in steps][::-1], values[::-1],
            color=[ORANGE, TEAL_LIGHT, TEAL, TEAL][::-1])
    ax.set_title("Entonnoir global 2024-2025 (des clics aux nouveaux clients)")
    for index, value in enumerate(values[::-1]):
        ax.text(value * 1.02, index,
                f"{value:,}".replace(",", " "), va="center", fontsize=9)
    ax.set_xlim(0, max(values) * 1.25)
    ax.xaxis.set_major_formatter(FuncFormatter(
        lambda value, _position: (
            f"{value / 1e6:.1f} M".replace(".", ",") if value else "0"
        )
    ))
    ax.grid(axis="x", alpha=0.3)

    fig.text(
        0.01, 0.01,
        "Données fictives. Aperçu généré en Python (matplotlib) à partir "
        "des CSV du projet — ce n'est pas une capture Power BI.",
        fontsize=8, color=GREY,
    )
    fig.tight_layout(rect=(0, 0.03, 1, 0.96))
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUTPUT, dpi=150)
    print(f"Aperçu écrit : {OUTPUT.relative_to(BASE_DIR)}")


if __name__ == "__main__":
    main()
