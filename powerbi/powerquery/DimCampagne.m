// Dimension campagne : 10 campagnes, chacune rattachée à un canal,
// avec son objectif (acquisition, retargeting, fidélisation,
// notoriété) et son type.
// Coller dans une requête vide nommée "DimCampagne".
let
    Source = Csv.Document(
        File.Contents(DossierDonnees & "\DimCampagne.csv"),
        [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.None]
    ),
    EnTetes = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Types = Table.TransformColumnTypes(EnTetes, {
        {"CampagneId", Int64.Type},
        {"Campagne", type text},
        {"CanalId", Int64.Type},
        {"Objectif", type text},
        {"TypeCampagne", type text}
    }),
    SansClesNulles = Table.SelectRows(Types, each [CampagneId] <> null),
    SansDoublons = Table.Distinct(SansClesNulles, {"CampagneId"})
in
    SansDoublons
