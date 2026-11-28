# Hi!ckathon #7 – AI & Democracy

Tâche 1 : prédiction de la Valence et de l'Arousal de discours parlementaires, sans labels d'entraînement, à partir des features numériques.

## Structure

```
.
├── data/             # fichiers CSV (non versionnés)
├── main.ipynb        # traitement des données, modélisation, prédictions
├── environment.yml
├── .gitignore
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

Placer les fichiers fournis par les organisateurs dans `data/`. Tout le traitement se fait dans `main.ipynb`.

## Lancement

```bash
jupyter lab main.ipynb
```

Exécuter ensuite toutes les cellules (`Run > Run All Cells`).

## Mise à jour de l'environnement

```bash
conda env update -f environment.yml --prune
```
