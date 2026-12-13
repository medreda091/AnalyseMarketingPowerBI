-- Schéma PostgreSQL du modèle marketing d'Ondine.
-- Même modèle en étoile que la version Power BI : une table de faits
-- au grain « un mois, une campagne » et trois dimensions.
-- Les contraintes reprennent les contrôles du script de validation :
-- entonnoir décroissant et montants strictement positifs.

CREATE TABLE dim_mois (
    mois_id     INTEGER PRIMARY KEY,
    date_debut  DATE NOT NULL UNIQUE,
    annee       INTEGER NOT NULL CHECK (annee BETWEEN 2000 AND 2100),
    trimestre   INTEGER NOT NULL CHECK (trimestre BETWEEN 1 AND 4),
    mois        INTEGER NOT NULL CHECK (mois BETWEEN 1 AND 12),
    nom_mois    TEXT NOT NULL,
    annee_mois  TEXT NOT NULL UNIQUE
);

CREATE TABLE dim_canal (
    canal_id    INTEGER PRIMARY KEY,
    canal       TEXT NOT NULL UNIQUE,
    famille     TEXT NOT NULL
);

CREATE TABLE dim_campagne (
    campagne_id   INTEGER PRIMARY KEY,
    campagne      TEXT NOT NULL UNIQUE,
    canal_id      INTEGER NOT NULL REFERENCES dim_canal (canal_id),
    objectif      TEXT NOT NULL,
    type_campagne TEXT NOT NULL
);

CREATE TABLE faits_campagnes (
    mois_id           INTEGER NOT NULL REFERENCES dim_mois (mois_id),
    campagne_id       INTEGER NOT NULL REFERENCES dim_campagne (campagne_id),
    canal_id          INTEGER NOT NULL REFERENCES dim_canal (canal_id),
    impressions       BIGINT NOT NULL CHECK (impressions > 0),
    clics             BIGINT NOT NULL CHECK (clics > 0),
    leads             BIGINT NOT NULL CHECK (leads > 0),
    conversions       BIGINT NOT NULL CHECK (conversions > 0),
    nouveaux_clients  BIGINT NOT NULL CHECK (nouveaux_clients > 0),
    depense           NUMERIC(12, 2) NOT NULL CHECK (depense > 0),
    revenu            NUMERIC(12, 2) NOT NULL CHECK (revenu > 0),
    -- Grain : une seule ligne par mois et par campagne.
    PRIMARY KEY (mois_id, campagne_id),
    -- Cohérence de l'entonnoir, étape par étape.
    CHECK (impressions >= clics),
    CHECK (clics >= leads),
    CHECK (leads >= conversions),
    CHECK (conversions >= nouveaux_clients)
);

-- Le canal porté par les faits doit être celui de la campagne :
-- contrôle impossible en simple clé étrangère, donc déclencheur.
CREATE OR REPLACE FUNCTION verifier_canal_campagne()
RETURNS TRIGGER AS $$
BEGIN
    IF NEW.canal_id <> (SELECT canal_id FROM dim_campagne
                        WHERE campagne_id = NEW.campagne_id) THEN
        RAISE EXCEPTION 'canal % incohérent avec la campagne %',
            NEW.canal_id, NEW.campagne_id;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_verifier_canal_campagne
    BEFORE INSERT OR UPDATE ON faits_campagnes
    FOR EACH ROW EXECUTE FUNCTION verifier_canal_campagne();

-- Chargement des CSV (adapter le chemin du dossier donnees/) :
-- \copy dim_mois FROM 'donnees/DimMois.csv' WITH (FORMAT csv, HEADER true)
-- \copy dim_canal FROM 'donnees/DimCanal.csv' WITH (FORMAT csv, HEADER true)
-- \copy dim_campagne FROM 'donnees/DimCampagne.csv' WITH (FORMAT csv, HEADER true)
-- \copy faits_campagnes FROM 'donnees/FaitsCampagnes.csv' WITH (FORMAT csv, HEADER true)
-- L'ordre des colonnes des CSV suit celui des tables ci-dessus.
