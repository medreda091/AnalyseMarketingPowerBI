# AnalyseMarketingPowerBI

Projet d'analyse marketing en Power BI pour **Ondine**, une boutique
en ligne fictive d'articles pour la maison. Le modèle suit deux
années complètes, de janvier 2024 à décembre 2025, sur 5 canaux et
10 campagnes : **1 708 384 € dépensés** pour **6 650 000 € de revenu
attribué**, soit un ROAS global de **3,89** et un coût d'acquisition
(CAC) de **42,72 €** par nouveau client. Le constat principal :
en 2025, la dépense a augmenté de **14,4 %** mais le revenu de
seulement **8,8 %** — le ROAS recule de 4,00 à 3,80, tiré vers le
bas par le display programmatique en prospection, dont le ROAS passe
de 1,68 en 2024 à 1,01 en 2025, et même **0,72 au quatrième
trimestre 2025** : la campagne coûte alors plus cher qu'elle ne
rapporte.

L'objectif est de pratiquer la chaîne BI complète sur le sujet
marketing : modélisation en étoile, préparation des données dans
Power Query, mesures DAX, et une version PostgreSQL du même modèle.
Deux choix de modélisation structurent le projet. D'abord, **tout
l'entonnoir est dans la même table de faits** (impressions, clics,
leads, conversions, nouveaux clients, dépense, revenu) : chaque taux
de passage se calcule par division de sommes, au niveau de détail
voulu, sans table intermédiaire. Ensuite, **le canal est porté à la
fois par la campagne et par les faits** : filtrer par canal ne
demande pas de traverser la dimension campagne, au prix d'un
contrôle de cohérence campagne → canal, assuré par le script de
validation et, côté SQL, par un déclencheur.

Les données sont fictives et générées de façon déterministe, avec une
saisonnalité marquée (creux d'août, rentrée de septembre, pic de
novembre-décembre, soldes de janvier) et des écarts volontaires à
interpréter : dégradation du display prospection tout au long de
2025, emailing très rentable mais à petit volume, recherche sur la
marque bien plus efficace que la générique, codes promo qui vendent
avec un panier faible.

![Aperçu des indicateurs](apercu/apercu_indicateurs.png)

*Aperçu généré en Python (matplotlib) à partir des mêmes données,
pour illustrer les résultats ci-dessous. Ce n'est pas une capture
Power BI : le rapport se construit dans Power BI Desktop avec les
assets du dossier `powerbi/` (voir le mode d'emploi plus bas).*

## Questions métier

Le rapport doit permettre de répondre à :

1. Quels canaux et quelles campagnes sont rentables (ROAS), et
   lesquels recrutent de nouveaux clients (CAC, part de nouveaux) ?
2. Où l'entonnoir perd-il le plus de monde : au clic, au lead ou à
   la conversion ?
3. La croissance du budget en 2025 est-elle rentabilisée, et quel
   canal dégrade le ROAS global ?
4. Comment la saisonnalité joue-t-elle sur la dépense, le revenu et
   la rentabilité ?
5. Où réallouer le budget : que couper, que renforcer, avec quelles
   limites de volume ?

## Modèle de données

Modèle en étoile : une table de faits et trois dimensions. Un
« lead » est une visite qualifiée (ajout au panier ou inscription),
une « conversion » un achat. L'attribution est au dernier clic, de
façon simplifiée : tout le revenu d'un achat est rattaché à la
campagne qui a produit le clic.

```mermaid
flowchart LR
    DimMois["DimMois<br/>24 mois"] --> FaitsCampagnes
    DimCanal["DimCanal<br/>5 canaux, 3 familles"] --> FaitsCampagnes
    DimCampagne["DimCampagne<br/>10 campagnes<br/>objectif et type"] --> FaitsCampagnes
    DimCanal --> DimCampagne
    FaitsCampagnes["FaitsCampagnes<br/>240 lignes<br/>mois × campagne<br/>entonnoir, dépense, revenu"]
```

| Table | Grain | Contenu |
|---|---|---|
| `FaitsCampagnes` | 1 mois × 1 campagne | impressions, clics, leads, conversions, nouveaux clients, dépense, revenu attribué |
| `DimMois` | 1 mois | date de début, année, trimestre, nom du mois |
| `DimCanal` | 1 canal | recherche payante, réseaux sociaux, emailing, affiliation, display programmatique — regroupés en familles (média payant, canal propriétaire, partenaires) |
| `DimCampagne` | 1 campagne | 2 campagnes par canal, avec objectif (acquisition, retargeting, fidélisation, notoriété) et type |

Chaque canal combine une campagne de prospection ou d'acquisition et
une campagne plus proche de l'achat (marque, retargeting, relance
panier...) : c'est ce contraste qui rend la lecture par objectif
intéressante, car un ROAS faible en prospection n'a pas la même
signification qu'un ROAS faible en retargeting.

