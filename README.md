# TD2 GMQ 710 – Indicateur de volume de végétation (Sherbrooke)

Auteur : Abdoulaye Toure – GMQ 710 Analyse et programmation en géomatique novembre 2026

## Objectif

La Ville de Sherbrooke veut localiser les secteurs où la végétation est la plus abondante
en volume, et non seulement en surface : une forêt mature et un gazon couvrent la même
superficie, mais n'offrent pas le même ombrage. Ce dépôt produit, pour l'arrondissement des Nations :

1. un audit des données fournies  ;
2. un indicateur de volume de végétation en m³ par cellule de 50 m × 50 m ;
3. une carte thématique de cet indicateur ;
4. la rue la plus agréable (la plus végétalisée) de l'arrondissement.

## Pipeline en 4 étapes

La démarche a d'abord été réalisée dans QGIS, puis traduite en Python. Le code suit le
cheminement des données : audit → ingestion → traitement → analyse.

| Étape | Module | Ce qu'il fait |
|---|---|---|
| 1. Audit | `audit_data.py`, `src/audit.py` | décrit chaque fichier de `data/raw` (SCR, étendue, résolution, valeurs, NoData, doublons) |
| 2. Ingestion | `src/ingestion.py` | lit seulement les données retenues, supprime les doublons des arrondissements, reprojette en EPSG:3979 et découpe sur les Nations |
| 3. Traitement | `src/traitement.py` | masque des bâtiments ; NDVI Sentinel-2 2025 ramené à 2 m ; hauteur = MNS − MNT ; végétation = NDVI ≥ 0,3 **et** 0,5 m ≤ hauteur ≤ 40 m **et** hors bâtiment ; volume = hauteur × 4 m² ; somme par cellule de 50 m (25 × 25 pixels) |
| 4. Analyse | `src/analyse.py` | rue = tronçon continu de même nom (≥ 200 m), indice = volume dans un tampon de 15 m ÷ surface du tampon ; validation avec la couverture terrestre 2020 ; cartes |

## Contenu du dépôt

```
data/raw/          données brutes de la Ville (à copier ici, non versionnées)
output/            sorties (créées par les scripts)
src/
  config.py          paramètres : dossiers, fichiers retenus, seuils
  outils.py          trouver un fichier, lire / écrire un raster
  audit.py           1. audit d'un CSV, d'un vecteur, d'un raster ; parcours de data/raw
  ingestion.py       2. lecture et préparation des données retenues
  traitement.py      3. calcul de l'indicateur (volume par cellule de 50 m)
  analyse.py         4. rue la plus agréable, validation, cartes
audit_data.py      lance l'étape 1 (tableau de l'audit)
main.py            lance les étapes 2, 3 et 4 (aucun menu ni saisie)
requirements.txt   bibliothèques Python nécessaires
```

## Installation

```bash
pip install -r requirements.txt
```

Copier ensuite le contenu du dossier de données de la Ville dans `data/raw/`
(les sous-dossiers `buildings/`, `hrdem_2m/`, `landcover/`, `ndvi/`, `roads/` peuvent être gardés tels quels :
les fichiers sont recherchés par leur nom).

## Commandes utiles

```bash
python audit_data.py   # tableau de l'audit -> output/audit/audit_donnees.csv
python main.py         # toute la chaîne -> output/intermediaires, output/resultats, output/cartes
```

Pour refaire l'analyse avec d'autres seuils ou de nouvelles données, modifier seulement `src/config.py`.

## Sorties principales

| Fichier | Contenu |
|---|---|
| `output/audit/audit_donnees.csv` | une ligne par fichier : caractéristiques et contrôles de qualité |
| `output/resultats/grille_volume_50m.gpkg` | **indicateur** : `volume_m3`, `surface_donnees_m2`, `part_veg_pct` par cellule |
| `output/resultats/rues_indice_vegetation.gpkg` | rues avec `volume_m3`, `surface_m2`, `indice_m3_m2` |
| `output/resultats/classement_rues.csv` | classement des rues, de la plus à la moins végétalisée |
| `output/resultats/validation_couverture.csv` | volume moyen par classe de couverture terrestre |
| `output/cartes/*.png` | carte du volume et carte des rues |

## Limites

- La hauteur vient d'un MNS / MNT de 2 m : un arbre isolé plus petit qu'un pixel est mal représenté.
- Le NDVI est à 10 m : un pixel de bord peut mélanger arbre et chaussée (le masque des bâtiments limite ce biais).
- Les cellules du bord de l'arrondissement ne sont que partiellement couvertes : leur volume est réduit.
