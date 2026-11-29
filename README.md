# Hi!ckathon #7 – AI & Democracy

**Tâche 1 :** prédire la valence et l'arousal de discours parlementaires, sans labels d'entraînement.
**Tâche 2 :** Egoras, un réseau social de débat dont le classement valorise les échanges argumentés plutôt que les plus enflammés.

## Modèles retenus (tâche 1)

| Cible | Modèle | Score leaderboard | Fichier rendu |
|---|---|---|---|
| Valence | **v3** : médiane NRC + score lexical pondéré mot à mot + marqueurs de ton, combinés dans chaque parlement | 0,42 | `results/valence_v3.csv` |
| Arousal | **v4** : un « professeur » (indice de style en rangs) entraîne un « élève » TF-IDF + Ridge sur 500 000 discours | 0,44 | `results/arousal_v4.csv` |

## Structure

```
.
├── main.ipynb        # exploration, preprocessing, valence v3 et arousal v4
├── data/             # données des organisateurs (non versionnées)
├── models/           # arousal_v4.joblib : vectoriseur TF-IDF + Ridge entraînés
├── results/          # prédictions rendues (v3, v4) et baselines médiane NRC
├── task2/            # tâche 2 : pitch, captures, documentation
├── tests/
│   ├── demo_egoras/  # maquette web d'Egoras
│   └── server_demo/  # serveur Egoras (FastAPI), voir son README
├── environment.yml
└── README.md
```

## Installation

Prérequis : Git et conda (Miniconda ou Miniforge).

```bash
git clone https://github.com/younes-oudina/hickathon-42-2026.git
cd hickathon-42-2026
conda env create -f environment.yml
conda activate hickathon
```

## Données

Placer dans `data/` les fichiers fournis par les organisateurs :

- `x_train_final.csv` : le train **complet**, avec 869 896 discours des 4 parlements (~2 Go), nécessaire pour arousal v4
- `x_test_final.csv`, `x_Italia.csv`, `y_test_zero.csv`
- `NRC-VAD-Lexicon/` : le lexique NRC VAD, avec le sous-dossier `OneFilePerLanguage/`, nécessaire pour valence v3

## Lancement

```bash
jupyter lab main.ipynb
```

| Section | Rôle | Durée |
|---|---|---|
| 1–2 | Setup, chargement des données | |
| 3 | Exploration : corrélations, sélection des variables, ACP | long sur le train complet |
| 4 | Preprocessing : imputation, centrage-réduction et ACP ajustés sur le train, appliqués au test et à Italia | |
| 5 | **Valence v3** : cellule autonome, écrit `results/valence_v3.csv` | ~2 min |
| 6.1 | **Arousal v4, entraînement** : sauvegarde `models/arousal_v4.joblib` | ~10 min, plusieurs Go de RAM |
| 6.2 | **Arousal v4, test** : écrit `results/arousal_v4.csv` | ~1 min |

Les sections 5 et 6 ne dépendent d'aucune autre cellule. Pour obtenir seulement les deux fichiers à rendre, il suffit de lancer la section 1 puis les sections 5 et 6.

Le modèle arousal v4 est déjà versionné dans `models/`, donc la cellule 6.2 peut tourner sans relancer l'entraînement. Si la mémoire manque, redémarre le kernel entre 6.1 et 6.2.

## Mise à jour de l'environnement

```bash
conda env update -f environment.yml --prune
```
