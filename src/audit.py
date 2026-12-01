"""
Audit des données brutes (étape « regarder les données » du cours).

Une fonction par type de fichier, comme dans l'exemple du cours :
- audit_csv     : tableau (pandas)
- audit_vecteur : couche vectorielle (geopandas)
- audit_raster  : image (rasterio)
Chaque fonction renvoie un dictionnaire ; audit_dossier() parcourt data/raw
et rassemble tous les dictionnaires dans un seul tableau (une ligne par fichier).

Les contrôles suivent les quatre critères de qualité vus en cours :
complétude (valeurs manquantes, géométries vides), exactitude (SCR, emprise,
valeurs hors plage), cohérence (géométries invalides, doublons) et
actualité (année d'acquisition).
"""
import os
import re

import numpy as np
import pandas as pd
import geopandas as gpd
import rasterio

from src import config
from src.outils import scr_du_raster

# Fichiers créés automatiquement par QGIS ou Git : ce ne sont pas des données
FICHIERS_IGNORES = (".aux.xml", ".gitkeep", ".gpkg-wal", ".gpkg-shm", ".qmd")


def texte_scr(crs):
    """Écrit un SCR de façon lisible (ex. « EPSG:3979 »), ou « absent »."""
    if crs is None:
        return "absent"
    epsg = crs.to_epsg()
    return f"EPSG:{epsg}" if epsg else str(crs)[:60]


def emprise(xmin, ymin, xmax, ymax):
    """Emprise arrondie au mètre, sous forme de texte."""
    return f"{xmin:.0f}, {ymin:.0f}, {xmax:.0f}, {ymax:.0f}"


def annee(nom_fichier):
    """Année d'acquisition écrite dans le nom du fichier (ex. sentinel2_2025), si elle existe."""
    trouve = re.search(r"(19|20)\d{2}", nom_fichier)
    return trouve.group() if trouve else "non indiquée"


def audit_csv(chemin):
    """Audit d'un fichier CSV : taille, colonnes, valeurs manquantes, doublons, coordonnées."""
    df = pd.read_csv(chemin)
    infos = {
        "format": "CSV",
        "nb_entites": len(df),
        "nb_colonnes": df.shape[1],
        "colonnes": ", ".join(df.columns),
        "valeurs_manquantes": int(df.isna().sum().sum()),
        "lignes_doublons": int(df.duplicated().sum()),
        "scr": "non indiqué dans un CSV",
    }
    # Si le tableau a des colonnes x et y, on donne l'emprise des points
    if "x" in df.columns and "y" in df.columns:
        infos["type_geometrie"] = "points (colonnes x, y)"
        infos["emprise"] = emprise(df["x"].min(), df["y"].min(), df["x"].max(), df["y"].max())
        infos["points_superposes"] = int(df.duplicated(subset=["x", "y"]).sum())
    return infos


def audit_vecteur(chemin):
    """
    Audit d'une couche vectorielle : entités, SCR, types de géométrie, emprise,
    géométries vides, invalides ou en double, valeurs manquantes.
    """
    gdf = gpd.read_file(chemin)
    infos = {
        "format": "GeoPackage",
        "nb_entites": len(gdf),
        "nb_colonnes": gdf.shape[1] - 1,
        "colonnes": ", ".join(c for c in gdf.columns if c != "geometry"),
        "scr": texte_scr(gdf.crs),
        "valeurs_manquantes": int(gdf.drop(columns="geometry").isna().sum().sum()),
    }
    if len(gdf) == 0:
        return infos

    geometries = gdf.geometry
    vides = geometries.isna() | geometries.is_empty
    remplies = geometries[~vides]
    infos["type_geometrie"] = ", ".join(sorted(remplies.geom_type.unique()))
    infos["geom_vides"] = int(vides.sum())
    infos["geom_invalides"] = int((~remplies.is_valid).sum())
    infos["geom_doublons"] = int(remplies.to_wkb().duplicated().sum())
    if len(remplies) > 0:
        infos["emprise"] = emprise(*remplies.total_bounds)
    return infos


def audit_raster(chemin):
    """
    Audit d'un raster : dimensions, bandes, SCR, résolution, emprise, type,
    NoData et statistiques de la bande 1 (min, max, moyenne, % de pixels valides).
    """
    with rasterio.open(chemin) as src:
        infos = {
            "format": "GeoTIFF",
            "largeur": src.width,
            "hauteur": src.height,
            "bandes": src.count,
            "noms_bandes": ", ".join(d for d in src.descriptions if d),
            "scr": texte_scr(scr_du_raster(src)),
            "resolution": f"{src.res[0]:g} x {src.res[1]:g}",
            "emprise": emprise(*src.bounds),
            "type_donnees": src.dtypes[0],
            "nodata": src.nodata,
        }
        # Statistiques sur une version réduite de l'image (rapide pour les gros MNS)
        reduction = max(1, max(src.width, src.height) // 1500)
        forme = (src.height // reduction, src.width // reduction)
        bande = src.read(1, out_shape=forme, masked=True).astype("float64")

    valeurs = bande.compressed()                    # pixels qui ne sont pas NoData
    valeurs = valeurs[np.isfinite(valeurs)]         # on retire aussi les NaN
    infos["pct_valides"] = round(100 * valeurs.size / bande.size, 1)
    if valeurs.size > 0:
        infos["min"] = round(float(valeurs.min()), 3)
        infos["max"] = round(float(valeurs.max()), 3)
        infos["moyenne"] = round(float(valeurs.mean()), 3)
    return infos


def audit_dossier(dossier=config.DOSSIER_DONNEES):
    """
    Parcourt le dossier des données brutes et ses sous-dossiers, lance l'audit
    adapté à chaque fichier et renvoie un tableau pandas (une ligne par fichier).
    """
    lignes = []
    for racine, _, fichiers in os.walk(dossier):
        for nom in sorted(fichiers):
            if nom.lower().endswith(FICHIERS_IGNORES):
                continue
            chemin = os.path.join(racine, nom)
            print(f"  audit : {os.path.relpath(chemin, dossier)}")

            # Choisir l'audit selon l'extension du fichier
            try:
                if nom.lower().endswith((".tif", ".tiff")):
                    infos = audit_raster(chemin)
                elif nom.lower().endswith(".gpkg"):
                    infos = audit_vecteur(chemin)
                elif nom.lower().endswith(".csv"):
                    infos = audit_csv(chemin)
                elif nom.lower().endswith(".zip"):
                    infos = {"format": "Archive ZIP"}
                else:
                    infos = {"format": "non pris en charge"}
            except Exception as erreur:
                # Un fichier illisible est lui-même un résultat de l'audit
                infos = {"format": "illisible", "erreur": str(erreur)[:150]}

            infos["fichier"] = nom
            infos["dossier"] = os.path.relpath(racine, dossier)
            infos["taille_Mo"] = round(os.path.getsize(chemin) / 1024 ** 2, 2)
            infos["annee"] = annee(nom)
            lignes.append(infos)

    tableau = pd.DataFrame(lignes)
    # Les colonnes d'identification en premier
    premieres = ["fichier", "dossier", "format", "taille_Mo", "annee"]
    return tableau[premieres + [c for c in tableau.columns if c not in premieres]]
