# FraudShield

Détection de transactions bancaires frauduleuses. C'est un outil d'aide à l'analyse, pas un système de décision automatique.

## Équipe

- Mossab Azridou
- Anas Kokham
- Yasmina Rhari
- Abdellah Lakli

Projet encadré par la Pr. Soukaina Gouraguine, module « Développement et déploiement d'applications intelligentes ».

## Lancer l'application

Le modèle entraîné est fourni : il n'est pas nécessaire de relancer l'entraînement.

### Sous Windows

Double-cliquer sur `lancer.bat`. Au premier lancement, il installe tout ce qu'il faut, ce qui prend quelques minutes. Python 3.13 doit être installé.

### Avec Docker

```bash
docker compose up --build
```

### Sans Docker (macOS, Linux ou Windows)

Testé avec Python 3.13.

```bash
python -m venv .venv
source .venv/bin/activate        # Windows : .venv\Scripts\activate
pip install -r requirements.txt
python lancer.py
```

### Adresses

- Interface : http://localhost:8501
- Documentation interactive de l'API : http://localhost:8000/docs

## Les pages

| Page | Utilité |
|---|---|
| Alertes | Traiter les transactions les plus risquées, avec les raisons du score et une décision enregistrée |
| Analyser un fichier | Noter jusqu'à 5 000 transactions d'un fichier CSV et télécharger les résultats |
| Régler le seuil | Trouver le seuil le moins coûteux selon le prix de chaque erreur |
| Performance | Consulter les résultats du modèle et ses limites |
| Comprendre | Lire les explications en langage simple |

La liste des alertes contient 300 transactions du jeu de test, dont 10 fraudes. C'est bien plus que la réalité (0,17 %), pour que la démonstration ait des cas à montrer. La vraie réponse n'apparaît qu'après la décision.

## Architecture

```
Navigateur -> Streamlit (8501) -> FastAPI (8000) -> modèle (joblib)
                                                 -> décisions (SQLite)
```

L'interface ne charge pas le modèle. Elle passe par l'API, que d'autres applications peuvent donc utiliser de la même façon.

| Route | Rôle |
|---|---|
| `POST /predictions` | Score, niveau de risque et raisons pour une transaction |
| `POST /predictions/lot` | Scores de 1 à 5 000 transactions |
| `GET /exemples` | 30 transactions prêtes à envoyer |
| `GET /transactions` | Liste à traiter, de la plus risquée à la moins risquée |
| `GET /transactions/{id}` | Détail et explication d'une transaction |
| `PUT /transactions/{id}/decision` | Enregistre la décision, puis révèle la vraie réponse |
| `DELETE /decisions` | Efface toutes les décisions |
| `GET /indicateurs`, `GET /seuils`, `GET /reference` | Résultats, erreurs selon le seuil, valeurs habituelles |
| `GET /sante` | Vérifie que l'API et le modèle sont disponibles |

### Comment le score est expliqué

Chaque variable est remplacée à tour de rôle par sa valeur habituelle, c'est-à-dire la médiane des transactions légitimes. Si le score baisse, cette variable contribuait au risque. Les baisses ne s'additionnent pas, car plusieurs variables peuvent porter la même information.

### Niveaux de risque

L'interface affiche le score sur 100. « Risque élevé » commence au seuil du modèle (39) et « À surveiller » à 10.

Une variable absente, inconnue ou non numérique, ou un montant négatif, donne une erreur 422.

Le score n'est pas une probabilité : 80 sur 100 ne veut pas dire « 80 % de risque de fraude ».

## Tests

```bash
python -m pytest
```

Les 31 tests couvrent le nettoyage, les modèles, l'API et l'interface.

## Relancer l'entraînement

```bash
export PYTHONPATH=src            # PowerShell : $env:PYTHONPATH="src"
python -m fraudshield.train
```

Il prend environ 5 minutes sur 4 cœurs. Au premier lancement, il télécharge le jeu de données (environ 150 Mo) dans `data/`. Le modèle, les fichiers de l'application et les rapports sont remplacés.

## Données

Jeu ULB « Credit Card Fraud Detection » : transactions de cartes européennes sur deux jours de septembre 2013.