## Définitions des KPI

Tous les ratios sont des divisions de sommes sur la période filtrée,
jamais des moyennes de ratios mensuels.

| KPI | Définition | Lecture |
|---|---|---|
| CTR | clics / impressions | attractivité de l'annonce ou de l'email |
| CPC | dépense / clics | prix moyen d'un clic |
| Taux de lead | leads / clics | part des clics qui deviennent des visites qualifiées |
| Taux de conversion clic | conversions / clics | efficacité complète de l'entonnoir après le clic |
| Coût par lead | dépense / leads | prix d'une visite qualifiée |
| Coût par conversion | dépense / conversions | prix d'un achat, tous clients confondus |
| CAC | dépense / nouveaux clients | prix d'acquisition d'un nouveau client |
| ROAS | revenu attribué / dépense | euros de revenu par euro dépensé ; sous 1, la campagne coûte plus qu'elle ne rapporte en revenu direct |
| Revenu par conversion | revenu / conversions | panier moyen des achats attribués |
| Part de dépense | dépense du contexte / dépense totale | poids d'un canal ou d'une campagne dans le budget |

## Résultats

Chiffres calculés par `scripts/valider_et_calculer.py` sur les CSV
du dossier `donnees/`.

### Vue d'ensemble

Sur 2024-2025 : 245 493 994 impressions, 2 897 900 clics (CTR
1,18 %, CPC 0,59 €), 538 258 leads (taux de lead 18,6 %, coût par
lead 3,17 €), 78 526 conversions (taux de conversion clic 2,71 %,
coût par conversion 21,76 €) et 39 994 nouveaux clients (CAC
42,72 €). Le revenu par conversion est de 84,69 €.

| Année | Dépense | Revenu | ROAS | Conversions | Nouveaux clients | CAC |
|---|---|---|---|---|---|---|
| 2024 | 796 754 € | 3 184 886 € | 4,00 | 37 568 | 19 259 | 41,37 € |
| 2025 | 911 630 € | 3 465 114 € | 3,80 | 40 958 | 20 735 | 43,97 € |

En 2025, le budget progresse de 14,4 %, le revenu de 8,8 %, les
conversions de 9,0 % et les nouveaux clients de 7,7 % : chaque euro
supplémentaire rapporte moins que la moyenne, et le CAC se dégrade
de 41,37 € à 43,97 €.

### Par canal (2024-2025)

| Canal | Dépense | Part du budget | Revenu | ROAS | CAC | CTR | Conv. clic |
|---|---|---|---|---|---|---|---|
| Emailing | 82 098 € | 4,8 % | 1 048 791 € | 12,77 | 27,90 € | 3,12 % | 7,96 % |
| Affiliation | 303 272 € | 17,8 % | 1 426 877 € | 4,70 | 30,96 € | 6,79 % | 3,59 % |
| Recherche payante | 520 358 € | 30,5 % | 2 240 836 € | 4,31 | 35,49 € | 5,62 % | 3,14 % |
| Réseaux sociaux | 450 771 € | 26,4 % | 1 227 781 € | 2,72 | 54,88 € | 1,35 % | 1,94 % |
| Display programmatique | 351 885 € | 20,6 % | 705 714 € | 2,01 | 80,39 € | 0,42 % | 1,19 % |

### Par campagne (2024-2025, triées par ROAS)

