// Dimension canal : 5 canaux regroupés en familles
// (média payant, canal propriétaire, partenaires).
// Coller dans une requête vide nommée "DimCanal".
let
    Source = Csv.Document(
        File.Contents(DossierDonnees & "\DimCanal.csv"),
        [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.None]
    ),
    EnTetes = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Types = Table.TransformColumnTypes(EnTetes, {
        {"CanalId", Int64.Type},
        {"Canal", type text},
        {"Famille", type text}
    }),
    SansClesNulles = Table.SelectRows(Types, each [CanalId] <> null),
    SansDoublons = Table.Distinct(SansClesNulles, {"CanalId"})
in
    SansDoublons
