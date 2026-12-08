# 🤖 IA apprend à jouer — style Code BH

Un projet **Scratch** (fait maison, sans extension) où une population d'**IA** très
cons au départ apprend toute seule, par **générations successives** et par
**récompenses**, à franchir un parcours d'obstacles — comme dans les vidéos de
[Code BH](https://www.youtube.com/@codebh).

C'est un **platformeur à niveaux auto-générés** avec un **monde statique** : à chaque
génération, le niveau est généré tout seul **une seule fois** (obstacles immobiles —
**pics d'obsidienne, pierres tombales et buissons morts** —, îles de roche à des hauteurs
aléatoires) et **tous les bots courent
exactement le même niveau**. Ce sont **les IA qui se déplacent elles-mêmes** : elles
courent vers la droite, **reculent à gauche** pour prendre de l'élan, sautent par-dessus
les obstacles et peuvent **atterrir sur les îles flottantes** (mais retombent dès qu'ils
en sortent — impossible de rester en l'air). Le niveau change dès que
**tous les bots sont morts ou ont franchi la ligne d'arrivée**.

🌍 **La map est 10 fois plus grande** : le parcours fait **4600 px** (au lieu d'un seul
écran) et **défile** — une **caméra suit en permanence le bot le plus avancé**. Les
obstacles, les îles et les bots sont répartis sur tout le parcours, et la ligne d'arrivée
est tout au bout (x = 4400). Chaque génération dure au maximum **60 secondes**
(chrono affiché), le temps de traverser le grand monde.

🎲 **Des niveaux vraiment variés** : jusqu'à **14 événements par niveau** (4 + 2×niveau,
au lieu de 6), espacement **irrégulier** (des zones calmes, des enchaînements serrés),
**taille de chaque obstacle tirée au hasard** autour de ton réglage, îles à des
hauteurs variées — aucun niveau ne ressemble au précédent. Les **murs à escalier**
sont désormais **fréquents** (~1 événement sur 4 : environ 1 à 4 murs par niveau).

😈 **Thème Hazbin Hotel** : ambiance enfer — ciel carmin, lune rouge, hôtel néon
« IA HOTEL » dans le menu, sol charrié de lave, pics d'obsidienne, pierres tombales,
îles de roche rouge et petits démons blancs aux yeux rouges.

✨ **Animations** : les obstacles **poussent** en apparaissant, les bots se
s'écrasent et s'étirent (squash & stretch) quand ils sautent et retombent, et les
boutons du menu **grossissent quand la souris passe dessus**.

🎨 **Graphismes soignés** : tout est redessiné à la main en SVG — dégradés, halos
lumineux, éclats et vignettage — menu grand décor d'hôtel infernal (lune rouge à
halo, enseigne néon, fenêtres dorées, braises volantes), fond de jeu avec tours,
brumes et fissures de lave irrégulières, îles flottantes à cristaux, pièces d'or
étoilées, boutons et bannières « art déco » dorés.

## ▶️ Comment ouvrir le jeu

