"""
Petites fonctions utilisées par plusieurs modules :
retrouver un fichier, lire et écrire un raster.
"""
import numpy as np
import rasterio
from rasterio.crs import CRS

from src import config


def trouver(nom_fichier):
    """
    Retrouve un fichier par son nom dans data/raw (sous-dossiers compris).

    La Ville livre ses données dans des sous-dossiers (buildings/, hrdem_2m/, ...) :
    on cherche donc le nom partout plutôt que d'écrire un chemin fixe.
    """
    trouves = sorted(config.DOSSIER_DONNEES.rglob(nom_fichier))
    if not trouves:
        raise FileNotFoundError(f"{nom_fichier} introuvable dans {config.DOSSIER_DONNEES}")
    return trouves[0]


def scr_du_raster(src):
    """
    SCR d'un raster ouvert avec rasterio.

    Le MNS, le MNT et la couverture terrestre sont lus par rasterio comme un SCR
    « LOCAL_CS » : le nom « Canada Atlas Lambert » est présent mais pas la définition
    de la projection. Ce sont pourtant des produits en EPSG:3979 (QGIS l'affiche bien) :
    on redéfinit donc le SCR, sans déplacer les pixels.
    """
    if src.crs is not None and src.crs.to_wkt().startswith("LOCAL_CS"):
        return CRS.from_string(config.SCR)
    return src.crs


def lire_raster(nom_fichier, bande=1):
    """
    Lit une bande d'un raster de data/raw.

    Retourne le tableau (float32, NoData remplacé par NaN), la transformation
    affine (position de la grille) et le SCR.
    """
    with rasterio.open(trouver(nom_fichier)) as src:
        tableau = src.read(bande, masked=True).astype("float32").filled(np.nan)
        return tableau, src.transform, scr_du_raster(src)


def ecrire_raster(chemin, tableau, transform, nodata=None):
    """Écrit un tableau numpy en GeoTIFF compressé, dans le SCR commun du projet."""
    chemin.parent.mkdir(parents=True, exist_ok=True)
    profil = {
        "driver": "GTiff",
        "height": tableau.shape[0],
        "width": tableau.shape[1],
        "count": 1,
        "dtype": tableau.dtype,
        "crs": config.SCR,
        "transform": transform,
        "nodata": nodata,
        "compress": "deflate",
    }
    with rasterio.open(chemin, "w", **profil) as dst:
        dst.write(tableau, 1)
