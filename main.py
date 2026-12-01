"""
Programme principal

Mon objectif est de calculer le volume de végétation
par cellule de 50 m dans l'arrondissement des Nations
et d'identifier la rue la plus agréable.

J'ai organisé mon travail en quatre étapes :

1. Audit : je vérifie les fichiers disponibles.
2. Ingestion : je lis, nettoie, reprojette et découpe
les données.
3. Traitement : je calcule le NDVI, la hauteur et
le volume de végétation par cellule de 50 m.
4. Analyse : je détermine la rue la plus agréable,
je valide les résultats et je produis les cartes.

Pour exécuter le programme :
python audit_data.py
python main.py

Les paramètres sont définis dans src/config.py.
Les résultats sont enregistrés dans le dossier output/.
"""

from src import config
from src import ingestion, traitement, analyse


def main():
    # ------------------------------------------------------------------
    print("2. INGESTION : lecture des données retenues par l'audit")
    # ------------------------------------------------------------------
    zone = ingestion.lire_zone_etude()
    transform, forme = ingestion.lire_grille_reference()
    batiments = ingestion.lire_batiments(zone)
    segments = ingestion.lire_rues(zone)
    mns, mnt = ingestion.lire_hauteurs()
    rouge, pir, transform_s2, scr_s2 = ingestion.lire_sentinel()

    # ------------------------------------------------------------------
    print("\n3. TRAITEMENT : calcul de l'indicateur")
    # ------------------------------------------------------------------
    masque_bat = traitement.masque_batiments(batiments, transform, forme)
    ndvi = traitement.calculer_ndvi(rouge, pir, transform_s2, scr_s2, transform, forme)
    hauteur = traitement.calculer_hauteur(mns, mnt, transform)
    valide, vegetation, volume = traitement.masque_et_volume(ndvi, hauteur, masque_bat, transform)
    grille = traitement.volume_par_cellule(zone, transform, valide, vegetation, volume)

    # ------------------------------------------------------------------
    print("\n4. ANALYSE : rue la plus agréable, validation et cartes")
    # ------------------------------------------------------------------
    rues = analyse.construire_rues(segments)
    rues = analyse.indice_rues(rues, config.DOSSIER_INTERMEDIAIRES / "volume_pixel_2m.tif")
    analyse.valider_avec_couverture(grille)
    analyse.carte_volume(grille, zone)
    analyse.carte_rues(rues, zone)

    print(f"\nTerminé. Résultats dans {config.DOSSIER_SORTIES}")


if __name__ == "__main__":
    main()
