// Table de faits au grain « un mois, une campagne » : entonnoir
// complet (impressions, clics, leads, conversions, nouveaux
// clients), dépense et revenu attribué au dernier clic.
// Coller dans une requête vide nommée "FaitsCampagnes".
let
    Source = Csv.Document(
        File.Contents(DossierDonnees & "\FaitsCampagnes.csv"),
        [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.None]
    ),
    EnTetes = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Types = Table.TransformColumnTypes(EnTetes, {
        {"MoisId", Int64.Type},
        {"CampagneId", Int64.Type},
        {"CanalId", Int64.Type},
        {"Impressions", Int64.Type},
        {"Clics", Int64.Type},
        {"Leads", Int64.Type},
        {"Conversions", Int64.Type},
        {"NouveauxClients", Int64.Type},
        {"Depense", type number},
        {"Revenu", type number}
    }),
    // Contrôle qualité à l'import : on écarte toute ligne dont
    // l'entonnoir serait incohérent ou un montant non positif.
    // Sur les données du projet, aucune ligne n'est écartée.
    LignesValides = Table.SelectRows(Types, each
        [Impressions] >= [Clics]
        and [Clics] >= [Leads]
        and [Leads] >= [Conversions]
        and [Conversions] >= [NouveauxClients]
        and [Depense] > 0
        and [Revenu] > 0
    )
in
    LignesValides