| | |
|---|---|
| Lignes brutes | 284 807 |
| Lignes après nettoyage | 275 663 |
| Fraudes après nettoyage | 473 (0,17 %) |
| Valeurs manquantes | 0 |

- `V1` à `V28` sont des composantes ACP anonymisées. Seuls `Time` et `Amount` sont lisibles.
- `Time` est exclue : c'est un compteur de secondes propre à ces deux jours.
- Les doublons sont retirés sans tenir compte de `Time`, pour qu'une même ligne ne se retrouve pas dans l'entraînement et dans le test.

## Méthode

1. 80 % des données servent à l'entraînement et 20 % au test, avec la même proportion de fraudes.
2. Les modèles sont comparés par validation croisée à 5 plis sur l'entraînement.
3. Le modèle est choisi sur l'AUC-PR, et son seuil sur le F1.
4. Le jeu de test est utilisé une seule fois, pour le modèle retenu.

L'exactitude n'est pas utilisée : un modèle qui ne signale jamais rien atteindrait 99,8 %.

## Résultats

Validation croisée :

| Modèle | AUC-PR | Précision | Rappel | F1 |
|---|---|---|---|---|
| Référence (hasard) | 0,002 | 0,002 | 1,000 | 0,003 |
| Régression logistique | 0,716 | 0,853 | 0,770 | 0,809 |
| **Forêt aléatoire** | **0,840** | 0,932 | 0,794 | 0,857 |
| Gradient boosting | 0,839 | 0,946 | 0,786 | 0,858 |

Test final de la forêt aléatoire, au seuil 0,390 : AUC-PR 0,814, précision 0,880, rappel 0,768. Sur 95 fraudes, 73 sont détectées et 22 manquées, avec 10 fausses alertes.

La forêt et le gradient boosting sont pratiquement à égalité : l'écart d'AUC-PR (0,001) ne permet pas de dire que l'un est meilleur.

## Livrables pédagogiques

- `rapport/FraudShield_rapport.pdf` : rapport du projet (version modifiable : `FraudShield_rapport.docx`)
- `presentation/FraudShield_support.pptx` : support de cours, avec des notes pour l'orateur
- `presentation/demonstration.md` : déroulé de la démonstration
- `presentation/FraudShield_demonstration.mp4` : démonstration commentée en vidéo (14 minutes)
- `tp/TP_FraudShield.ipynb` : TP guidé à compléter
- `tp/TP_FraudShield_corrige.ipynb` : corrigé exécuté, avec les explications

Pour le TP, installer `tp/requirements-tp.txt`, puis lancer `jupyter lab` depuis le dossier `tp/`.

## Limites

- Le test ne contient que 95 fraudes : quelques cas de plus ou de moins changent nettement le rappel.
- Le découpage est aléatoire et non chronologique. Il ne mesure pas la dégradation face à de nouvelles fraudes.
- Les données datent de 2013 et couvrent deux jours.
- L'API n'a pas d'authentification : elle est prévue pour une démonstration locale.
- Le seuil donne le même poids à la précision et au rappel. Une banque le fixerait selon le coût de chaque erreur.

## Fichiers

- `src/fraudshield/data.py` : chargement, nettoyage, découpage
- `src/fraudshield/models.py` : modèles, seuil, métriques
- `src/fraudshield/train.py` : analyse, comparaison, enregistrement
- `src/fraudshield/demo.py` : fichiers préparés pour l'application
- `src/fraudshield/scoring.py` : score, niveau de risque et explication
- `src/fraudshield/journal.py` : décisions enregistrées dans SQLite
- `src/fraudshield/api.py` : API FastAPI
- `src/fraudshield/interface.py`, `ui.py` : pages Streamlit et éléments communs
- `lancer.py`, `lancer.bat` : lancement de l'application
- `tests/` : tests automatiques
- `Dockerfile`, `compose.yaml` : conteneurs
- `reports/` : métriques et graphiques
- `models/fraudshield.joblib` : modèle, seuil et liste des variables (à n'ouvrir que s'il vient d'une source sûre)
