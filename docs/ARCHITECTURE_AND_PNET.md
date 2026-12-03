# Architecture & Référence Whitepaper PNet

## 1. Principe de Responsabilité Unique (SRP)

L'application applique strictement le **Single Responsibility Principle** tant au niveau logiciel qu'au niveau de l'interface utilisateur :

### Séparation Logicielle
- `core/model.py` : Modèle de graphe biparti (`PetriNet`, `PlaceNode`, `TransitionNode`, `Arc`), validation et conversion matricielle (`Pre`, `Post`, `C = Post - Pre`, `M0`).
- `core/documents.py` : `DocumentStore` et `GraphDocument` pour la gestion multi-graphes (création, ouverture JSON, navigation).
- `core/reachability.py` : `ReachabilityGraphBuilder` pour le calcul BFS du graphe des marquages accessibles depuis `M0`.
- `core/reductions.py` : Six classes indépendantes (`SubstitutablePlaceReducer`, `IdenticalPlacesReducer`, `IdentityTransitionReducer`, `IdenticalTransitionsReducer`, `SeriesPlacesReducer`, `IdentityPlaceReducer`) orchestrées par `ReductionPipeline`.
- `core/pnet_bridge.py` : `PetriNetToPNetBridge` traduisant un `PetriNet` structurel en modèle simulable `pnet.PNet`.
- `pnet/` : Implémentation autonome de la bibliothèque **PNet** (sans dépendance UI).
- `io_utils/serializer.py` : Persistance JSON et export CSV.
- `ui/` : Vues GTK4 + Cairo découpées par responsabilité (`mode_selector.py`, `workspace.py`, `matrix_workspace.py`, `dock.py`, `canvas/viewport.py`, `canvas/renderer.py`, `canvas/editor_canvas.py`, `canvas/property_popover.py`, `utilities/*`).

### Séparation UI
- **Écran 1 (`ModeSelectorView`)** : Sélection initiale du mode de création (Graphique vs Matriciel).
- **Écran 2 (`GraphicalWorkspace`)** : Toile blanche dédiée au dessin spatial, accompagnée du **dock noir pur centré en bas** (`BlackBottomDock`) et du **bouton Utilities en bas à gauche au même niveau** (`UtilitiesButton`).
- **Écran 3 (`MatrixWorkspace`)** : Vue matricielle pleine page sur fond blanc avec dock noir inférieur (`+ Place`, `− Place`, `+ Transition`, `− Transition`, `Voir en Graphe`) et le même bouton **Utilities** en bas à gauche (incluant la navigation entre graphes ouverts sous un dossier lorsqu'il y en a plus de 2).

---

## 2. Référence au Whitepaper PNet

### Citation
> **Zhu En Chay, Bing Feng Goh, & Maurice HT Ling.**  
> *"PNet: A Python Library for Petri Net Modeling and Simulation."*  
> Colossus Technologies LLP, Republic of Singapore; Singapore Institute of Technology; School of BioSciences, The University of Melbourne, Australia.  
> Incorporé dans **COPADS** : <https://github.com/mauriceling/copads>

### Correspondance avec le Whitepaper
Le module `pnet/engine.py` implémente les 5 étapes décrites dans la Section 2 du whitepaper :
1. **Instanciation** : `net = pnet.PNet()`
2. **Ajout des places** : `net.add_places(name, {'token': count})` ainsi que la place spéciale `ouroboros` fournissant une source/puits infini de jetons `'U'`.
3. **Ajout des règles de transition** via `net.add_rules(rule_name, rule_type, rules)` :
   - `step` : transfert fixe à chaque pas de temps.
   - `ratio` : transfert proportionnel contrôlé par une condition logique et une valeur de repli.
   - `delay` : transfert périodique à intervalle régulier.
   - `incubate` : attente d'un compteur de temps tant que les conditions sont vérifiées avant transfert complet.
   - `function` : fonction Python utilisateur `f(places) -> float` pour des lois complexes ou de type EDO.
4. **Simulation temporelle** :
   - `net.simulate(length_of_simulation, timestep, report_frequency)` (en mémoire).
   - `net.simulate_yield(length_of_simulation, timestep)` (générateur économe en mémoire).
5. **Rapport & Export CSV** : `net.report_tokens([snapshot])`.

### Exemples du Whitepaper Inclus (`pnet/examples.py`)
- **Exemple 1 — Bread Baking (Appendix A)** : mélange de farine, eau, sucre et levure (`step` & `delay`), levage en deux étapes (`incubate`), cuisson (`ratio`), transfert et refroidissement (`function`).
- **Exemple 2 — Modèle Épidémiologique SIRS (Appendix B)** : conversion d'équations différentielles ordinaires (EDO) vers PNet à l'aide de règles `function`.
