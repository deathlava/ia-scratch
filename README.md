# 🤖 L'IA qui apprend à sauter — style Code BH

Un projet **Scratch** (fait maison, sans extension) où **20 petites IA** apprennent
toutes seules, par **générations successives**, à sauter par-dessus des obstacles —
comme dans les vidéos de [Code BH](https://www.youtube.com/@codebh).

## ▶️ Comment ouvrir le jeu

1. Va sur [scratch.mit.edu](https://scratch.mit.edu/projects/editor/)
2. **Fichier → Charger depuis votre ordinateur**
3. Choisis le fichier `ia_apprend_jouer_code_bh.sb3`
4. Clique sur **⹄ (drapeau vert)** et regarde l'évolution !

## 🧠 Comment ça marche (l'IA)

Chaque IA possède un **gène** : la distance à laquelle elle décide de sauter
quand il reste `gène` pixels avant l'obstacle.

- **Génération 1** : 20 IA avec des gènes **totalement aléatoires** → la plupart meurent bêtement.
- À chaque mort, l'IA enregistre son **score** (nombre d'obstacles passés).
- Quand toutes sont mortes : le programme prend le **meilleur gène**, et crée
  20 nouvelles IA = `meilleur gène + nombre aléatoire entre -20 et +20` (**mutation**).
- La **vitesse augmente** à chaque génération → l'IA doit continuer à s'adapter.

Au bout de quelques générations, on voit clairement la sélection naturelle :
les sauts ratés disparaissent, la population synchronise son saut. 📈

## 🎛️ Sur l'écran

- **génération** : numéro de la génération en cours
- **record** : meilleur score jamais atteint (obstacles passés)
- **vivants** : IA encore en vie dans la génération
- **vitesse** : vitesse des obstacles (augmente toute seule)

## 🔧 Pour bidouiller (ouvre les blocs !)

- `Stage` : la boucle des générations (taille de la population = 20, mutation = ±20)
- `IA` : la physique (gravité `-1`, force du saut `14`) et la décision de saut
- `Obstacle` : le spawner (une vague toutes les 1,5 s → jusqu'à 2 obstacles à l'écran) et le calcul de l'obstacle le plus proche devant les IA

Ideas : change la population à 50, la mutation à ±40 (évolution plus chaotique),
ou ajoute des obstacles de deux hauteurs différentes pour une IA à 2 gènes.
