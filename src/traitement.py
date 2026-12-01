"""
Étape 3 : Traitement des données

Dans cette étape, je calcule le volume de végétation
en suivant les opérations suivantes :

1. Je crée un masque pour exclure les bâtiments.
2. Je calcule le NDVI avec la formule :
NDVI = (PIR - Rouge) / (PIR + Rouge).
3. Je calcule la hauteur en soustrayant le MNT du MNS.
4. Je retiens les pixels ayant un NDVI >= 0,3,
une hauteur comprise entre 0,5 et 40 m
et qui ne correspondent pas à des bâtiments.
5. Je calcule le volume de chaque pixel en multipliant
sa hauteur par sa superficie (4 m²).
6. Je calcule le volume total par cellule de 50 m
en additionnant les volumes des pixels.

J'utilise le NDVI à 10 m pour mieux identifier
la végétation en milieu urbain. La couverture
terrestre à 30 m est utilisée pour la validation.

Les outils équivalents dans QGIS sont :
- Rastériser
- Calculatrice raster
- Reprojeter un raster
- Créer une grille
- Statistiques de zone
"""
import numpy as np
import geopandas as gpd
from rasterio.features import rasterize
from rasterio.warp import reproject, Resampling
from shapely.geometry import box

from src import config
from src.outils import ecrire_raster


def masque_batiments(batiments, transform, forme):
    """
    Rastérise les bâtiments sur la grille de référence : un pixel vaut 1 si son centre
    est dans un bâtiment, sinon 0. Un toit (haut, parfois vert) ne doit pas compter comme végétation.
    """
    # Avec l'aide de l'IA, j'utilise rasterize() pour
    # attribuer la valeur 1 aux pixels des bâtiments
    # et la valeur 0 aux autres pixels.
    masque = rasterize(
        ((geometrie, 1) for geometrie in batiments.geometry),
        out_shape=forme,
        transform=transform,
        fill=0,
        dtype="uint8",
    )
    print(f"  pixels de bâtiment : {int(masque.sum())}")
    # Je conserve la valeur 0 car elle indique
    # l'absence de bâtiment et non une donnée manquante.
    ecrire_raster(config.DOSSIER_INTERMEDIAIRES / "masque_batiments_2m.tif", masque, transform)
    return masque


def calculer_ndvi(rouge, pir, transform_s2, scr_s2, transform, forme):
    """
    Calcule le NDVI sur Sentinel-2 puis le ramène sur la grille de 2 m (plus proche voisin :
    on garde les valeurs d'origine). Les pixels sans donnée ou hors de [-1, 1] deviennent NaN.
    """
   # Avec l'aide de l'IA, j'utilise np.errstate()
   # pour éviter les avertissements liés aux divisions
   # par zéro lors du calcul du NDVI.
    with np.errstate(divide="ignore", invalid="ignore"):
        ndvi = (pir - rouge) / (pir + rouge)
    ndvi[(ndvi < -1) | (ndvi > 1)] = np.nan      # un NDVI est toujours entre -1 et 1

    # Avec l'aide de l'IA, je reprojette le NDVI de 10 m
    # (EPSG:32619) sur la grille du MNS de 2 m (EPSG:3979).
    # J'utilise la méthode du plus proche voisin pour
    # conserver les valeurs d'origine du NDVI.
    ndvi_2m = np.full(forme, np.nan, dtype="float32")
    reproject(
        source=ndvi, destination=ndvi_2m,
        src_transform=transform_s2, src_crs=scr_s2, src_nodata=np.nan,
        dst_transform=transform, dst_crs=config.SCR, dst_nodata=np.nan,
        resampling=Resampling.nearest,
    )
    print(f"  NDVI 2 m : moyenne {np.nanmean(ndvi_2m):.3f}")
    ecrire_raster(config.DOSSIER_INTERMEDIAIRES / "ndvi_2m.tif", ndvi_2m, transform, nodata=np.nan)
    return ndvi_2m


def calculer_hauteur(mns, mnt, transform):
    """Hauteur au-dessus du sol = MNS - MNT (NaN si l'un des deux n'a pas de valeur)."""
    hauteur = mns - mnt
    print(f"  hauteur : de {np.nanmin(hauteur):.1f} à {np.nanmax(hauteur):.1f} m")
    ecrire_raster(config.DOSSIER_INTERMEDIAIRES / "hauteur_2m.tif", hauteur, transform, nodata=np.nan)
    return hauteur


