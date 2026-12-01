"""
Modules du TD2 GMQ 710 : audit des données et indicateur de volume de végétation.

Correctif technique : sur certains postes, une autre installation SIG (PostGIS, QGIS...)
définit les variables PROJ_LIB / PROJ_DATA / GDAL_DATA. rasterio lit alors une base de
projections qui n'est pas la sienne (erreur « proj.db ... another PROJ installation »).
On retire ces variables avant d'importer rasterio, qui utilise alors ses propres fichiers.
"""
import os

for variable in ("PROJ_LIB", "PROJ_DATA", "GDAL_DATA"):
    os.environ.pop(variable, None)
