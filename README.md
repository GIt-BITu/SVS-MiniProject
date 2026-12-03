# SVS Mini-Projet — Réduction et Analyse des Réseaux de Petri

Application Python (GTK4 + Cairo) dédiée à la modélisation, l'analyse par graphe des marquages accessibles, la réduction structurelle et la simulation temporelle des Réseaux de Petri, réalisée pour le **Module SVS (Master 2 ILSI — Université Constantine 2 - Abdelhamid Mehri)**.

---

## Référence Whitepaper PNet

L'application intègre un moteur pur Python `pnet/` basé sur le whitepaper :

> **Chay, Z. E., Goh, B. F., & Ling, M. H. T.**  
> *"PNet: A Python Library for Petri Net Modeling and Simulation"*  
> Colossus Technologies LLP / Singapore Institute of Technology / School of BioSciences, The University of Melbourne  
> Incorporé dans **COPADS** : https://github.com/mauriceling/copads

Voir [docs/ARCHITECTURE_AND_PNET.md](docs/ARCHITECTURE_AND_PNET.md) pour les détails complets sur l'implémentation PNet, les 5 types de règles (`step`, `ratio`, `delay`, `incubate`, `function`), la place infinie `ouroboros`, et les exemples de référence (Bread Baking & SIRS).

---

## Fonctionnalités Principales

1. **Choix du mode de saisie (Partie 1)** :
   - **Éditeur Graphique** : toile blanche interactive avec zoom/pan fluide type Figma (molette / pinch / `Ctrl+Molette`, `Espace+Glisser`, bouton central), dock noir pur centré en bas de l'écran et bouton **Utilities** en bas à gauche au même niveau.
   - **Représentation Matricielle** : saisie des places, transitions, matrices `Pre`, `Post`, calcul en direct de la matrice d'incidence `C = Post − Pre`, et marquage initial `M0`.
2. **Graphe des Marquages Accessibles (Partie 2)** :
   - Génération BFS depuis `M0` avec détection des blocages (deadlocks) et détection de non-bornitude / explosion combinatoire.
   - Visualisation interactive du graphe et comparaison avant/après réduction + export CSV.
3. **Six Techniques de Réduction (Partie 3)** :
   - *Place Substituable* (Fusion de transitions en série)
   - *Places Identiques* (Fusion de places en parallèle)
   - *Transition Identité* (Suppression de transition neutre)
   - *Transitions Identiques* (Suppression de doublon)
   - *Fusion de Places en Série*
   - *Place Identité* (Suppression de place auto-bouclée)
4. **Simulation Temporelle PNet** :
   - Pont vers `pnet.PNet` pour simuler le réseau courant ou les exemples du whitepaper (`Bread Baking`, `SIRS`) via `simulate()` et `simulate_yield()` avec tracé graphique et export CSV.

---

## Environnement, Lancement & Tests

### Configuration de l'environnement virtuel
```bash
python3 -m venv --system-site-packages .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### Lancer l'application
```bash
.venv/bin/python main.py
```

### Exécuter les tests unitaires
```bash
.venv/bin/python -m unittest discover -s tests -v
```
