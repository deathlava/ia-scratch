# 🤖 IA apprend à jouer — style Code BH

Un projet **Scratch** (fait maison, sans extension) où une population d'**IA** très
cons au départ apprend toute seule, par **générations successives**, à sauter par-dessus
des obstacles — comme dans les vidéos de [Code BH](https://www.youtube.com/@codebh).

C'est un **platformeur infini** : à chaque génération, un **parcours fixe** est généré
tout seul (obstacles, vagues doubles, cactus géants, îles flottantes à des hauteurs
aléatoires) — **tous les bots courent exactement le même niveau**. Le niveau change dès
que **tous les bots sont morts ou ont atteint la fin du parcours**, et un nouveau
parcours aléatoire est généré. Les IA peuvent **sauter sur les plateformes**, atterrir
dessus et se déplacer avec elles (une IA qui sort de l'écran est éliminée).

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
- **📊 Statistiques** : panneau sombre avec grille, tous les compteurs affichés

## ⚙️ Les contraintes (bouton ⚙ OPTIONS)

Le jeu pose 4 questions (**Entrée** = valeur inchangée) :

| Réglage | Rôle | Limites |
|---|---|---|
| **Population d'IA** | nombre d'IA testées par génération | 5 à 50 (défaut 20) |
| **Mutation ±** | amplitude du hasard autour du meilleur gène | 2 à 40 (défaut 20) |
| **Vitesse de départ** | vitesse des obstacles | 4 à 10 (défaut 6) |
| **Intervalle des vagues** | secondes entre deux vagues (point décimal : 1.5) | 1 à 3 (défaut 1.5) |

## 📈 Les niveaux auto-générés

Le jeu monte tout seul de niveau quand les IA deviennent trop fortes : dès que la
meilleure IA passe **plus d'obstacles que 1 + niveau**, le niveau augmente avec une
bannière **⭐ NIVEAU SUPÉRIEUR !**, et :

- la **vitesse** gagne +0,3 (en plus des +0,2 par génération, plafond 12)
- au **niveau 2+** : vagues **doubles** (2 obstacles rapprochés)
- au **niveau 3+** : **cactus géants** (obstacles 30 % plus gros à sauter)

Chaque niveau est **tiré au hasard une seule fois** au début de la génération : type
d'obstacle, distance entre chaque événement, taille des cactus, hauteur des îles. Le
parcours défile ensuite **exactement pareil pour toute la population** (sélection
équitable). Le niveau se termine quand **tous les bots sont morts** ou quand **le
dernier a rejoint la fin du parcours** — les survivants gardent leurs points — puis un
nouveau niveau est généré, avec de plus en plus d'événements (6 + niveau) et plus vite.

## 📊 Les stats

- **niveau** : difficulté actuelle (monte tout seul)
- **génération** : numéro de la génération en cours
- **record** : meilleur score jamais atteint (obstacles passés par une IA)
- **vivants** : IA encore en vie dans la génération
- **gène du meilleur** : la distance de saut de la meilleure IA — c'est LE chiffre à
  regarder : quand il se stabilise, l'IA a « compris »
- **vitesse** : vitesse actuelle des obstacles
- **population / mutation / intervalle** : tes réglages

## 🧠 Comment ça marche (les bots deviennent forts)

Chaque IA possède un **gène** : la distance à laquelle elle décide de sauter quand il
reste `gène` pixels avant l'obstacle le plus proche.

- **Génération 1** : tous les gènes sont **aléatoires** → les bots sont très cons,
  la plupart meurent bêtement sans même sauter. 😵
- À chaque mort, l'IA enregistre son **score** (nombre d'obstacles passés).
- Quand toutes sont mortes : le programme prend le **meilleur gène** et crée une
  nouvelle population = `meilleur gène ± mutation` (**sélection naturelle + mutation**).
- La **vitesse augmente** à chaque génération et le **niveau monte** quand le record
  s'améliore → les bots doivent continuer à s'adapter.

Au bout de quelques générations (passe en turbo !), le « gène du meilleur » se stabilise
et toute la population saute en rythme — les bots cons sont devenus des champions. 📈

## 🔧 Pour bidouiller (ouvre les blocs !)

- `Stage` : le menu, les réglages, la boucle des générations et la montée de niveau
- `IA` : la physique (gravité `-1`, force du saut `14`) et la décision de saut
- `Obstacle` : le **générateur de parcours fixe** (tire le niveau au hasard au début de
  chaque génération, puis le déroule événement par événement) + spawner à **slots**
  (6 obstacles maximum à l'écran)
- `Plateforme` : les îles flottantes (6 slots, positions publiées chaque image pour que
  les IA atterrissent dessus)
- `Nuage` : parallaxe (les nuages défilent à la vitesse du jeu)
- `Annonce` : la bannière ⭐ NIVEAU SUPÉRIEUR !

Idées : population 50 + mutation 5 (évolution fine et rapide), mutation 40 (chaos total),
ou vitesse de départ 10 pour commencer déjà difficile.