| Campagne | Dépense | Revenu | ROAS | CAC | CPC | Conv. clic | Panier | Nouveaux |
|---|---|---|---|---|---|---|---|---|
| Relance panier | 17 899 € | 261 047 € | 14,58 | 26,96 € | 0,45 € | 8,31 % | 78,37 € | 20 % |
| Newsletter | 64 199 € | 787 744 € | 12,27 | 28,17 € | 0,55 € | 7,85 % | 85,81 € | 25 % |
| Marque | 154 635 € | 1 290 848 € | 8,35 | 25,61 € | 0,60 € | 5,25 % | 95,73 € | 45 % |
| Codes promo | 118 615 € | 606 701 € | 5,11 | 35,32 € | 0,50 € | 4,06 % | 63,00 € | 35 % |
| Retargeting social | 140 445 € | 656 558 € | 4,67 | 64,78 € | 0,80 € | 4,14 % | 90,63 € | 30 % |
| Comparateurs | 184 657 € | 820 176 € | 4,44 | 28,68 € | 0,64 € | 3,21 % | 88,82 € | 70 % |
| Bannières retargeting | 109 274 € | 384 688 € | 3,52 | 90,23 € | 0,65 € | 2,57 % | 88,99 € | 28 % |
| Générique maison | 365 723 € | 949 988 € | 2,60 | 42,40 € | 0,70 € | 2,10 % | 85,91 € | 78 % |
| Prospection sociale | 310 325 € | 571 224 € | 1,84 | 51,33 € | 0,55 € | 1,25 % | 80,90 € | 86 % |
| Bannières prospection | 242 611 € | 321 026 € | 1,32 | 76,63 € | 0,46 € | 0,75 % | 80,64 € | 80 % |

### Saisonnalité

Le meilleur mois est décembre 2025 (432 471 € de revenu pour
106 142 € dépensés, ROAS 4,07), le plus faible août 2024
(183 350 € de revenu, ROAS 3,59). Sur les deux années, décembre
cumule 853 115 € de revenu avec un ROAS de 4,33, contre 389 436 €
et un ROAS de 3,58 pour août : la fin d'année n'est pas seulement
plus grosse, elle est aussi plus rentable, car le panier et le taux
de conversion montent en même temps que le budget.

## Interprétation

- **Le display prospection est le problème.** Son ROAS passe de
  1,68 en 2024 à 1,01 en 2025 (0,72 au T4 2025), son CPC de 0,40 €
  à 0,53 € (0,65 € au T4), son CTR de 0,396 % à 0,323 % et son CAC
  de 60,85 € à 99,13 € (146,97 € au T4). Pendant ce temps, son
  budget a augmenté de 113 249 € à 129 362 €. À ce niveau, la
  question n'est plus d'optimiser mais de couper ou de refondre la
  campagne (ciblages, créations, plafonds d'enchère), et de
  réallouer vers les canaux qui recrutent à meilleur CAC.
- **L'emailing est le canal le plus rentable, mais il ne peut pas
  tout porter.** ROAS de 12,77 pour seulement 4,8 % du budget :
  l'audience est déjà acquise et le coût quasi fixe. Son CAC
  (27,90 €) n'est pourtant pas le meilleur, car seuls 20 à 25 % de
  ses conversions sont de nouveaux clients : c'est un levier de
  fidélisation et de fin d'entonnoir (la relance panier affiche le
  meilleur ROAS des campagnes, 14,58, sur un budget minuscule), pas
  un canal d'acquisition. Le renforcer suppose d'abord de grossir
  la base d'adresses via les canaux d'acquisition.
- **La marque subventionne la générique.** En recherche payante, la
  campagne marque convertit à 5,25 % avec un ROAS de 8,35 et le CAC
  le plus bas du modèle (25,61 €), quand la générique — le plus gros
  budget du modèle, 365 723 € — convertit à 2,10 % pour un ROAS de
  2,60. La générique recrute en revanche 78 % de nouveaux clients,
  contre 45 % pour la marque : les deux ne jouent pas le même rôle,
  et juger la générique au seul ROAS conduirait à couper le
  recrutement.
