"""Single-responsibility Documentation & PNet Whitepaper Reference dialog."""

from __future__ import annotations

from typing import Optional

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk

DOCS_TEXT = """Mini-Projet Module SVS — Réduction et Analyse des Réseaux de Petri
Université Constantine 2 - Abdelhamid Mehri | Master 2 ILSI

1. Saisie du Réseau de Petri
   • Mode Graphique : Dessin interactif sur toile blanche avec zoom/pan type Figma
     (Molette / Pinch / Ctrl+Molette pour zoomer, Espace+Glisser ou outil Main pour naviguer).
   • Mode Matriciel : Édition directe des matrices Pre, Post, Incidence (C = Post − Pre) et M0.

2. Graphe des Marquages Accessibles
   • Exploration BFS depuis le marquage initial M0.
   • Détection des blocages (deadlocks) et des témoins de non-bornitude (explosion combinatoire).
   • Comparaison directe avant et après réduction.

3. Six Techniques de Réduction Implémentées
   (1) Place Substituable : fusion de transitions en série (t1 -> p1 -> t2).
   (2) Places Identiques : fusion de places parallèles (mêmes entrées/sorties/poids/M0).
   (3) Transition Identité : suppression d'une transition neutre (Pre = Post).
   (4) Transitions Identiques : suppression d'un doublon de transition.
   (5) Fusion de Places en Série : p1 -> t1 -> p2 via transition stricte de poids 1.
   (6) Place Identité : suppression d'une place auto-bouclée autour d'une transition.

4. Référence Whitepaper — PNet (Moteur de Simulation Python Pur)
   Zhu En Chay, Bing Feng Goh, and Maurice HT Ling,
   "PNet: A Python Library for Petri Net Modeling and Simulation",
   Colossus Technologies LLP / Singapore Institute of Technology / University of Melbourne,
   incorporé dans COPADS (https://github.com/mauriceling/copads).

   • API PNet implémentée fidèlement : PNet(), add_places(), place spéciale infinie
     'ouroboros' (jetons 'U'), add_rules() avec les 5 types de règles ('step', 'ratio',
     'delay', 'incubate', 'function'), simulate(), simulate_yield(), et report_tokens().
   • Exemples du whitepaper inclus dans l'utilitaire Simulation PNet :
     - Bread Baking (Appendix A)
     - Modèle Épidémiologique SIRS (Appendix B)
"""


class DocsWindow(Gtk.Window):
    """Displays the project reference and PNet whitepaper citation."""

    def __init__(self, parent: Optional[Gtk.Window]) -> None:
        super().__init__(
            title="Documentation & Référence Whitepaper PNet",
            transient_for=parent,
            modal=False,
        )
        self.set_default_size(720, 560)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        box.set_margin_top(16)
        box.set_margin_bottom(16)
        box.set_margin_start(18)
        box.set_margin_end(18)

        scroll = Gtk.ScrolledWindow()
        scroll.set_vexpand(True)
        tv = Gtk.TextView()
        tv.set_editable(False)
        tv.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        tv.set_left_margin(10)
        tv.set_right_margin(10)
        tv.set_top_margin(10)
        tv.set_bottom_margin(10)
        tv.get_buffer().set_text(DOCS_TEXT)
        scroll.set_child(tv)
        box.append(scroll)

        close_btn = Gtk.Button(label="Fermer")
        close_btn.set_halign(Gtk.Align.END)
        close_btn.connect("clicked", lambda _b: self.close())
        box.append(close_btn)

        self.set_child(box)
