# Adım 1 — Problem Analizi, Matematiksel Formülasyon ve Basitleştirme (INF444)

> Bu doküman, hocanın yönergesindeki **1., 2. ve 3. gereksinimleri** (toplam 35 puan) karşılar ve 5 sayfalık Fransızca final raporunun temelini oluşturur.

---

## 1. Explication du Problème (Problemin Açıklaması)

### Objectif
Le problème de **Multi-Agent Pathfinding (MAPF)** consiste à planifier un ensemble de trajectoires sans collision pour $k$ agents évoluant simultanément dans un environnement partagé, afin que chaque agent $a_i$ rejoigne sa position cible $g_i$ à partir de sa position initiale $s_i$, tout en minimisant un coût global (le *Sum-of-Costs* ou le *Makespan*).

### Données d'entrée et résultats attendus
- **Entrées :**
  - Un graphe non orienté $G = (V, E)$ représentant les cellules libres de l'environnement (grille 2D avec obstacles).
  - Un ensemble de $k$ agents $A = \{a_1, a_2, \dots, a_k\}$.
  - Pour chaque agent $a_i$, une position de départ $s_i \in V$ et une position cible $g_i \in V$ (avec $s_i \neq s_j$ et $g_i \neq g_j$ pour tout $i \neq j$).
- **Sortie attendue :**
  - Un plan collectif $\Pi = \{p_1, p_2, \dots, p_k\}$, où chaque chemin $p_i$ mène $a_i$ de $s_i$ à $g_i$ sans aucune violation de contrainte de collision, ou la constatation qu'aucune solution n'existe dans la limite de temps allouée.