def masque_et_volume(ndvi, hauteur, batiments, transform):
    """
    Applique la règle de végétation et calcule le volume de chaque pixel.
    Retourne trois tableaux : pixels valides, pixels de végétation, volume (m³).
    """
    surface_pixel = abs(transform.a * transform.e)          # 2 m x 2 m = 4 m²
    valide = np.isfinite(ndvi) & np.isfinite(hauteur)       # on a un NDVI et une hauteur

    # Les 5 conditions sont combinées avec & (ET) : un pixel est de la végétation
    # seulement si elles sont toutes vraies. (np.errstate : voir calculer_ndvi.)
    with np.errstate(invalid="ignore"):
        vegetation = (
            valide
            & (ndvi >= config.SEUIL_NDVI)
            & (hauteur >= config.HAUTEUR_MIN)
            & (hauteur <= config.HAUTEUR_MAX)
            & (batiments == 0)
        )

    volume = np.where(vegetation, hauteur * surface_pixel, 0).astype("float32")
    volume[~valide] = np.nan                                # hors zone : pas de donnée

    surface_veg = vegetation.sum() * surface_pixel / 1e6
    surface_valide = valide.sum() * surface_pixel / 1e6
    print(f"  végétation : {surface_veg:.2f} km² sur {surface_valide:.2f} km² "
          f"({100 * surface_veg / surface_valide:.1f} %)")
    print(f"  volume total : {np.nansum(volume) / 1e6:.1f} millions de m³")

    # Masque enregistré en 0 / 1, avec 255 pour « pas de donnée »
    masque = np.where(valide, vegetation, 255).astype("uint8")
    ecrire_raster(config.DOSSIER_INTERMEDIAIRES / "masque_vegetation_2m.tif", masque, transform, nodata=255)
    ecrire_raster(config.DOSSIER_INTERMEDIAIRES / "volume_pixel_2m.tif", volume, transform, nodata=np.nan)
    return valide, vegetation, volume


def somme_par_bloc(tableau, n):
    """
    Additionne les valeurs d'un tableau par blocs de n x n pixels (NaN ignorés).
    Le tableau est d'abord agrandi avec des NaN pour que ses dimensions soient des multiples de n.
    """
    # Avec l'aide de l'IA, j'utilise NumPy pour faciliter
    # et accélérer le calcul des volumes par bloc.
    # J'ajoute des NaN pour compléter les blocs incomplets.
    # J'utilise reshape() pour former les blocs et
    # nansum() pour additionner les valeurs de chaque bloc
    # sans tenir compte des NaN.

    lignes = int(np.ceil(tableau.shape[0] / n)) * n
    colonnes = int(np.ceil(tableau.shape[1] / n)) * n
    agrandi = np.full((lignes, colonnes), np.nan)
    agrandi[: tableau.shape[0], : tableau.shape[1]] = tableau
    blocs = agrandi.reshape(lignes // n, n, colonnes // n, n)
    return np.nansum(blocs, axis=(1, 3))


def volume_par_cellule(zone, transform, valide, vegetation, volume):
    """
    L'indicateur : pour chaque cellule de 50 m qui touche la zone d'étude,
    volume_m3, surface couverte par des données (m²) et part de végétation (%).

    La grille est calée sur l'origine du MNS : une cellule contient exactement
    25 x 25 pixels de 2 m, la somme se fait donc par blocs de 25 x 25 pixels.
    """
    taille_pixel = transform.a                                   # 2 m
    n = int(config.TAILLE_CELLULE / taille_pixel)                # 25 pixels par côté
    t = config.TAILLE_CELLULE

    volumes = somme_par_bloc(volume, n)
    nb_valides = somme_par_bloc(valide.astype(float), n)
    nb_vegetation = somme_par_bloc(vegetation.astype(float), n)

    # Je crée une cellule de 50 m pour chaque bloc.
    # Avec l'aide de l'IA, j'utilise les coordonnées
    # du coin supérieur gauche du MNS pour positionner
    # les cellules et la fonction box() pour les créer.
    # Je calcule la proportion de végétation uniquement
    # lorsque la cellule contient des pixels valides.
    cellules = []
    for i in range(volumes.shape[0]):
        for j in range(volumes.shape[1]):
            x_gauche, y_haut = transform.c + j * t, transform.f - i * t
            cellules.append({
                "ligne": i,
                "colonne": j,
                "volume_m3": round(float(volumes[i, j]), 1),
                "surface_donnees_m2": nb_valides[i, j] * taille_pixel ** 2,
                "part_veg_pct": round(100 * nb_vegetation[i, j] / nb_valides[i, j], 1)
                if nb_valides[i, j] > 0 else 0.0,
                "geometry": box(x_gauche, y_haut - t, x_gauche + t, y_haut),
            })
    grille = gpd.GeoDataFrame(cellules, crs=config.SCR)

    # On garde les cellules qui touchent la zone d'étude
    contour = zone.geometry.iloc[0]          # le polygone des Nations (1re et seule ligne)
    grille = grille[grille.intersects(contour)].reset_index(drop=True)
    completes = int((grille["surface_donnees_m2"] == t * t).sum())
    print(f"  cellules : {len(grille)} (dont {completes} complètes) ; "
          f"volume moyen {grille['volume_m3'].mean():.0f} m³, maximum {grille['volume_m3'].max():.0f} m³")

    config.DOSSIER_RESULTATS.mkdir(parents=True, exist_ok=True)
    grille.to_file(config.DOSSIER_RESULTATS / "grille_volume_50m.gpkg")
    return grille
