"""
Étape 2 : Ingestion des données

Dans cette étape :
- Je lis uniquement les fichiers retenus lors de l'audit.
- Je supprime les doublons des arrondissements.
- Je reprojette les données dans le même système de
coordonnées (EPSG:3979).
- Je conserve uniquement les données qui concernent
l'arrondissement des Nations.

Ces traitements correspondent aux opérations que
j'ai réalisées dans QGIS.
"""
import geopandas as gpd
import rasterio

from src import config
from src.outils import trouver, lire_raster


def lire_zone_etude():
    """
    Arrondissements : supprime les doublons, garde les Nations et les reprojette
    (EPSG:3857 -> EPSG:3979). Retourne un GeoDataFrame d'une ligne.
    """
    arrondissements = gpd.read_file(trouver(config.FICHIER_ARRONDISSEMENTS))
    print(f"  arrondissements lus : {len(arrondissements)} entités")

# Je supprime les doublons pour éviter de compter
# plusieurs fois la même géométrie.
# Avec l'aide de l'IA, j'utilise to_wkb() pour convertir
# les géométries en format binaire et duplicated()
# pour identifier les doublons.
# Je conserve uniquement les géométries non dupliquées.
    doublons = arrondissements.geometry.to_wkb().duplicated()
    arrondissements = arrondissements[~doublons]
    print(f"  doublons supprimés : {int(doublons.sum())}")

    zone = arrondissements[arrondissements["NOM"] == config.NOM_ARRONDISSEMENT]
    zone = zone.to_crs(config.SCR)
    print(f"  zone d'étude : {config.NOM_ARRONDISSEMENT}, {zone.area.sum() / 1e6:.1f} km²")

    config.DOSSIER_INTERMEDIAIRES.mkdir(parents=True, exist_ok=True)
    zone.to_file(config.DOSSIER_INTERMEDIAIRES / "zone_etude_3979.gpkg")
    return zone


def lire_grille_reference():
    """
    Position de la grille du MNS (pixels de 2 m), lue sans charger les pixels.
    Tous les rasters du projet seront calculés sur cette grille.
    Retourne la transformation affine (origine, taille du pixel) et la forme (lignes, colonnes).
    """
    with rasterio.open(trouver(config.FICHIER_MNS)) as src:
        print(f"  grille de référence (MNS) : {src.width} x {src.height} pixels de {src.res[0]:g} m")
        return src.transform, (src.height, src.width)


def lire_batiments(zone):
    """Bâtiments (buildings_a) reprojetés, limités à ceux qui touchent la zone d'étude."""
    batiments = gpd.read_file(trouver(config.FICHIER_BATIMENTS)).to_crs(config.SCR)
    batiments = batiments[batiments.intersects(zone.geometry.iloc[0])]
    print(f"  bâtiments dans la zone : {len(batiments)}")
    batiments.to_file(config.DOSSIER_INTERMEDIAIRES / "batiments_nations_3979.gpkg")
    return batiments


def lire_rues(zone):
    """Segments de rue (roads_b) reprojetés, découpés sur la zone, sans les segments sans nom."""
    segments = gpd.read_file(trouver(config.FICHIER_RUES)).to_crs(config.SCR)
    segments = gpd.clip(segments, zone)
    segments = segments[segments.geom_type.isin(["LineString", "MultiLineString"])]
    segments = segments[segments["name"].notna() & (segments["name"].str.strip() != "")]
    print(f"  segments de rue dans la zone : {len(segments)}")
    return segments


def lire_hauteurs():
    """
    MNS et MNT (même grille, vérifié dans l'audit). Retourne les deux tableaux,
    avec NaN là où il n'y a pas de donnée (hors des Nations).
    """
    mns, transform_mns, _ = lire_raster(config.FICHIER_MNS)
    mnt, transform_mnt, _ = lire_raster(config.FICHIER_MNT)
    if mns.shape != mnt.shape or transform_mns != transform_mnt:
        raise ValueError("Le MNS et le MNT n'ont pas la même grille")
    return mns, mnt


def lire_sentinel():
    """
    Bandes rouge et proche infrarouge de Sentinel-2 2025.
    Retourne (rouge, pir, transformation, SCR) ; le SCR est celui de l'image (EPSG:32619).
    """
    with rasterio.open(trouver(config.FICHIER_SENTINEL)) as src:
        rouge = src.read(config.BANDE_ROUGE).astype("float32")
        pir = src.read(config.BANDE_PIR).astype("float32")
        return rouge, pir, src.transform, src.crs