- **Même logique pour la prospection sociale** : ROAS de 1,84, mais
  86 % de nouveaux clients, le taux le plus élevé. Son budget a été
  augmenté de 25 % en 2025 ; le canal réseaux sociaux dans son
  ensemble a d'ailleurs légèrement amélioré son ROAS (2,69 en 2024,
  2,75 en 2025) malgré cette hausse. C'est un investissement
  d'acquisition à juger sur la valeur vie client, pas sur le revenu
  du premier achat — que ce modèle ne mesure pas.
- **Les codes promo vendent moins cher.** Panier moyen de 63,00 €
  contre 88,82 € pour les comparateurs, et seulement 35 % de
  nouveaux clients contre 70 % : une partie du revenu attribué
  aurait sans doute eu lieu sans la remise. C'est le candidat
  typique à un test d'incrémentalité avant de conclure.
- **Le retargeting convertit mais recrute peu.** Retargeting social
  et bannières retargeting affichent des ROAS corrects (4,67 et
  3,52) mais les CAC les plus élevés après le display prospection
  (64,78 € et 90,23 €), car 70 % environ de leurs conversions sont
  des clients existants. À surveiller si les audiences de
  retargeting se chevauchent entre canaux.

## Mode d'emploi Power BI Desktop

1. **Paramètre** : dans Power BI Desktop, créer le paramètre texte
   `DossierDonnees` (Accueil > Gérer les paramètres) avec le chemin
   du dossier `donnees/` du projet sur votre poste. Le fichier
   `powerbi/powerquery/DossierDonnees.m` explique le paramétrage.
2. **Requêtes** : créer quatre requêtes vides nommées `DimMois`,
   `DimCanal`, `DimCampagne` et `FaitsCampagnes`, et coller dans
   chacune le contenu du fichier `.m` correspondant de
   `powerbi/powerquery/`. Les types sont forcés dans Power Query et
   la requête des faits écarte toute ligne dont l'entonnoir serait
   incohérent (aucune sur ces données). Charger les quatre tables.
3. **Relations** (vue Modèle) : `FaitsCampagnes[MoisId]` →
   `DimMois[MoisId]`, `FaitsCampagnes[CanalId]` →
   `DimCanal[CanalId]`, `FaitsCampagnes[CampagneId]` →
   `DimCampagne[CampagneId]`, toutes en plusieurs-à-un, sens de
   filtrage simple (de la dimension vers les faits). Ajouter aussi
   `DimCampagne[CanalId]` → `DimCanal[CanalId]` en relation
   inactive si l'on veut filtrer les campagnes par canal sans passer
   par les faits.
4. **Table de dates** : marquer `DimMois` comme table de dates
   (Modélisation > Marquer comme table de dates, colonne
   `DateDebut`) pour les mesures N-1 et cumul annuel. Trier
   `NomMois` par `Mois` et `AnneeMois` par `MoisId` pour un ordre
   chronologique dans les visuels.
5. **Mesures** : créer une table vide `_Mesures`, puis les 20
   mesures de `powerbi/mesures.dax` une par une, avec les formats
   indiqués en commentaire. Masquer les colonnes de clés et les
   colonnes numériques brutes des faits pour ne laisser que les
   mesures dans le volet de champs.
6. **Pages de rapport suggérées** :
   - *Vue d'ensemble* : cartes (dépense, revenu, ROAS, CAC,
     conversions), courbe mensuelle dépense/revenu, ROAS par canal
     en barres, segments année et famille de canal.
   - *Entonnoir* : visuel entonnoir impressions → clics → leads →
     conversions → nouveaux clients, avec CTR, taux de lead et taux
     de conversion clic par canal en tableau.
   - *Canaux et campagnes* : matrice campagne × KPI (dépense, part
     de dépense, ROAS, CAC, panier, part de nouveaux), mise en
     forme conditionnelle sur le ROAS (seuil à 1) et le CAC.
   - *Suivi et alertes* : ROAS mensuel par campagne en courbes
     (c'est là que le décrochage du display en 2025 se voit),
     revenu cumulé annuel et évolution N-1.

## Version SQL

Le dossier `sql/` contient la même modélisation pour PostgreSQL :
`schema.sql` crée les quatre tables avec clés, contraintes
d'entonnoir (impressions ≥ clics ≥ leads ≥ conversions ≥ nouveaux
clients), montants positifs et un déclencheur qui vérifie la
cohérence campagne → canal ; `vues.sql` définit cinq vues KPI
(`vue_kpi_canal`, `vue_kpi_campagne`, `vue_kpi_annee`,
`vue_kpi_mois`, `vue_suivi_campagne_mois`) avec les mêmes
définitions que les mesures DAX. Les commandes `\copy` de chargement
des CSV sont en commentaire à la fin de `schema.sql`.