1. Va sur [scratch.mit.edu](https://scratch.mit.edu/projects/editor/)
2. **Fichier → Charger depuis votre ordinateur**
3. Choisis le fichier `ia_apprend_jouer_code_bh.sb3`
4. Nomme le projet **« IA apprend jouer »** dans Scratch
5. Clique sur **🟢 (drapeau vert)** : le **menu principal** s'ouvre avec quatre boutons :
   - **▶ JOUER** : ouvre l'écran de **choix du mode de jeu** — un panneau néon sur le décor de l'hôtel, avec un gros bouton coloré par mode (icône + nom + description) ; il suffit d'en cliquer un pour lancer la simulation avec
   - **🎮 MODE** : choisit le mode de jeu (clic = mode suivant, 6 modes)
   - **⚙ OPTIONS** : règle tes contraintes (population, mutation, vitesse, intervalle)
   - **📊 STATS** : écran de statistiques dédié, avec le bouton **◀ MENU** pour revenir

## 🎮 Les 6 modes de jeu (bouton 🎮 MODE)

Tu peux aussi cliquer **🎮 MODE** au menu pour pré-sélectionner le mode (le nom s'affiche sur le bouton), puis **▶ JOUER** :

| Mode | Temps imparti | Niveau | Effet |
|---|---|---|---|
| ⚔️ **CLASSIQUE** | 60 s | normal | la course d'évolution telle qu'elle était |
| ⚡ **SPRINT** | 25 s | plus calme | vitesse de départ +2 : seuls les bots rapides survivent |
| 🏁 **MARATHON** | 90 s | monde 6800 px | niveau 1,5 fois plus long avec 6 événements en plus |
| 💰 **TRÉSOR** | 60 s | normal | **pièces partout** (3× plus fréquentes, ₵ 6 pts au lieu de 2) : l'évolution sélectionne les ramasseurs de pièces |
| 💀 **CHAOS** | 40 s | très dense | +8 événements et mutation +8 : tout explose, il faut s'adapter vite |
| 🥊 **COMBAT** | 60 s | allégé | un **BOSS démon géant** (3 PV) garde la ligne d'arrivée et **pourchasse le bot de tête** : les bots lui sautent dessus pour le piétiner (⭐ +3 par coup, +5 pour le coup final). Toucher le boss autrement = mort. Boss tué = chemin libre ! |

💡 **Astuce évolution rapide** : maintiens **Maj (Shift)** en cliquant sur le drapeau vert →
mode turbo, les générations défilent beaucoup plus vite.

## 🖼️ Les 3 écrans

- **Menu principal** (ciel de l'enfer, lune rouge, **hôtel néon IA HOTEL**) : boutons
  **▶ JOUER**, **🎮 MODE**, **⚙ OPTIONS** et **📊 STATS** (ils gonflent au survol de la souris)
- **Jeu** : ciel carmin, lune rouge, montagnes noires, **nuages de fumée qui défilent**,
  **îles de roche flottantes générées automatiquement**, HUD en haut à gauche (niveau,
  génération, record, vivants, vitesse) et **◀ MENU** pour interrompre
- **📊 Statistiques** : **graphique** (courbe de la récompense de la meilleure IA,
  génération après génération, dessinée point par point) + tous les compteurs

## ⚙️ Les contraintes (bouton ⚙ OPTIONS)

Le jeu pose 9 questions (**Entrée** = valeur inchangée) :

| Réglage | Rôle | Limites |
|---|---|---|
| **Population d'IA** | nombre d'IA testées par génération | 5 à 50 (défaut 20) |
| **Mutation %** | chance qu'un gène mute en se dupliquant (+ amplitude du hasard) | 2 à 40 (défaut 20) |
| **Vitesse de départ** | vitesse de course des bots | 4 à 10 (défaut 6) |
| **Intervalle des vagues** | (réservé, sans effet sur le monde statique) | 1 à 3 (défaut 1.5) |
| **Force du saut** | puissance du saut des bots | 8 à 20 (défaut 14) |
| **Gravité** | 1 = lune, 3 = lourd | 1 à 3 (défaut 1) |
| **Bonus d'arrivée** | récompense de la ligne d'arrivée | 10 à 50 (défaut 20) |
| **Pénalité de mort** | récompense perdue en mourant | 0 à 5 (défaut 1) |
| **Taille des obstacles** | taille des obstacles en % | 60 à 140 (défaut 100) |

## 📈 Les niveaux auto-générés

Le jeu monte tout seul de niveau quand les IA deviennent trop fortes : dès que la
meilleure IA franchit la ligne d'arrivée avec **plus de points que 1 + niveau**, le
niveau augmente avec une bannière **⭐ NIVEAU SUPÉRIEUR !**, et :

- la **vitesse** gagne +0,3 (en plus des +0,2 par génération, plafond 12)
- au **niveau 2+** : parcours plus variés (types d'obstacles mélangés)
- les niveaux restent toujours **franchissables** : espacement minimum garanti entre
  obstacles, et les **murs insautables** sont toujours accompagnés d'un **escalier d'îles**
  (3 îles : −110 px hauteur 28 pour monter, +90 px hauteur 34 derrière le mur, +220 px hauteur 30 en rejoignette)

⏱️ **Temps imparti : chaque génération dure 60 secondes** (le chrono s'affiche en haut
à gauche). Quand le temps est écoulé, les bots encore vivants ne meurent pas pour rien :
leur récompense compte **leur progression vers l'arrivée** — donc **les plus proches de la
fin (et ceux qui ont déjà fini, avec leur bonus) sont sauvés en priorité** à la sélection.
Et si **tous les bots sont morts avant la fin du chrono**, on passe **directement à la
génération suivante** (sélection immédiate, sans attendre les 60 s).

Chaque niveau est **tiré au hasard une seule fois au début de la génération, AVANT que
les bots n'apparaissent** (le niveau est entièrement construit, puis seulement les IA
sont créées) : type d'obstacle, position fixe de chaque événement (répartis sur tout le
parcours de 4600 px),
taille des obstacles, hauteur des îles. **Rien ne bouge** : les obstacles restent à leur place toute la
génération (sélection équitable — tout le monde court le même monde fixe). Le niveau se
termine quand **tous les bots sont morts** ou que **le dernier a franchi la ligne
d'arrivée** — puis un nouveau niveau est généré, avec de plus en plus d'événements
(jusqu'à 22, espacement garanti ≥ 120 px) et des bots plus rapides. Un **grand compteur
de génération** s'affiche en haut à droite de l'écran de jeu.

Les **16 types d'événements** :

| Type | Effet |
|---|---|
| 🌵 pic d'obsidienne | saute par-dessus |
| 🪦 pierre tombale | saute par-dessus |
| 🧮 buisson mort | saute par-dessus |
| ☁️ île flottante | bonus +1 si posé dessus (parfois avec des piques !) |
| 🧱 mur | trop haut pour sauter : contourne-le par l'escalier d'îles (3 plateformes) |
| 🔻 piques | posés au sol **et sur les îtes** (40 % des îtes en hébergent) |
| 🕳 **trou** | saute par-dessus le gouffre |
| ⛳ **fosse** | un gouffre plus large : saut parfait (ou dash !) |
| 👹 **marcheur** | un ennemi qui patrouille de gauche à droite — saute au bon moment |
| 🦇 **volant** | un ennemi volant qui oscille en l'air — passe dessous ou chronomètre |
| 🪨 **rouleau** | un rocher hérissé qui roule VERS les bots, puis réapparaît |
| 🔥 **brasier** | un jet de flammes qui s'allume et s'éteint — passe quand c'est éteint ! |
| ⚙️ **scie** | une lame circulaire qui tourne au sol |
| 🏗 **plafond de piques** | une barre de piques suspendue : ne saute PAS dessous ! |
| 📦 **tour de caisses** | empilement haut : saut propre ou double saut |
| 🌋 **lave** | une flaque de lave large : le dash aide à la franchir |

Les **ennemis bougent** (marcheurs, volants, rouleaux) : tout le reste reste fixe.
En plus, ~30 % des obstacles simples sont **doublés** d'un second obstacle bonus et
~25 % ont des **piques additionnels** posés juste après.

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
- **zone de campement** : une IA qui reste plus de 3 s dans la zone du mur gauche (x < -215) perd des points en continu (-1,5/s) — finies les IA planées au départ qui n'avancent jamais
- **gène double** : la chance de double saut en l'air de la meilleure IA
- **gène dash** : la chance de dash (boost de vitesse) de la meilleure IA
- **vitesse** : vitesse de course des bots
- **population / mutation / intervalle** : tes réglages
- **force saut / gravité / bonus arrivée / pénalité / taille obs** : tes réglages physiques
- **survivants** : nombre d'IA rescapées de la dernière sélection (la moitié de la population)

## 🎁 Le système de récompense

Chaque IA gagne des **récompenses** pendant sa vie, et c'est ça qui guide l'évolution :

| Événement | Récompense | Effet visuel |
|---|---|---|
| Elle dépasse un obstacle | **+1** | pop-up **+1 ⭐** doré |
| Elle ramasse une **pièce dorée** (au sol après certains obstacles ou posée sur une île) | **+2** | pop-up **+1 ⭐** doré |
| Elle atteint une **île** pour la première fois | **+1** | pop-up **+1 ⭐** doré |
| Elle franchit la ligne d'arrivée **avec au moins 1 récompense** | **+ bonus arrivée** | bannière **🏁 ARRIVÉE !** |
| Elle franchit la ligne d'arrivée **avec 0 récompense** | **MORTE** (fitness 0, jamais sauvée) | croix **✗** rouge |
| Elle meurt sur un obstacle | **− pénalité** | croix **✗** rouge |

À la fin de chaque génération, la récompense de la meilleure IA est ajoutée à la
courbe du graphique.

## 🧬 La sélection naturelle (50 % éliminés !)

🔁 **Mutation adaptative** : si le record de la meilleure IA **ne progresse pas pendant 3 générations**
(stagnation), la mutation grimpe automatiquement de **+12** (burst d'exploration) jusqu'à ce que
les bots recommencent à progresser. Ils finissent donc toujours par s'adapter, même bloqués.

À la fin de chaque génération :

1. Les **50 % des IA avec le moins de récompense meurent** — leurs gènes sont jetés.
2. Les **survivants se dupliquent** pour repeupler la génération suivante : chaque
   nouveau bot est une **copie exacte** d'un survivant pris au hasard… avec une
   **chance de mutation** (réglable dans OPTIONS) d'obtenir `gène ± hasard`.
3. Une bannière **🧬 SÉLECTION −50%** s'affiche à chaque élimination.

C'est de la vraie sélection naturelle : plus une IA gagne de récompenses, plus ses gènes
ont de chances d'être copiés dans la génération suivante.

## 🧠 Comment ça marche (les bots deviennent forts)

Chaque IA possède **5 gènes** lus par des **canaux indépendants** — les canaux peuvent
s'activer **en même temps** : un bot peut donc marcher **et** sauter **et** reculer
(2 ou 3 actions à la fois) :

- **gène saut** : la distance à laquelle le canal saut se déclenche devant l'obstacle le plus proche
- **gène recul** : si l'obstacle est encore plus près, le canal recul la fait **reculer à gauche**
  (prise d'élan) pendant quelques instants
- **gène marche** : le canal marche — le **signe** donne la **direction** (négatif = il part
  à gauche !) et la **valeur** la chance de marcher à chaque instant
- **gène double** : la chance de **double saut** — re-sauter en l'air pour franchir les gros murs
- **gène dash** : la chance de **dash** — un coup de boost horizontal en l'air pour franchir
  les grands écarts

- **Génération 1** : les bots ne savent **ni où aller, ni comment marcher, ni comment
  sauter, ni se servir de leurs capacités** — leurs gènes sont **totalement aléatoires**
  (la moitié partent à gauche ou restent plantés là, beaucoup ne sautent jamais) et
  l'apprentissage n'est qu'à **15 %** : la plupart hésitent sur place, font des pas de
  travers, sautent dans le vide ou foncent dans le premier obstacle. Les **capacités
  spéciales (double saut, dash) restent verrouillées** tant que l'apprentissage est
  trop bas : les bots ont des gènes de capacité aléatoires mais **ne savent pas s'en
  servir** — ils les découvriront en évoluant. 😵
- L'**apprentissage** monte à chaque génération (+10 %) : à la génération 9, les bots ne
  font plus n'importe quoi et n'écoutent que leurs gènes (le compteur **apprentissage**
  s'affiche en jeu).
- Chaque bot accumule sa **récompense** : +1 par obstacle dépassé, bonus à l'arrivée,
  −pénalité s'il meurt. 🎁
- Quand toutes sont mortes ou arrivées : les **50 % avec le moins de récompense sont
  éliminés**, et les survivants **se dupliquent avec une chance de mutation**
  (**sélection naturelle + mutation**).
- La **vitesse augmente** à chaque génération et le **niveau monte** quand le record
  s'améliore → les bots doivent continuer à s'adapter.
- Les niveaux sont **chargés d'obstacles** : jusqu'à **22 événements par niveau**
  (cactus, rochers, buissons, murs, piques, îles) + des **obstacles bonus** générés
  en plus, serrés les uns contre les autres.

Au bout de quelques générations (passe en turbo !), les gènes se stabilisent et toute la
population enchaîne sauts et prises d'élan — les bots cons sont devenus des champions. 📈

🛠️ **Modifier le jeu simplement (fichier `build_sb3.py`)**

Tout est réglable **en haut du fichier**, dans la section `PARAMETRES : MODIFIE TON JEU ICI` :

```python
DEF_POPULATION = 20    # nombre d'IA par generation (5 a 50)
DEF_MUTATION = 20      # amplitude des mutations (2 a 40)
DEF_VITESSE = 6        # vitesse de depart des bots (4 a 10)
DEF_FORCE = 14         # force du saut (8 a 20)
DEF_GRAVITE = 1        # gravite (1 = lune, 3 = lourd)
DEF_BONUS = 20         # points bonus quand une IA arrive a la fin
DEF_PENALITE = 1       # points en moins quand une IA meurt
DEF_TAILLE_OBS = 100   # taille des obstacles en % (60 a 140)
TEMPS_GENERATION = 60  # duree max d'une generation en secondes
FIN_NIVEAU_X = 4400    # position x de la ligne d'arrivee
ESPACEMENT_MIN = 120   # distance minimale entre deux obstacles (px)
NB_EV_MAX = 28         # nombre max d'evenements par niveau
```

Change une valeur, puis régénère le jeu avec `python3 build_sb3.py` : le fichier `.sb3`
est recréé avec tes réglages. En jeu, le bouton **⚙ OPTIONS** permet aussi de tout
changer sans toucher au code, et le bouton **🎮 MODE** applique 6 préréglages de modes
(les modes écrasent vitesse/mutation/temps au lancement — voir le tableau ci-dessus).

## 🔧 Pour bidouiller (ouvre les blocs !)

- `Stage` : le menu, les réglages, la boucle des générations et la montée de niveau
- `IA` : la physique (gravité, force du saut), l'**apprentissage** (les bots sont maladroits
  au début), les 3 gènes (saut / recul / marche-direction) et les 3 canaux indépendants
  (un bot peut faire 2 ou 3 actions à la fois)
- `Obstacle` : le **générateur de niveau statique** (pose tout le niveau d'un coup à des
  positions fixes au début de chaque génération) + spawner à **slots** (14 places,
  6 types : pic d'obsidienne / pierre tombale / buisson mort / **mur** / **piques**, avec
  **animation de pousse**)
- `Pop` : les récompenses visuelles (**+1 ⭐**, **✗**, **🏁 ARRIVÉE !**, **🧬 SÉLECTION −50%**)
- `Point` : les points du **graphique** de récompense (1 clone = 1 génération)
- `Plateforme` : les **îles flottantes** où les bots peuvent atterrir et se poser (18
  slots, hauteur aléatoire) — un bot qui saute d'une île en enchaîne une autre, mais il
  retombe toujours (plus de bug « les bots volent »)
- `Nuage` : parallaxe (les nuages défilent à la vitesse du jeu)
- `Annonce` : la bannière ⭐ NIVEAU SUPÉRIEUR !

Idées : population 50 + mutation 5 (évolution fine et rapide), mutation 40 (chaos total),
ou vitesse de départ 10 pour commencer déjà difficile.
