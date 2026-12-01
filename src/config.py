"""
Paramètres de la chaîne de traitement.

Tous les réglages sont regroupés ici. Pour refaire l'analyse (nouvelles données,
autre seuil), la Ville n'a qu'à modifier ce fichier puis relancer main.py.
Les fichiers retenus viennent de l'audit (voir le livrable 1).
"""
from pathlib import Path

# ---------------------------------------------------------------------------
# Dossiers du dépôt (chemins relatifs à la racine du dépôt)
# ---------------------------------------------------------------------------
RACINE = Path(__file__).resolve().parent.parent
DOSSIER_DONNEES = RACINE / "data" / "raw"            # données brutes de la Ville (non versionnées)
DOSSIER_SORTIES = RACINE / "output"
DOSSIER_AUDIT = DOSSIER_SORTIES / "audit"            # tableau de l'audit
DOSSIER_INTERMEDIAIRES = DOSSIER_SORTIES / "intermediaires"   # rasters et couches de travail
DOSSIER_RESULTATS = DOSSIER_SORTIES / "resultats"    # grille, rues, validation
DOSSIER_CARTES = DOSSIER_SORTIES / "cartes"          # cartes PNG

# ---------------------------------------------------------------------------
# Système de coordonnées commun : celui du MNS / MNT (données de hauteur)
# ---------------------------------------------------------------------------
SCR = "EPSG:3979"            # NAD83(CSRS) / Canada Atlas Lambert, en mètres

# ---------------------------------------------------------------------------
# Fichiers retenus après l'audit (recherchés par leur nom dans data/raw)
# ---------------------------------------------------------------------------
FICHIER_ARRONDISSEMENTS = "Arrondissement_-5179909302249146713.gpkg"
NOM_ARRONDISSEMENT = "Arrondissement des Nations"     # valeur du champ NOM
FICHIER_BATIMENTS = "buildings_a.gpkg"
FICHIER_RUES = "roads_b.gpkg"
FICHIER_MNS = "arrondissement_4_dsm.tif"              # modèle numérique de surface (2 m)
FICHIER_MNT = "arrondissement_4_dtm.tif"              # modèle numérique de terrain (2 m)
FICHIER_SENTINEL = "sentinel2_2025_sherbrooke.tif"     # image la plus récente (10 m)
BANDE_ROUGE = 3                                        # bandes : 1 blue, 2 green, 3 red, 4 nir
BANDE_PIR = 4
FICHIER_COUVERTURE = "arrondissement_4_landcover_2020.tif"   # sert seulement à la validation

# ---------------------------------------------------------------------------
# Paramètres de la méthode
# ---------------------------------------------------------------------------
SEUIL_NDVI = 0.3             # NDVI >= 0,3 : surface végétalisée
HAUTEUR_MIN = 0.5            # m : en dessous (gazon, sol), le volume est négligé
HAUTEUR_MAX = 40.0           # m : au-dessus, valeur jugée aberrante
TAILLE_CELLULE = 50          # m : grille de 50 m x 50 m demandée par la Ville

TAMPON_RUE = 15              # m de chaque côté de l'axe de la rue
LONGUEUR_MIN_RUE = 200       # m : on écarte les tronçons trop courts

# ---------------------------------------------------------------------------
# Cartes
# ---------------------------------------------------------------------------
AUTEUR = "Abdoulaye Touré"
DATE = "novembre 2026"
