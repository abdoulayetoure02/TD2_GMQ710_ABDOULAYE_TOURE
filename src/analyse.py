"""
Étape 4 : Analyse des résultats

A. Identification de la rue la plus agréable

Je regroupe les tronçons continus qui portent le même
nom pour éviter de mélanger des rues éloignées.
Je crée ensuite une zone tampon de 15 m autour
des rues et je calcule le volume de végétation.
Je divise ce volume par la superficie du tampon
pour pouvoir comparer les rues de différentes longueurs.

B. Validation des résultats

J'utilise la couverture terrestre de 2020 (NALCMS, 30 m)
pour vérifier la cohérence de mes résultats.
Je m'attends à obtenir des volumes de végétation
plus élevés en forêt que dans les zones urbaines
ou les surfaces d'eau.

C. Production des cartes

Je génère automatiquement deux cartes au format PNG
pour visualiser les résultats.
J'utilise la méthode des seuils naturels de Jenks
avec 5 classes, comme dans QGIS.
Les cartes finales du rapport sont réalisées dans QGIS.
"""
# L'IA m'a aidé dans la réalisation des fonctions suivantes :
# construire_rues, indice_rues, valider_avec_couverture,
# habillage et carte_rues.
# La fonction carte_volume a été réalisée sans l'aide de l'IA.

import numpy as np
import shapely
import rasterio
from rasterio.mask import mask
import matplotlib
matplotlib.use("Agg")     # dessine dans un fichier, sans ouvrir de fenêtre
import matplotlib.pyplot as plt

from src import config
from src.outils import trouver


# ===========================================================================
# A. Rue la plus agréable
# ===========================================================================
def construire_rues(segments):
    """
    Rues de la zone : tronçons continus de même nom, d'au moins LONGUEUR_MIN_RUE mètres.
    Les segments viennent de ingestion.lire_rues (déjà reprojetés et découpés).
    """
    # Regrouper par nom, relier les segments qui se touchent, puis séparer les tronçons
    par_nom = segments.dissolve(by="name", as_index=False)
    par_nom["geometry"] = [shapely.line_merge(g) for g in par_nom.geometry]
    rues = par_nom.explode(index_parts=False).reset_index(drop=True)
    print(f"  noms de rue : {len(par_nom)} ; tronçons continus : {len(rues)}")

    rues["longueur_m"] = rues.length.round(1)
    rues = rues[rues["longueur_m"] >= config.LONGUEUR_MIN_RUE].reset_index(drop=True)
    rues["rue_id"] = range(1, len(rues) + 1)
    print(f"  rues de {config.LONGUEUR_MIN_RUE} m ou plus : {len(rues)}")
    return rues[["rue_id", "name", "road_class", "longueur_m", "geometry"]]


def indice_rues(rues, chemin_volume):
    """
    Pour chaque rue : volume de végétation dans un tampon de TAMPON_RUE mètres,
    surface du tampon couverte par des données, et indice (m³/m²).
    """
    # Tampon de 15 m ; 8 segments par quart de cercle, comme dans QGIS
    tampons = rues.geometry.buffer(config.TAMPON_RUE, 8)

    volumes, surfaces = [], []
    with rasterio.open(chemin_volume) as src:
        surface_pixel = abs(src.transform.a * src.transform.e)
        for tampon in tampons:
            # Pixels dont le centre est dans le tampon (les autres deviennent NaN)
            extrait, _ = mask(src, [tampon], crop=True, nodata=np.nan)
            pixels = extrait[0]
            valides = np.isfinite(pixels)                  # on ignore les pixels sans donnée
            volumes.append(float(pixels[valides].sum()))
            surfaces.append(int(valides.sum()) * surface_pixel)

    rues = rues.copy()
    rues["volume_m3"] = [round(v, 1) for v in volumes]
    rues["surface_m2"] = surfaces
    rues["indice_m3_m2"] = (rues["volume_m3"] / rues["surface_m2"]).round(3)
    rues = rues.sort_values("indice_m3_m2", ascending=False).reset_index(drop=True)

    # Résultats : toutes les rues, et la meilleure rue résidentielle (classe « local »)
    meilleure = rues.iloc[0]
    residentielle = rues[rues["road_class"] == "local"].iloc[0]
    print(f"  rue la plus agréable : {meilleure['name']} ({meilleure['road_class']}, "
          f"{meilleure['longueur_m']:.0f} m) : {meilleure['indice_m3_m2']:.1f} m³/m²")
    print(f"  meilleure rue résidentielle : {residentielle['name']} "
          f"({residentielle['longueur_m']:.0f} m) : {residentielle['indice_m3_m2']:.1f} m³/m²")

    rues.to_file(config.DOSSIER_RESULTATS / "rues_indice_vegetation.gpkg")
    rues.drop(columns="geometry").to_csv(
        config.DOSSIER_RESULTATS / "classement_rues.csv", index=False, encoding="utf-8-sig")
    return rues


# ===========================================================================
# B. Validation avec la couverture terrestre
# ===========================================================================
# Légende de la couverture terrestre de l'Amérique du Nord (NALCMS)
CLASSES = {
    1: "Forêt de conifères tempérée ou subpolaire",
    2: "Forêt de conifères de la taïga subpolaire",
    5: "Forêt de feuillus tempérée ou subpolaire",
    6: "Forêt mixte",
    8: "Arbustaie tempérée ou subpolaire",
    10: "Prairie tempérée ou subpolaire",
    14: "Milieu humide",
    15: "Terre cultivée",
    16: "Terrain stérile",
    17: "Zone urbaine et bâtie",
    18: "Eau",
}