### Pourquoi ce problème est-il complexe ?
- Pour un seul agent ($k = 1$), la recherche du plus court chemin sur un graphe est polynomiale (par exemple $O((|V|+|E|)\log |V|)$ avec Dijkstra ou A\*).
- Dès que $k > 1$, le MAPF (pour la minimisation du *Makespan* ou du *Sum-of-Costs* sur un graphe général ou une grille 2D) est prouvé **NP-difficile** (Yu & LaValle, 2013).
- **Explosion combinatoire :** L'espace d'états joint est de taille $|V|^k$ et le facteur de branchement atteint $5^k$ (chaque agent ayant jusqu'à 5 actions possibles à chaque pas de temps : 4 directions cardinales + attendre). Par exemple, pour une petite grille $10 \times 10$ ($|V| \le 100$) et seulement $k = 10$ agents, l'espace d'états joint atteint $100^{10} = 10^{20}$ configurations.
- **Situations de blocage (*Deadlocks*) :** Dans les couloirs étroits ou les goulets d'étranglement, des agents se déplaçant en sens opposé peuvent se bloquer mutuellement s'ils ne coordonnent pas leurs déplacements (un agent doit parfois s'écarter ou reculer temporairement).

---

## 2. Formulation Mathématique (Matematiksel Formülasyon)

### Représentation de l'environnement et des états
- **Graphe :** $G = (V, E)$, où $V \subseteq \{0, \dots, W-1\} \times \{0, \dots, H-1\}$ est l'ensemble des cellules praticables (sans obstacle), et $(u, v) \in E$ si et seulement si $u$ et $v$ sont 4-adjacents ($\|u - v\|_1 = 1$).
- **Temps discret :** $t \in \mathbb{N} = \{0, 1, 2, \dots\}$.
- **Actions individuelles :** À chaque pas de temps $t$, un agent $a_i$ situé en $v \in V$ choisit une action $u_i^t \in \mathcal{U}(v)$ :
  $$\mathcal{U}(v) = \{\text{Haut}, \text{Bas}, \text{Gauche}, \text{Droite}, \text{Attendre}\}$$
  telle que la cellule résultante $v' \in V$ vérifie $(v, v') \in E$ ou $v' = v$.
- **État joint :** $S_t = (v_1^t, v_2^t, \dots, v_k^t) \in V^k$.
  - État initial : $S_0 = (s_1, s_2, \dots, s_k)$.
  - État but : $S_{\text{goal}} = (g_1, g_2, \dots, g_k)$.
- **Fonction de transition :** $T(S_t, \mathbf{u}_t) = S_{t+1}$, où $\mathbf{u}_t = (u_1^t, \dots, u_k^t)$ est le vecteur d'actions simultanées.

### Chemins et comportement à la cible (*Stay-at-Target*)
Un chemin pour l'agent $a_i$ est une séquence finie de sommets $p_i = (v_i^0, v_i^1, \dots, v_i^{T_i})$ telle que :
1. $v_i^0 = s_i$ et $v_i^{T_i} = g_i$,
2. $\forall t \in \{0, \dots, T_i - 1\}$, $(v_i^t, v_i^{t+1}) \in E$ ou $v_i^t = v_i^{t+1}$,
3. **Hypothèse *Stay-at-Target* :** Une fois arrivé définitivement à sa cible au temps $T_i$, l'agent reste sur $g_i$ pour tout $t \ge T_i$ ($v_i^t = g_i$) et continue d'occuper cette cellule (les autres agents ne peuvent pas la traverser). Si un agent doit temporairement quitter sa cible pour laisser passer un autre agent, $T_i$ correspond au dernier instant où il atteint $g_i$ pour y rester.

### Contraintes de collision
Un plan $\Pi = \{p_1, \dots, p_k\}$ est **valide** si et seulement s'il ne contient aucun conflit :

1. **Conflit de sommet (*Vertex Conflict*) :** Deux agents ne peuvent pas occuper la même cellule au même instant :
   $$\forall i, j \in \{1, \dots, k\} \text{ avec } i \neq j,\quad \forall t \ge 0 : \quad v_i^t \neq v_j^t$$

2. **Conflit d'arête / d'échange (*Edge / Swap Conflict*) :** Deux agents ne peuvent pas échanger leurs positions en traversant la même arête en sens opposés au même pas de temps :
   $$\forall i, j \in \{1, \dots, k\} \text{ avec } i \neq j,\quad \forall t \ge 0 : \quad \neg\big(v_i^t = v_j^{t+1} \;\land\; v_i^{t+1} = v_j^t\big)$$

### Fonctions objectif (Critères d'optimalité)
Nous évaluons la qualité d'un plan valide $\Pi$ selon deux métriques classiques de la littérature MAPF :

- **Sum of Costs (SoC) — Coût total :** Somme des temps d'arrivée individuels (objectif optimisé par notre implémentation de CBS) :
  $$J_{\text{SoC}}(\Pi) = \sum_{i=1}^{k} T_i$$

- **Makespan (MK) — Durée totale :** Instant auquel le dernier agent atteint sa cible :
  $$J_{\text{MK}}(\Pi) = \max_{1 \le i \le k} T_i$$

---

## 3. Simplification et Abstraction (Basitleştirme ve Soyutlama)

Dans le monde réel (ex. robots d'entrepôts logistiques Amazon, drones, véhicules autonomes), la planification multi-agents implique une physique continue, des incertitudes de capteurs et des tâches dynamiques. Pour rendre le problème étudiable tout en préservant son cœur algorithmique NP-difficile, nous avons défini une version simplifiée :

| Question de la consigne | Réponse pour notre modèle MAPF |
| :--- | :--- |
| **Aspects simplifiés** | L'espace continu est discrétisé en une **grille 2D** régulière ; le temps continu est discrétisé en **pas de temps unitaires** ; les déplacements sont limités aux 4 directions cardinales + l'attente. |
| **Hypothèses introduites** | Agents homogènes et ponctuels (1 cellule par agent) ; vitesse constante (1 cellule/pas) ; environnement **statique**, **déterministe** et **totalement observable** ; exécution parfaitement synchronisée ; politique *stay-at-target*. |
| **Caractéristiques essentielles conservées** | L'évitement strict des collisions (sommet et arête), la croissance exponentielle de l'espace d'états ($|V|^k$), les conflits dans les couloirs/goulets (*deadlocks*), ainsi que le compromis fondamental entre **optimalité** (CBS) et **rapidité** (Cooperative A\*). |
| **Aspects non représentés** | Cinématique réelle (accélération, inertie, rayon de braquage), mouvements diagonaux, incertitude/bruit des capteurs, pannes d'agents, obstacles mobiles et apparition continue de nouvelles tâches (*Lifelong MAPF*). |