## Structure du projet

```
AnalyseMarketingPowerBI/
├── donnees/                  CSV du modèle en étoile (versionnés)
│   ├── DimMois.csv
│   ├── DimCanal.csv
│   ├── DimCampagne.csv
│   └── FaitsCampagnes.csv
├── scripts/
│   ├── generer_donnees.py    génération déterministe des CSV (stdlib)
│   ├── valider_et_calculer.py  contrôles d'intégrité + KPI (stdlib)
│   └── generer_apercu.py     aperçu PNG (matplotlib)
├── powerbi/
│   ├── mesures.dax           20 mesures DAX
│   └── powerquery/           une requête .m par table + paramètre
├── sql/
│   ├── schema.sql            tables et contraintes PostgreSQL
│   └── vues.sql              vues KPI PostgreSQL
├── apercu/
│   └── apercu_indicateurs.png
├── tests/                    22 tests unittest (compatibles pytest)
└── .github/workflows/ci.yml  validation + tests à chaque push
```

## Lancer le projet

```bash
pip install -r requirements.txt

# Régénérer les données (déterministe : les CSV ne changent pas)
python scripts/generer_donnees.py

# Valider le modèle et afficher les KPI
python scripts/valider_et_calculer.py

# Régénérer l'aperçu PNG
python scripts/generer_apercu.py

# Lancer les tests
python -m unittest discover -s tests
# ou
python -m pytest tests -q
```

Les scripts de génération et de validation n'utilisent que la
bibliothèque standard ; matplotlib ne sert qu'à l'aperçu et pytest
qu'aux tests.

## Tests

22 tests, lançables par `python -m unittest discover -s tests` comme
par `python -m pytest tests -q`, et exécutés en CI à chaque push :

- `tests/test_donnees.py` : grain complet sans doublon (240 lignes),
  intégrité référentielle, cohérence campagne → canal, entonnoir
  décroissant sur chaque ligne, montants positifs, et régénération
  déterministe identique aux CSV versionnés.
- `tests/test_kpis.py` : KPI globaux recalculés indépendamment
  depuis les CSV (ROAS 3,89, CAC 42,72 €...), cohérence des sommes
  par canal, et vérification chiffrée des écarts volontaires
  (dégradation du display, ROAS de l'emailing, marque contre
  générique, saisonnalité de décembre contre août...).

## Limites

- **Données fictives** : l'entreprise, les campagnes et tous les
  chiffres sont inventés et générés par script ; les ordres de
  grandeur sont réalistes, pas les valeurs.
- **Attribution simplifiée** : dernier clic, revenu rattaché en
  entier à une seule campagne. Pas de déduplication entre canaux, pas
  de fenêtre d'attribution, pas de mesure d'incrémentalité : le
  ROAS de la marque et des codes promo est donc probablement
  surestimé, celui de la prospection sous-estimé.
- **Pas de valeur vie client** : le CAC est comparé au revenu du
  premier achat, faute d'historique client dans le modèle. Les
  campagnes d'acquisition (prospection sociale, générique) peuvent
  être rentables à terme sans l'être au premier achat.
- **Grain mensuel** : pas d'analyse quotidienne ni de jour de
  semaine ; les effets courts (lancement, promotion de quelques
  jours) sont invisibles.
- **Pas de PBIX/PBIP versionné** : le rapport se construit dans
  Power BI Desktop à partir des requêtes Power Query et des mesures
  DAX fournis ; l'aperçu du README est généré en Python, ce n'est
  pas une capture Power BI.
