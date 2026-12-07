# 🤖 L'IA qui apprend à sauter — style Code BH

Un projet **Scratch** (fait maison, sans extension) où une population d'**IA** apprend
toute seule, par **générations successives**, à sauter par-dessus des obstacles —
comme dans les vidéos de [Code BH](https://www.youtube.com/@codebh).

## ▶️ Comment ouvrir le jeu

1. Va sur [scratch.mit.edu](https://scratch.mit.edu/projects/editor/)
2. **Fichier → Charger depuis votre ordinateur**
3. Choisis le fichier `ia_apprend_jouer_code_bh.sb3`
4. Clique sur **🟩 (drapeau vert)** : le **menu principal** s'ouvre avec deux boutons :
   - **▶ JOUER** : choisit tes contraintes (ou Entrée = défaut) puis lance l'évolution
   - **📊 STATS** : écran de statistiques dédié, avec le bouton **◀ MENU** pour revenir

💡 **Astuce évolution rapide** : maintiens **Maj (Shift)** en cliquant sur le drapeau vert → mode turbo, les générations défilent beaucoup plus vite.

## 🖥️ Les 3 écrans

- **Menu principal** (écran sombre avec le titre) : boutons **▶ JOUER** et **📊 STATS**
- **Jeu** : l'évolution en direct (les boutons disparaissent), avec **◀ MENU** en haut à gauche pour interrompre et revenir au menu
- **📊 Statistiques** : tous les compteurs en grand, affichés en permanence sur les deux colonnes de l'écran

## ⚙️ Les contraintes (quand tu cliques sur ▶ JOUER)

Le jeu demande 4 réglages (appuie sur Entrée pour garder la valeur par défaut) :

| Réglage | Rôle | Limites |
|---|---|---|
| **Population d'IA** | nombre d'IA testées par génération | 5 à 50 (défaut 20) |
| **Mutation ±** | amplitude du hasard autour du meilleur gène | 2 à 40 (défaut 20) |
| **Vitesse de départ** | vitesse des obstacles | 4 à 10 (défaut 6) |
| **Intervalle des vagues** | secondes entre deux obstacles (point décimal : 1.5) | 1 à 3 (défaut 1.5) |

## 📊 Les stats (visibles sur l'écran Stats et pendant le jeu)

- **génération** : numéro de la génération en cours
- **record** : meilleur score jamais atteint (obstacles passés par une IA)
- **vivants** : IA encore en vie dans la génération
- **gène du meilleur** : la distance de saut de la meilleure IA — c'est LE chiffre à regarder : quand il se stabilise (~90–120), l'IA a « compris »
- **vitesse** : vitesse actuelle des obstacles (+0,2 par génération)
- **population / mutation / intervalle** : tes réglages du menu

## 🧠 Comment ça marche (l'IA)

Chaque IA possède un **gène** : la distance à laquelle elle décide de sauter
quand il reste `gène` pixels avant l'obstacle le plus proche.

- **Génération 1** : toutes les IA ont des gènes **aléatoires** → la plupart meurent bêtement.
- À chaque mort, l'IA enregistre son **score** (nombre d'obstacles passés).
- Quand toutes sont mortes : le programme prend le **meilleur gène**, et crée
  une nouvelle population = `meilleur gène ± mutation` (**sélection naturelle + mutation**).
- La **vitesse augmente** à chaque génération → l'IA doit continuer à s'adapter.

Au bout de quelques générations (passe en turbo !), le « gène du meilleur » se stabilise
et toute la population saute en rythme. 📈

## 🔧 Pour bidouiller (ouvre les blocs !)

- `Stage` : le menu (questions + limites) et la boucle des générations
- `IA` : la physique (gravité `-1`, force du saut `14`) et la décision de saut
- `Obstacle` : le spawner à **slots** (6 obstacles maximum à l'écran, positions réelles transmises image par image — aucune prédiction), une vague toutes les `intervalle` secondes

Idées : population 50 + mutation 5 (évolution fine et rapide), mutation 40 (chaos total),
ou ajoute des obstacles de deux hauteurs différentes pour une IA à 2 gènes.
