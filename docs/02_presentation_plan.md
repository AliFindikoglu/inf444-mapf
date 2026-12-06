# Plan de Présentation INF444 — MAPF (10–12 minutes, en français)

> **Format :** 4 étudiants, 10 à 12 minutes au total (~2.5–3 min par personne) + questions sur l'ensemble du projet.

---

## Répartition Suggérée des Rôles (4 Membres)

### 1. Membre 1 (~2 min 30) — Problème, Complexité et Formulation Mathématique
- **Introduction :** Qu'est-ce que le MAPF ? (Exemples concrets : robots d'entrepôts, drones).
- **Pourquoi c'est difficile ?** 1 agent = polynomial (A\*), mais $k$ agents = **NP-difficile** ; explosion $|V|^k$ et facteur de branchement $5^k$ ; situations de *deadlock* dans les couloirs.
- **Formulation :** Graphe $G=(V,E)$, temps discret, 5 actions (`WAIT`), politique *stay-at-target*, équations de **Vertex Conflict** et **Edge Conflict**, métriques **Sum of Costs (SoC)** et **Makespan**.
- **Simplification :** Tableau des hypothèses (ce qui est simplifié vs ce qui est conservé).

### 2. Membre 2 (~3 min) — Techniques d'IA : Space-Time A\*, Cooperative A\* et CBS
- **Base commune :** Différence entre A\* classique $(x,y)$ et **Space-Time A\*** $(x,y,t)$ avec action `WAIT`.
- **Heuristiques admissibles :** Manhattan vs **True-Distance (BFS)** précalculé (contourne les murs tout en garantissant l'optimalité).
- **Cooperative A\* (Prioritized Planning) :** Planification séquentielle + table de réservation. Très rapide ($k$ appels A\*), mais **ni optimal ni complet**.
- **Conflict-Based Search (CBS) :** Deux niveaux — Haut niveau (**Arbre de Contraintes CT**, Best-First sur SoC) et Bas niveau (Space-Time A\*). Expliquer rapidement l'exemple du couloir (`Narrow Corridor`, 8 nœuds CT) et l'amélioration **CAT** (Conflict Avoidance Table).

### 3. Membre 3 (~3 min) — Démonstration Live de l'Application Pygame
Lancer `python3 main.py` et montrer **4 moments forts en 3 minutes** :
1. **Scénario `1. Corridor (Swap)` — Comprendre CBS visuellement :**
   - Montrer d'abord **`Naive (Conflicts)`** et avancer pas-à-pas (`→`) jusqu'au moment de la **`COLLISION !`** en `(2,3)`.
   - Passer en **`CBS (Optimal)`**, cliquer sur **`CT Graph (G)`** pour afficher **l'arbre binaire complet (8 nœuds ouverts / 15 générés)** avec la branche verte **`★ OPTIMAL!`** et les contraintes `No A1@(2,3) t3`.
2. **Scénario `2. Priority Trap` — Complétude de CBS vs Échec de Coop. A\* :**
   - Cliquer `Coop. A*` $\to$ Montrer le bandeau rouge **`COOPERATIVE A* FAILED`** (blocage de priorité).
   - Cliquer `CBS (Optimal)` puis appuyer sur **`G`** $\to$ Montrer la **colonne vertébrale gagnante** (pourquoi la branche droite `N2`, pourtant moins chère au début, est *pruned* avec 6 sous-nœuds tandis que la branche gauche trouve la solution optimale `SoC = 11`).
3. **Scénario `5. Warehouse (8)` — Explorateur Dépliable & Mode Focalisation :**
   - En **`Coop. A*` → `Summary`**, déplier (`▶`) l'agent **`P5 A4`** pour montrer sa trace décisionnelle pas-à-pas (`WAIT`, `YIELD goal to A0`, `GOAL LOCK`).
   - En **`CBS (Optimal)` → `Branch`**, cliquer sur **`Step 3 [N9]`** pour montrer le mode **focalisation (spotlight)** sur les deux agents en conflit, puis déplier (`▶`) un nœud pour voir le détour (`DETOUR`) de l'agent replanifié.
4. **Interaction Libre en Direct :**
   - **Glisser-déposer un agent (`Ai`) ou une cible (`Gi`, clic droit)**, ajouter un mur par clic sur la grille ou cliquer **`+ Agent`** pour prouver le recalcul instantané en direct !

### 4. Membre 4 (~2 min 30) — Évaluation Expérimentale, Limites et Conclusion
- **Validation :** 0 violation de contrainte sur toutes les solutions produites.
- **Courbes de passage à l'échelle (Fig. 2 & 3) :** Jusqu'à $k=8$ agents, 100% de succès pour les deux ; à $k=14$, CBS tombe à $58.3\%$ (timeout $2$~s) alors que Cooperative A\* reste à $\sim 6$~ms.
- **Qualité (Fig. 4) :** CBS obtient systématiquement un meilleur SoC (écart croissant avec $k$).
- **Ablation Heuristique (Fig. 5) :** À $20\%$ d'obstacles, *True-Distance (BFS)* réduit les états explorés par **4.2×** et le temps par **2.4×**.
- **Limites & Conclusion :** Compromis optimalité vs scalabilité, limites de CBS sur les goulets (*Bottleneck* +6 agents $\to$ explosion symétrique), ouverture vers **ECBS** (Enhanced CBS) et transparence sur l'usage des outils d'IA.

---

## Questions Probables du Professeur (et Réponses Clés)

1. **« Pourquoi votre heuristique BFS (True-Distance) ne casse-t-elle pas l'optimalité de CBS ? »**
   - *Réponse :* Parce que la distance BFS d'un agent seul est toujours inférieure ou égale à sa distance réelle en présence d'autres agents ($h_{\text{BFS}}(v) \le h^*(v)$). Elle est donc **admissible et cohérente**.
2. **« Pourquoi CBS est-il garanti optimal pour le Sum-of-Costs ? »**
   - *Réponse :* À chaque conflit, au moins l'un des deux agents ne peut pas occuper la cellule/arête à cet instant, donc le branchement binaire n'exclut aucune solution valide. Comme l'arbre CT est exploré par *Best-First Search* sur le SoC croissant, le premier nœud sans conflit extrait est garanti de coût minimal.
3. **« Pourquoi avez-vous eu un timeout de CBS sur le goulet avec 6 agents ? »**
   - *Réponse :* C'est le phénomène d'explosion combinatoire due aux symétries dans un passage d'une seule cellule : de nombreuses branches de l'arbre CT testent des ordres de passage équivalents de même coût avant de pouvoir prouver l'optimalité.
4. **« Pourquoi la table CAT ne nuit-elle pas à l'optimalité ? »**
   - *Réponse :* Dans la file de priorité de Space-Time A\*, la clé principale reste $f = g + h$. Le nombre de conflits CAT n'intervient qu'en **second critère (tie-breaking)** entre des chemins de même coût optimal $f$.