def valider_avec_couverture(grille):
    """
    Compare le volume moyen par cellule selon la classe de couverture terrestre.
    On n'utilise que les cellules complètes (2 500 m² de données) pour comparer
    des cellules de même taille. Retourne le tableau de synthèse.
    """
    completes = grille[grille["surface_donnees_m2"] == config.TAILLE_CELLULE ** 2].copy()
    centres = [(p.x, p.y) for p in completes.geometry.centroid]

    # Classe de couverture au centre de chaque cellule (la couverture est en EPSG:3979)
    with rasterio.open(trouver(config.FICHIER_COUVERTURE)) as src:
        completes["classe"] = [int(valeur[0]) for valeur in src.sample(centres)]
    completes = completes[completes["classe"] != 0]            # 0 = pas de donnée

    synthese = (
        completes.groupby("classe")
        .agg(nb_cellules=("volume_m3", "size"),
             volume_moyen_m3=("volume_m3", "mean"),
             volume_median_m3=("volume_m3", "median"),
             part_veg_moyenne_pct=("part_veg_pct", "mean"))
        .round(1)
        .reset_index()
    )
    synthese.insert(1, "nom_classe", synthese["classe"].map(CLASSES).fillna("autre"))
    synthese = synthese.sort_values("volume_moyen_m3", ascending=False)

    print(synthese.to_string(index=False))
    synthese.to_csv(config.DOSSIER_RESULTATS / "validation_couverture.csv",
                    index=False, encoding="utf-8-sig")
    return synthese


# ===========================================================================
# C. Cartes
# ===========================================================================
def habillage(ax, titre, sous_titre):
    """Titre, flèche du nord, barre d'échelle de 2 km et source : les éléments d'une carte."""
    ax.set_title(f"{titre}\n{sous_titre}", fontsize=14, loc="left")
    ax.set_axis_off()

    # Flèche du nord (en haut à droite)
    ax.annotate("N", xy=(0.95, 0.95), xytext=(0.95, 0.86), xycoords="axes fraction",
                ha="center", fontsize=13, fontweight="bold",
                arrowprops=dict(facecolor="black", width=4, headwidth=12))

    # Barre d'échelle de 2 km (en bas à gauche) ; les coordonnées sont en mètres
    xmin, xmax = ax.get_xlim()
    ymin, ymax = ax.get_ylim()
    x0, y0 = xmin + 0.04 * (xmax - xmin), ymin + 0.04 * (ymax - ymin)
    ax.plot([x0, x0 + 2000], [y0, y0], color="black", linewidth=4)
    ax.text(x0 + 1000, y0 + 0.015 * (ymax - ymin), "2 km", ha="center", fontsize=10)

    plt.figtext(0.01, 0.01,
                "Sources : HRDEM 2 m (RNCan), Sentinel-2 2025, bâtiments et rues fournis par la Ville "
                f"de Sherbrooke. Projection : {config.SCR}. Réalisation : {config.AUTEUR}, "
                f"GMQ 710, {config.DATE}.", fontsize=8, color="dimgray")


def carte_volume(grille, zone):
    """Carte du volume de végétation par cellule de 50 m."""
    fig, ax = plt.subplots(figsize=(11.7, 8.3))
    grille.plot(ax=ax, column="volume_m3", cmap="Greens", scheme="NaturalBreaks", k=5,
                edgecolor="none", legend=True,
                legend_kwds={"title": "Volume (m³ par cellule de 50 m)", "loc": "lower right",
                             "fmt": "{:,.0f}"})
    zone.boundary.plot(ax=ax, color="red", linewidth=1.2)
    habillage(ax, "Volume de végétation par cellule de 50 m",
              "Arrondissement des Nations, Sherbrooke")
    chemin = config.DOSSIER_CARTES / "carte_volume_vegetation.png"
    chemin.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(chemin, dpi=200, bbox_inches="tight")
    plt.close(fig)
    print(f"  carte : {chemin.name}")


def carte_rues(rues, zone):
    """Carte de l'indice de végétation des rues, avec les deux rues retenues mises en évidence."""
    fig, ax = plt.subplots(figsize=(11.7, 8.3))
    zone.boundary.plot(ax=ax, color="red", linewidth=1.2)
    rues.plot(ax=ax, column="indice_m3_m2", cmap="YlGn", scheme="NaturalBreaks", k=5,
              linewidth=1.2, legend=True,
              legend_kwds={"title": "Indice (m³ de végétation par m²)", "loc": "lower right",
                           "fmt": "{:.1f}"})

    # La rue la plus agréable (rouge) et la meilleure rue résidentielle (bleu)
    meilleure = rues.iloc[[0]]
    residentielle = rues[rues["road_class"] == "local"].iloc[[0]]
    for rue, couleur in ((meilleure, "red"), (residentielle, "blue")):
        rue.plot(ax=ax, color=couleur, linewidth=4)
        point = rue.geometry.iloc[0].interpolate(0.5, normalized=True)
        ax.annotate(rue["name"].iloc[0], xy=(point.x, point.y), xytext=(8, 8),
                    textcoords="offset points", fontsize=10, fontweight="bold", color=couleur,
                    bbox=dict(boxstyle="round", facecolor="white", alpha=0.8))

    habillage(ax, "Indice de végétation des rues",
              "Rue la plus agréable de l'arrondissement des Nations (tampon de 15 m)")
    chemin = config.DOSSIER_CARTES / "carte_indice_rues.png"
    fig.savefig(chemin, dpi=200, bbox_inches="tight")
    plt.close(fig)
    print(f"  carte : {chemin.name}")
