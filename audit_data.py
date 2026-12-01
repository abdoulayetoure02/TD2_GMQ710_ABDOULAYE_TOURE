"""
Audit des données fournies par la Ville de Sherbrooke.

Parcourt data/raw, décrit chaque fichier (format, SCR, emprise, résolution, bandes,
type, nombre d'entités, géométries, valeurs manquantes, doublons, ...) et enregistre
le tout dans un tableau : output/audit/audit_donnees.csv
La décision prise pour chaque fichier (retenu, corrigé, rejeté) est expliquée dans le rapport.

Utilisation (depuis la racine du dépôt) :
    python audit_data.py
"""
from src import config
from src.audit import audit_dossier


def main():
    print("Audit des données de", config.DOSSIER_DONNEES)
    tableau = audit_dossier()

    config.DOSSIER_AUDIT.mkdir(parents=True, exist_ok=True)
    chemin = config.DOSSIER_AUDIT / "audit_donnees.csv"
    # utf-8-sig : le fichier s'ouvre correctement (accents) dans Excel
    tableau.to_csv(chemin, index=False, encoding="utf-8-sig")

    print(f"\n{len(tableau)} fichiers audités.")
    print(f"\nTableau complet : {chemin}")


if __name__ == "__main__":
    main()
