-- Vues KPI du modèle marketing d'Ondine.
-- Mêmes définitions que les mesures DAX : tous les ratios sont des
-- divisions de sommes, jamais des moyennes de ratios mensuels.

-- KPI par canal, toutes périodes confondues.
CREATE OR REPLACE VIEW vue_kpi_canal AS
SELECT
    c.canal,
    c.famille,
    SUM(f.impressions) AS impressions,
    SUM(f.clics) AS clics,
    SUM(f.leads) AS leads,
    SUM(f.conversions) AS conversions,
    SUM(f.nouveaux_clients) AS nouveaux_clients,
    SUM(f.depense) AS depense,
    SUM(f.revenu) AS revenu,
    SUM(f.clics)::NUMERIC / NULLIF(SUM(f.impressions), 0) AS ctr,
    SUM(f.depense) / NULLIF(SUM(f.clics), 0) AS cpc,
    SUM(f.conversions)::NUMERIC / NULLIF(SUM(f.clics), 0)
        AS taux_conversion_clic,
    SUM(f.depense) / NULLIF(SUM(f.leads), 0) AS cout_par_lead,
    SUM(f.depense) / NULLIF(SUM(f.nouveaux_clients), 0) AS cac,
    SUM(f.revenu) / NULLIF(SUM(f.depense), 0) AS roas,
    SUM(f.revenu) / NULLIF(SUM(f.conversions), 0)
        AS revenu_par_conversion,
    SUM(f.depense) / NULLIF(SUM(SUM(f.depense)) OVER (), 0)
        AS part_depense
FROM faits_campagnes f
JOIN dim_canal c ON c.canal_id = f.canal_id
GROUP BY c.canal, c.famille;

-- KPI par campagne, avec son canal et son objectif.
CREATE OR REPLACE VIEW vue_kpi_campagne AS
SELECT
    cp.campagne,
    c.canal,
    cp.objectif,
    cp.type_campagne,
    SUM(f.clics) AS clics,
    SUM(f.conversions) AS conversions,
    SUM(f.nouveaux_clients) AS nouveaux_clients,
    SUM(f.depense) AS depense,
    SUM(f.revenu) AS revenu,
    SUM(f.depense) / NULLIF(SUM(f.clics), 0) AS cpc,
    SUM(f.conversions)::NUMERIC / NULLIF(SUM(f.clics), 0)
        AS taux_conversion_clic,
    SUM(f.depense) / NULLIF(SUM(f.nouveaux_clients), 0) AS cac,
    SUM(f.revenu) / NULLIF(SUM(f.depense), 0) AS roas,
    SUM(f.revenu) / NULLIF(SUM(f.conversions), 0)
        AS revenu_par_conversion,
    SUM(f.nouveaux_clients)::NUMERIC / NULLIF(SUM(f.conversions), 0)
        AS part_nouveaux_clients
FROM faits_campagnes f
JOIN dim_campagne cp ON cp.campagne_id = f.campagne_id
JOIN dim_canal c ON c.canal_id = f.canal_id
GROUP BY cp.campagne, c.canal, cp.objectif, cp.type_campagne;

-- KPI par année, pour la comparaison N-1.
CREATE OR REPLACE VIEW vue_kpi_annee AS
SELECT
    m.annee,
    SUM(f.clics) AS clics,
    SUM(f.conversions) AS conversions,
    SUM(f.nouveaux_clients) AS nouveaux_clients,
    SUM(f.depense) AS depense,
    SUM(f.revenu) AS revenu,
    SUM(f.depense) / NULLIF(SUM(f.nouveaux_clients), 0) AS cac,
    SUM(f.revenu) / NULLIF(SUM(f.depense), 0) AS roas
FROM faits_campagnes f
JOIN dim_mois m ON m.mois_id = f.mois_id
GROUP BY m.annee;

-- KPI mensuels tous canaux, pour la saisonnalité.
CREATE OR REPLACE VIEW vue_kpi_mois AS
SELECT
    m.annee_mois,
    m.date_debut,
    SUM(f.impressions) AS impressions,
    SUM(f.clics) AS clics,
    SUM(f.leads) AS leads,
    SUM(f.conversions) AS conversions,
    SUM(f.nouveaux_clients) AS nouveaux_clients,
    SUM(f.depense) AS depense,
    SUM(f.revenu) AS revenu,
    SUM(f.revenu) / NULLIF(SUM(f.depense), 0) AS roas,
    SUM(f.depense) / NULLIF(SUM(f.nouveaux_clients), 0) AS cac
FROM faits_campagnes f
JOIN dim_mois m ON m.mois_id = f.mois_id
GROUP BY m.annee_mois, m.date_debut;

-- Suivi mensuel d'une campagne : sert à repérer une dégradation
-- (par exemple les bannières de prospection en 2025).
CREATE OR REPLACE VIEW vue_suivi_campagne_mois AS
SELECT
    cp.campagne,
    m.annee_mois,
    f.impressions,
    f.clics,
    f.conversions,
    f.depense,
    f.revenu,
    f.clics::NUMERIC / NULLIF(f.impressions, 0) AS ctr,
    f.depense / NULLIF(f.clics, 0) AS cpc,
    f.conversions::NUMERIC / NULLIF(f.clics, 0) AS taux_conversion_clic,
    f.revenu / NULLIF(f.depense, 0) AS roas,
    f.depense / NULLIF(f.nouveaux_clients, 0) AS cac
FROM faits_campagnes f
JOIN dim_campagne cp ON cp.campagne_id = f.campagne_id
JOIN dim_mois m ON m.mois_id = f.mois_id;
