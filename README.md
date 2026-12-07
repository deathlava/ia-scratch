# 🤖 IA apprend à jouer — style Code BH

Un projet **Scratch** (fait maison, sans extension) où une population d'**IA** très
cons au départ apprend toute seule, par **générations successives** et par
**récompenses**, à franchir un parcours d'obstacles — comme dans les vidéos de
[Code BH](https://www.youtube.com/@codebh).

C'est un **platformeur à niveaux auto-générés** avec un **monde statique** : à chaque
génération, le niveau est généré tout seul **une seule fois** (obstacles immobiles,
cactus géants, îles flottantes à des hauteurs aléatoires) et **tous les bots courent
exactement le même niveau**. Ce sont **les IA qui se déplacent elles-mêmes** : elles
courent vers la droite, **reculent à gauche** pour prendre de l'élan, sautent par-dessus
les obstacles et peuvent atterrir sur les plateformes. Le niveau change dès que
**tous les bots sont morts ou ont franchi la ligne d'arrivée** (à droite de l'écran).

## ▶️ Comment ouvrir le jeu

1. Va sur [scratch.mit.edu](https://scratch.mit.edu/projects/editor/)
2. **Fichier → Charger depuis votre ordinateur**
3. Choisis le fichier `ia_apprend_jouer_code_bh.sb3`
4. Nomme le projet **« IA apprend jouer »** dans Scratch
5. Clique sur **🟢 (drapeau vert)** : le **menu principal** s'ouvre avec trois boutons :
   - **▶ JOUER** : lance l'évolution immédiatement (aucune question)
   - **⚙ OPTIONS** : règle tes contraintes (population, mutation, vitesse, intervalle)
   - **📊 STATS** : écran de statistiques dédié, avec le bouton **◀ MENU** pour revenir

💡 **Astuce évolution rapide** : maintiens **Maj (Shift)** en cliquant sur le drapeau vert →
mode turbo, les générations défilent beaucoup plus vite.

## 🖼️ Les 3 écrans

- **Menu principal** (ciel étoilé, lune et montagnes) : boutons **▶ JOUER**, **⚙ OPTIONS** et **📊 STATS**
- **Jeu** : ciel ensoleillé, montagnes, **nuages qui défilent**, **îles flottantes
  générées automatiquement**, HUD en haut à gauche (niveau, génération, record, vivants,
  vitesse) et **◀ MENU** pour interrompre
- **📊 Statistiques** : **graphique** (courbe de la récompense de la meilleure IA,
  génération après génération, dessinée point par point) + tous les compteurs

## ⚙️ Les contraintes (bouton ⚙ OPTIONS)

Le jeu pose 4 questions (**Entrée** = valeur inchangée) :

| Réglage | Rôle | Limites |
|---|---|---|
| **Population d'IA** | nombre d'IA testées par génération | 5 à 50 (défaut 20) |
| **Mutation ±** | amplitude du hasard autour des meilleurs gènes | 2 à 40 (défaut 20) |
| **Vitesse de départ** | vitesse de course des bots | 4 à 10 (défaut 6) |
| **Intervalle des vagues** | (réservé, sans effet sur le monde statique) | 1 à 3 (défaut 1.5) |

## 📈 Les niveaux auto-générés

Le jeu monte tout seul de niveau quand les IA deviennent trop fortes : dès que la
meilleure IA franchit la ligne d'arrivée avec **plus de points que 1 + niveau**, le
niveau augmente avec une bannière **⭐ NIVEAU SUPÉRIEUR !**, et :

- la **vitesse** gagne +0,3 (en plus des +0,2 par génération, plafond 12)
- au **niveau 2+** : obstacles **gros** (cactus 30 % plus grands) apparaissent
- au **niveau 3+** : parcours plus variés (types d'obstacles mélangés)

Chaque niveau est **tiré au hasard une seule fois** au début de la génération : type
d'obstacle, position fixe de chaque événement (répartis sur l'écran), taille des cactus,
hauteur des îles. **Rien ne bouge** : les obstacles restent à leur place toute la
génération (sélection équitable — tout le monde court le même monde fixe). Le niveau se
termine quand **tous les bots sont morts** ou que **le dernier a franchi la ligne
d'arrivée** — puis un nouveau niveau est généré, avec de plus en plus d'événements
(4 + niveau, plafond 8) et des bots plus rapides.

## 📊 Les stats (avec graphique !)

L'écran 📊 affiche une **courbe dessinée automatiquement** : un point orange par
génération, dont la hauteur = la **récompense** gagnée par la meilleure IA (les 30
dernières générations). Quand la courbe monte, les bots progressent ; quand elle se
stabilise en haut, ils ont « compris ». La courbe se met à jour toute seule, même quand
l'écran Stats reste ouvert pendant l'évolution.

Compteurs affichés :

- **niveau** : difficulté actuelle (monte tout seul)
- **génération** : numéro de la génération en cours
- **record** : meilleure récompense jamais atteinte
- **vivants** : IA encore en vie dans la génération
- **gène du meilleur** : la distance de saut de la meilleure IA — c'est LE chiffre à
  regarder : quand il se stabilise, l'IA a « compris »
- **gène recul** : de combien la meilleure IA recule avant de sauter (prise d'élan)
- **vitesse** : vitesse de course des bots
- **population / mutation / intervalle** : tes réglages

## 🎁 Le système de récompense

Chaque IA gagne des **récompenses** pendant sa vie, et c'est ça qui guide l'évolution :

| Événement | Récompense | Effet visuel |
|---|---|---|
| Elle dépasse un obstacle | **+1** | pop-up **+1 ⭐** doré |
| Elle franchit la ligne d'arrivée | **+20** | bannière **🏁 ARRIVÉE +20 !** |
| Elle meurt sur un obstacle | **−1** | croix **✗** rouge |

À la fin de chaque génération, la récompense de la meilleure IA est ajoutée à la
courbe du graphique, et ses 2 gènes servent de modèle à la génération suivante.

## 🧠 Comment ça marche (les bots deviennent forts)

Chaque IA possède **2 gènes** :

- **gène saut** : la distance à laquelle elle décide de sauter devant l'obstacle le plus proche
- **gène recul** : si l'obstacle est encore plus près, elle **recule à gauche** d'abord
  (prise d'élan) avant de sauter

- **Génération 1** : tous les gènes sont **aléatoires** → les bots sont très cons,
  la plupart foncent dans le premier obstacle. 😵
- Chaque bot accumule sa **récompense** : +1 par obstacle dépassé, +20 à l'arrivée,
  −1 s'il meurt. 🎁
- Quand toutes sont mortes ou arrivées : le programme prend les gènes des bots avec la
  **meilleure récompense** et crée une nouvelle population = `meilleurs gènes ± mutation`
  (**sélection naturelle + mutation**).
- La **vitesse augmente** à chaque génération et le **niveau monte** quand le record
  s'améliore → les bots doivent continuer à s'adapter.

Au bout de quelques générations (passe en turbo !), les gènes se stabilisent et toute la
population enchaîne sauts et prises d'élan — les bots cons sont devenus des champions. 📈

## 🔧 Pour bidouiller (ouvre les blocs !)

- `Stage` : le menu, les réglages, la boucle des générations et la montée de niveau
- `IA` : la physique (gravité `-1`, force du saut `14`), les 2 gènes et la décision
  avancer / reculer / sauter (les bots bougent **droite et gauche** tout seuls)
- `Obstacle` : le **générateur de niveau statique** (pose tout le niveau d'un coup à des
  positions fixes au début de chaque génération) + spawner à **slots** (6 obstacles maximum)
- `Pop` : les récompenses visuelles (**+1 ⭐**, **✗**, **🏁 ARRIVÉE +20 !**)
- `Point` : les points du **graphique** de récompense (1 clone = 1 génération)
- `Plateforme` : les îles flottantes immobiles (6 slots, positions publiées pour que les
  IA atterrissent dessus)
- `Nuage` : parallaxe (les nuages défilent à la vitesse du jeu)
- `Annonce` : la bannière ⭐ NIVEAU SUPÉRIEUR !

Idées : population 50 + mutation 5 (évolution fine et rapide), mutation 40 (chaos total),
ou vitesse de départ 10 pour commencer déjà difficile.
