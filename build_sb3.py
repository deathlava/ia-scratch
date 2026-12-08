#!/usr/bin/env python3
"""Genere un projet Scratch 3 (.sb3) : simulation d'IA genetique qui apprend a sauter
par-dessus des obstacles, dans le style des videos de Code BH.
Menu de reglages (population, mutation, vitesse, intervalle des vagues) + stats.
5 modes de jeu (Classique, Sprint, Marathon, Tresor, Chaos) + mutation adaptative."""
import json, hashlib, zipfile, os

# ================================================================
#  PARAMETRES : MODIFIE TON JEU ICI
#  Ce sont les valeurs par defaut au lancement. En jeu, le bouton
#  OPTIONS du menu permet de les changer sans toucher au code.
# ================================================================
DEF_POPULATION = 20    # nombre d'IA par generation (5 a 50)
DEF_MUTATION = 20      # amplitude des mutations (2 a 40)
DEF_VITESSE = 6        # vitesse de depart des bots (4 a 10)
DEF_INTERVALLE = 1.5   # intervalle des vagues en secondes (1 a 3)
DEF_FORCE = 14         # force du saut (8 a 20)
DEF_GRAVITE = 1        # gravite (1 = lune, 3 = lourd)
DEF_BONUS = 20         # points bonus quand une IA arrive a la fin
DEF_PENALITE = 1       # points en moins quand une IA meurt
DEF_TAILLE_OBS = 100   # taille des obstacles en % (60 a 140)
TEMPS_GENERATION = 60  # duree max d'une generation en secondes (mode Classique)
MODE_LABELS = ["CLASSIQUE", "SPRINT", "MARATHON", "TRESOR", "CHAOS", "COMBAT"]
FIN_NIVEAU_X = 4400    # position x de la ligne d'arrivee
ESPACEMENT_MIN = 120   # distance minimale entre deux obstacles (px)
NB_EV_MAX = 28         # nombre max d'evenements par niveau
GENE_SAUT_MAX = 120    # portee max du declencheur de saut (px)
GENE_RECUL_MAX = 35    # distance max du pas de recul (px)
TEMPS_MUR_LIMITE = 90  # frames (3 s) dans la zone du mur gauche avant penalite
PENALITE_MUR = 0.05    # points perdus par frame apres TEMPS_MUR_LIMITE (-1.5/s)
MUR_GAUCHE_X = -215    # bord de la zone de campement (spawn = -225..-210)

# ---------------------------------------------------------------- ids
def vid(name): return "v_" + name
def lid(name): return "l_" + name
BCAST = {"tue": "bc_tue", "demarrer": "bc_demarrer",
         "lancerJeu": "bc_lancerjeu", "voirStats": "bc_voirstats",
         "retourMenu": "bc_retourmenu", "options": "bc_options",
         "choixMode": "bc_choixmode",
         "niveauUp": "bc_niveauup", "nouveauNiveau": "bc_nouveauniveau",
         "bravo": "bc_bravo", "oups": "bc_oups", "arrivee": "bc_arrivee",
         "selection": "bc_selection", "piecesPretes": "bc_piecespretes",
         "recordBanner": "bc_recordbanner",
         "majGraph": "bc_majgraph", "effacePoints": "bc_effacepoints"}
BC_NAME = {"tue": "tue", "demarrer": "d\u00e9marrer",
           "lancerJeu": "lancerJeu", "voirStats": "voirStats",
           "retourMenu": "retourMenu", "options": "options",
           "choixMode": "choixMode",
           "niveauUp": "niveauSup\u00e9rieur", "nouveauNiveau": "nouveau niveau",
           "bravo": "bravo +1", "oups": "oups", "arrivee": "arriv\u00e9e +20",
           "selection": "s\u00e9lection", "piecesPretes": "pi\u00e8ces pr\u00eates",
           "recordBanner": "nouveau record",
           "majGraph": "maj graphique", "effacePoints": "efface points"}

# ---------------------------------------------------------------- compiler
_idc = [0]
def nid():
    _idc[0] += 1
    return "b%04d" % _idc[0]

BOOL_TAGS = {"cmp", "and", "or", "not", "touching"}

class Target:
    def __init__(self, name, is_stage=False):
        self.name = name
        self.is_stage = is_stage
        self.blocks = {}
        self.vars = {}
        self.lists = {}
        self.script_y = [10]

    def addvar(self, name, default=0):
        self.vars[name] = default

    def addlist(self, name):
        self.lists[name] = []

def add_block(t, opcode, parent=None, shadow=False, topLevel=False, x=None, y=None, fields=None):
    i = nid()
    b = {"opcode": opcode, "next": None, "parent": parent,
         "inputs": {}, "fields": fields or {}, "shadow": shadow, "topLevel": topLevel}
    if topLevel:
        b["x"], b["y"] = x, y
    t.blocks[i] = b
    return i

def num_shadow(t, owner):
    return add_block(t, "math_number", parent=owner, shadow=True, fields={"NUM": ["0"]})

def comp_rep(t, node, owner):
    tag = node[0]
    if tag == "n":
        return ("lit", node[1])
    if tag == "v":
        return (add_block(t, "data_variable", parent=owner,
                          fields={"VARIABLE": [node[1], vid(node[1])]}), False)
    if tag == "list":
        return (add_block(t, "data_listcontents", parent=owner,
                          fields={"LIST": [node[1], lid(node[1])]}), False)
    if tag == "length":
        return (add_block(t, "data_lengthoflist", parent=owner,
                          fields={"LIST": [node[1], lid(node[1])]}), False)
    if tag == "item":
        bid = add_block(t, "data_itemoflist", parent=owner,
                        fields={"LIST": [node[1], lid(node[1])]})
        fill_input(t, bid, "INDEX", node[2])
        return (bid, False)
    if tag == "op":
        opmap = {"+": "operator_add", "-": "operator_subtract",
                 "*": "operator_multiply", "/": "operator_divide",
                 "%": "operator_modulo"}
        bid = add_block(t, opmap[node[1]], parent=owner)
        fill_input(t, bid, "NUM1", node[2])
        fill_input(t, bid, "NUM2", node[3])
        return (bid, False)
    if tag == "mathop":
        bid = add_block(t, "operator_mathop", parent=owner,
                        fields={"OPERATOR": [node[1], None]})
        fill_input(t, bid, "NUM", node[2])
        return (bid, False)
    if tag == "rand":
        bid = add_block(t, "operator_random", parent=owner)
        fill_input(t, bid, "FROM", node[1])
        fill_input(t, bid, "TO", node[2])
        return (bid, False)
    if tag == "cmp":
        opmap = {">": "operator_gt", "<": "operator_lt", "=": "operator_equals"}
        bid = add_block(t, opmap[node[1]], parent=owner)
        fill_input(t, bid, "OPERAND1", node[2])
        fill_input(t, bid, "OPERAND2", node[3])
        return (bid, True)
    if tag in ("and", "or"):
        bid = add_block(t, "operator_" + tag, parent=owner)
        fill_input(t, bid, "OPERAND1", node[1])
        if len(node) == 3:
            fill_input(t, bid, "OPERAND2", node[2])
        else:
            fill_input(t, bid, "OPERAND2", (tag,) + tuple(node[2:]))
        return (bid, True)
    if tag == "not":
        bid = add_block(t, "operator_not", parent=owner)
        fill_input(t, bid, "OPERAND", node[1])
        return (bid, True)
    if tag == "touching":
        bid = add_block(t, "sensing_touchingobject", parent=owner)
        menu = add_block(t, "sensing_touchingobjectmenu", parent=bid, shadow=True,
                         fields={"TOUCHINGOBJECTMENU": [node[1], None]})
        t.blocks[bid]["inputs"]["TOUCHINGOBJECTMENU"] = [1, menu]
        return (bid, True)
    if tag == "xpos":
        return (add_block(t, "motion_xposition", parent=owner), False)
    if tag == "ypos":
        return (add_block(t, "motion_yposition", parent=owner), False)
    if tag == "timer":
        return (add_block(t, "sensing_timer", parent=owner), False)
    if tag == "answer":
        return (add_block(t, "sensing_answer", parent=owner), False)
    raise ValueError("reporter inconnu: %r" % (node,))

def fill_input(t, owner, iname, node):
    if isinstance(node, (int, float)) and not isinstance(node, bool):
        t.blocks[owner]["inputs"][iname] = [1, [4, str(node)]]
    elif isinstance(node, str):
        t.blocks[owner]["inputs"][iname] = [1, [10, node]]
    else:
        bid, _ = comp_rep(t, node, owner)
        if isinstance(node, tuple) and node[0] in BOOL_TAGS:
            t.blocks[owner]["inputs"][iname] = [2, bid]
        else:
            sh = num_shadow(t, owner)
            t.blocks[owner]["inputs"][iname] = [3, bid, sh]

def comp_stmt(t, node, prev_id):
    bid = None
    tag = node[0]
    if tag == "set":
        bid = add_block(t, "data_setvariableto", fields={"VARIABLE": [node[1], vid(node[1])]})
        fill_input(t, bid, "VALUE", node[2])
    elif tag == "change":
        bid = add_block(t, "data_changevariableby", fields={"VARIABLE": [node[1], vid(node[1])]})
        fill_input(t, bid, "VALUE", node[2])
    elif tag == "addlist":
        bid = add_block(t, "data_addtolist", fields={"LIST": [node[1], lid(node[1])]})
        fill_input(t, bid, "ITEM", node[2])
    elif tag == "replace":
        bid = add_block(t, "data_replaceitemoflist", fields={"LIST": [node[1], lid(node[1])]})
        fill_input(t, bid, "INDEX", node[2])
        fill_input(t, bid, "ITEM", node[3])
    elif tag == "deleteall":
        bid = add_block(t, "data_deletealloflist", fields={"LIST": [node[1], lid(node[1])]})
    elif tag == "delete":
        bid = add_block(t, "data_deleteoflist", fields={"LIST": [node[1], lid(node[1])]})
        fill_input(t, bid, "INDEX", node[2])
    elif tag == "goto":
        bid = add_block(t, "motion_gotoxy")
        fill_input(t, bid, "X", node[1])
        fill_input(t, bid, "Y", node[2])
    elif tag == "sety":
        bid = add_block(t, "motion_sety")
        fill_input(t, bid, "Y", node[1])
    elif tag == "setx":
        bid = add_block(t, "motion_setx")
        fill_input(t, bid, "X", node[1])
    elif tag == "changey":
        bid = add_block(t, "motion_changeyby")
        fill_input(t, bid, "DY", node[1])
    elif tag == "turn":
        bid = add_block(t, "motion_turnright")
        fill_input(t, bid, "DEGREES", node[1])
    elif tag == "changex":
        bid = add_block(t, "motion_changexby")
        fill_input(t, bid, "DX", node[1])
    elif tag == "show":
        bid = add_block(t, "looks_show")
    elif tag == "hide":
        bid = add_block(t, "looks_hide")
    elif tag == "front":
        bid = add_block(t, "looks_gotofront")
    elif tag == "setsize":
        bid = add_block(t, "looks_setsizeto")
        fill_input(t, bid, "SIZE", node[1])
    elif tag == "showvar":
        bid = add_block(t, "data_showvariable", fields={"VARIABLE": [node[1], vid(node[1])]})
    elif tag == "hidevar":
        bid = add_block(t, "data_hidevariable", fields={"VARIABLE": [node[1], vid(node[1])]})
    elif tag == "deleteclone":
        bid = add_block(t, "control_delete_this_clone")
    elif tag == "seteffect":
        bid = add_block(t, "looks_seteffectto")
        menu = add_block(t, "looks_effect", parent=bid, shadow=True,
                         fields={"EFFECT": [node[1], None]})
        t.blocks[bid]["inputs"]["EFFECT"] = [1, menu]
        fill_input(t, bid, "VALUE", node[2])
    elif tag == "sound":
        bid = add_block(t, "sound_play")
        menu = add_block(t, "sound_sounds_menu", parent=bid, shadow=True,
                         fields={"SOUND_MENU": [node[1], None]})
        t.blocks[bid]["inputs"]["SOUND_MENU"] = [1, menu]
    elif tag == "resettimer":
        bid = add_block(t, "sensing_resettimer")
    elif tag == "ask":
        bid = add_block(t, "sensing_askandwait")
        fill_input(t, bid, "QUESTION", node[1])
    elif tag == "stopother":
        bid = add_block(t, "control_stop",
                        fields={"STOP_OPTION": ["other scripts in sprite", None]})
    elif tag == "backdrop":
        bid = add_block(t, "looks_switchbackdropto")
        menu = add_block(t, "looks_backdrops", parent=bid, shadow=True,
                         fields={"BACKDROP": [node[1], None]})
        t.blocks[bid]["inputs"]["BACKDROP"] = [1, menu]
    elif tag == "costume":
        bid = add_block(t, "looks_switchcostumeto")
        menu = add_block(t, "looks_costume", parent=bid, shadow=True,
                         fields={"COSTUME": [node[1], None]})
        t.blocks[bid]["inputs"]["COSTUME"] = [1, menu]
    elif tag == "cloneof":
        bid = add_block(t, "control_create_clone_of")
        menu = add_block(t, "control_create_clone_of_menu", parent=bid, shadow=True,
                         fields={"CLONE_OPTION": [node[1], None]})
        t.blocks[bid]["inputs"]["CLONE_OPTION"] = [1, menu]
    elif tag == "broadcast":
        bid = add_block(t, "event_broadcast")
        menu = add_block(t, "event_broadcast_menu", parent=bid, shadow=True,
                         fields={"BROADCAST_OPTION": [BC_NAME[node[1]], BCAST[node[1]]]})
        t.blocks[bid]["inputs"]["BROADCAST_INPUT"] = [1, menu]
    elif tag == "wait":
        bid = add_block(t, "control_wait")
        fill_input(t, bid, "DURATION", node[1])
    elif tag == "waituntil":
        bid = add_block(t, "control_wait_until")
        fill_input(t, bid, "CONDITION", node[1])
    elif tag == "forever":
        bid = add_block(t, "control_forever")
        if len(node) > 1:
            first = comp_stack(t, list(node[1:]), bid)
            t.blocks[bid]["inputs"]["SUBSTACK"] = [2, first]
    elif tag == "repeat":
        bid = add_block(t, "control_repeat")
        fill_input(t, bid, "TIMES", node[1])
        if len(node) > 2:
            first = comp_stack(t, list(node[2:]), bid)
            t.blocks[bid]["inputs"]["SUBSTACK"] = [2, first]
    elif tag == "repeatuntil":
        bid = add_block(t, "control_repeat_until")
        fill_input(t, bid, "CONDITION", node[1])
        if len(node) > 2:
            first = comp_stack(t, list(node[2:]), bid)
            t.blocks[bid]["inputs"]["SUBSTACK"] = [2, first]
    elif tag == "if":
        bid = add_block(t, "control_if")
        fill_input(t, bid, "CONDITION", node[1])
        if len(node) > 2:
            first = comp_stack(t, list(node[2:]), bid)
            t.blocks[bid]["inputs"]["SUBSTACK"] = [2, first]
    elif tag == "ifelse":
        bid = add_block(t, "control_if_else")
        fill_input(t, bid, "CONDITION", node[1])
        if node[2]:
            first = comp_stack(t, list(node[2]), bid)
            t.blocks[bid]["inputs"]["SUBSTACK"] = [2, first]
        if node[3]:
            first = comp_stack(t, list(node[3]), bid)
            t.blocks[bid]["inputs"]["SUBSTACK2"] = [2, first]
    else:
        raise ValueError("statement inconnu: %r" % (node,))
    if prev_id is not None:
        t.blocks[prev_id]["next"] = bid
        t.blocks[bid]["parent"] = prev_id
    return bid

def comp_stack(t, stmts, parent=None):
    first, prev = None, None
    for nd in stmts:
        bid = comp_stmt(t, nd, prev)
        if prev is None:
            first = bid
            t.blocks[bid]["parent"] = parent
        prev = bid
    return first

def hat(t, opcode, x, y, fields=None, stmts=()):
    hid = add_block(t, opcode, topLevel=True, x=x, y=y, fields=fields or {})
    if stmts:
        first = comp_stack(t, list(stmts), hid)
        t.blocks[hid]["next"] = first
        t.blocks[first]["parent"] = hid
    return hid

def flaghat(t, x, y, *stmts):
    return hat(t, "event_whenflagclicked", x, y, stmts=stmts)

def clonehat(t, x, y, *stmts):
    return hat(t, "control_start_as_clone", x, y, stmts=stmts)

def bcasthat(t, name, x, y, *stmts):
    return hat(t, "event_whenbroadcastreceived", x, y,
               fields={"BROADCAST_OPTION": [BC_NAME[name], BCAST[name]]}, stmts=stmts)

def backdrophat(t, name, x, y, *stmts):
    return hat(t, "event_whenbackdropswitchesto", x, y,
               fields={"BACKDROP": [name, None]}, stmts=stmts)

def clickedhat(t, x, y, *stmts):
    return hat(t, "event_whenthisspriteclicked", x, y, stmts=stmts)

# ---------------------------------------------------------------- scripts
V = lambda n: ("v", n)
STAGE = Target("Stage", is_stage=True)
IA = Target("IA")
OBS = Target("Obstacle")
BTN_PLAY = Target("BoutonJouer")
BTN_STATS = Target("BoutonStats")
BTN_OPT = Target("BoutonOptions")
BTN_MODE = Target("BoutonMode")
MODE_BTNS = [Target("Mode" + str(k)) for k in range(1, len(MODE_LABELS) + 1)]
BTN_BACK = Target("BoutonRetour")
NUAGE = Target("Nuage")
ANNONCE = Target("Annonce")
PLAT = Target("Plateforme")
POP = Target("Pop")
POINT = Target("Point")

for n in ["g\u00e9n\u00e9ration", "record", "vitesse", "vivants", "indexClones",
          "geneTmp", "i", "bestI", "bestFit",
          "population", "mutation", "intervalle", "slotIdx", "d\u00e9marr\u00e9",
          "niveau", "tailleObstacle", "niveauFini", "jLoc2", "xSpawn",
          "ecranStats", "graphI", "graphX", "graphY", "apprentissage",
          "force saut", "gravit\u00e9", "bonus arriv\u00e9e", "p\u00e9nalit\u00e9", "taille obs",
          "nbSurv", "worstFit", "worstI", "survivants", "typeObstacle",
          "cameraX", "leaderX", "nbTotal", "yObstacle", "temps",
          "g\u00e8ne du meilleur", "g\u00e8ne recul", "g\u00e8ne marche",
          "g\u00e8ne double", "g\u00e8ne dash",
          "mode", "finX", "tempsMax", "nbEvExtra",
          "mutationBase", "precBest", "stagn", "ilesPrevues",
          "bossX", "bossY", "bossHP"]:
    STAGE.addvar(n)
for n in ["genes", "genesB", "genesC", "genesD", "genesE", "fitness", "slotX", "slotVivant", "platX", "platY",
          "lvlType", "lvlD", "lvlHaut", "lvlTaille", "histo",
          "survivants saut", "survivants recul", "survivants marche",
          "survivants double", "survivants dash",
          "piecesX", "piecesY"]:
    STAGE.addlist(n)
for n in ["platIdx", "hauteurPlat"]:
    STAGE.addvar(n)
for n in ["vy", "monGene", "monGene2", "monGeneC", "monGeneD", "monGeneE", "djFait", "dashFait",
          "monIndex", "mesPoints", "auSol", "maTaille",
          "ptsTmp", "obDist", "recul", "precPts", "surPlat", "monX",
          "bonusPts", "pieceRecu", "platRecu", "stompFait", "tempsMur"]:
    IA.addvar(n)
PIECE = Target("Piece")
for n in ["pX", "pY", "pLoc", "pClone"]:
    PIECE.addvar(n)
for n in ["monSlot", "monY", "monX"]:
    PLAT.addvar(n)
for n in ["estClone", "nuageV"]:
    NUAGE.addvar(n)
for n in ["monSlot", "iLoc", "jLoc", "maGen", "typeTmp",
          "tailleTmp", "nbEv", "monType", "monX", "xPrev", "pousse", "hautTmp",
          "baseX", "dirObs", "tObs", "baseY"]:
    OBS.addvar(n)
for n in ["estClone"]:
    POINT.addvar(n)
for n in ["vx", "vy", "spark", "sparkT", "sparkI"]:
    POP.addvar(n)

G = "g\u00e9n\u00e9ration"
GENE = "g\u00e8ne du meilleur"
GENEB = "g\u00e8ne recul"
GENEC = "g\u00e8ne marche"
SURVG = "survivants saut"
SURVB = "survivants recul"
SURVC = "survivants marche"
SURVD = "survivants double"
SURVE = "survivants dash"
GENED = "g\u00e8ne double"
GENEE = "g\u00e8ne dash"
FORCE = "force saut"
GRAV = "gravit\u00e9"
BONUS = "bonus arriv\u00e9e"
PENAL = "p\u00e9nalit\u00e9"
TOBS = "taille obs"

def clamp(var, lo, hi):
    return (
        ("if", ("cmp", "<", V(var), lo), ("set", var, lo)),
        ("if", ("cmp", ">", V(var), hi), ("set", var, hi)))

MON_GAME = ["niveau", G, "record", "vivants", "vitesse", "apprentissage", "temps"]
MON_STATS = [G, "record", GENE, GENEB, GENEC, GENED, GENEE, "population", "mutation", "vitesse", "intervalle",
             FORCE, GRAV, BONUS, PENAL, TOBS, "survivants"]

def show_mons(names):
    return [("showvar", n) for n in names]

def hide_mons(names):
    return [("hidevar", n) for n in names]

# ---- Stage : initialisation puis menu principal (ecran Menu avec boutons)
flaghat(STAGE, 60, 20,
    ("backdrop", "Menu"),
    ("set", G, 0),
    ("set", "record", 0),
    ("set", "niveau", 1),
    ("set", "vitesse", DEF_VITESSE),
    ("set", "population", DEF_POPULATION),
    ("set", "mutation", DEF_MUTATION),
    ("set", "intervalle", DEF_INTERVALLE),
    ("set", "mode", 1),
    ("set", "finX", FIN_NIVEAU_X),
    ("set", "tempsMax", TEMPS_GENERATION),
    ("set", "nbEvExtra", 0),
    ("set", "mutationBase", DEF_MUTATION),
    ("set", "precBest", 0),
    ("set", "stagn", 0),
    ("set", GENE, 30),
    ("set", GENEB, 15),
    ("set", GENEC, 30),
    ("set", GENED, 20),
    ("set", GENEE, 10),
    ("set", FORCE, 14),
    ("set", GRAV, 1),
    ("set", BONUS, 20),
    ("set", PENAL, 1),
    ("set", TOBS, 100),
    ("set", "d\u00e9marr\u00e9", 0),
    ("set", "temps", 60),
    ("set", "tailleObstacle", 100),
    ("set", "ecranStats", 0),
    ("set", "cameraX", 0),
    ("set", "leaderX", -225),
    ("deleteall", "histo"),
    ("deleteall", SURVG),
    ("deleteall", SURVB),
    ("deleteall", SURVC),
    ("set", "survivants", 0),
    *hide_mons(MON_GAME + MON_STATS))

# ---- Plateforme : CAMERA qui suit le bot de tete (monde de 4600 px de large)
# (sur un sprite : le stopother de la scene ne doit pas la tuer)
# + compte a rebours de la generation (temps imparti : 60 s) : ce thread n'est
# jamais arrete par le stopother du Stage, contrairement aux scripts du Stage
flaghat(PLAT, 60, 900,
    ("forever",
        ("set", "cameraX", ("op", "-", V("leaderX"), 160)),
        ("if", ("cmp", "<", V("cameraX"), 0),
            ("set", "cameraX", 0)),
        ("if", ("cmp", ">", V("cameraX"), ("op", "-", V("finX"), 200)),
            ("set", "cameraX", ("op", "-", V("finX"), 200))),
        ("if", ("cmp", "=", V("d\u00e9marr\u00e9"), 1),
            ("set", "temps", ("op", "-", V("tempsMax"), ("timer",))),
            ("if", ("cmp", "<", V("temps"), 0),
                ("set", "temps", 0)))))

# ---- Stage : bouton JOUER -> ecran de choix du mode de jeu (6 modes proposes)
bcasthat(STAGE, "choixMode", 60, 300,
    ("backdrop", "ChoixMode"))

# ---- Stage : lancement de la simulation avec le mode choisi
bcasthat(STAGE, "lancerJeu", 60, 320,
    ("stopother",),
    ("broadcast", "tue"),
    ("set", G, 1),
    ("set", "record", 0),
    ("set", "niveau", 1),
    ("set", "vitesse", DEF_VITESSE),
    ("set", "finX", FIN_NIVEAU_X),
    ("set", "tempsMax", TEMPS_GENERATION),
    ("set", "nbEvExtra", 0),
    ("set", GENE, 30),
    ("set", GENEB, 15),
    ("set", GENEC, 30),
    ("set", GENED, 20),
    ("set", GENEE, 10),
    ("deleteall", SURVG),
    ("deleteall", SURVB),
    ("deleteall", SURVC),
    ("deleteall", SURVD),
    ("deleteall", SURVE),
    ("set", "survivants", 0),
    ("if", ("cmp", "=", V("mode"), 2),
        ("set", "tempsMax", 25),
        ("change", "vitesse", 2),
        ("set", "nbEvExtra", -4)),
    ("if", ("cmp", "=", V("mode"), 3),
        ("set", "tempsMax", 90),
        ("set", "finX", 6800),
        ("set", "nbEvExtra", 6)),
    ("if", ("cmp", "=", V("mode"), 5),
        ("set", "tempsMax", 40),
        ("set", "nbEvExtra", 8),
        ("set", "mutation", ("op", "+", V("mutation"), 8))),
    ("if", ("cmp", "=", V("mode"), 6),
        ("set", "tempsMax", 60),
        ("set", "nbEvExtra", -6)),
    ("set", "bossHP", 0),
    *clamp("vitesse", 4, 12),
    *clamp("mutation", 2, 40),
    ("set", "mutationBase", V("mutation")),
    ("set", "precBest", 0),
    ("set", "stagn", 0),
    ("set", "d\u00e9marr\u00e9", 1),
    ("backdrop", "Jeu"),
    ("set", "ecranStats", 0),
    *show_mons(MON_GAME),
    ("broadcast", "effacePoints"),
    ("broadcast", "demarrer"))

# ---- Stage : bouton OPTIONS -> reglages (contraintes de la simulation)
bcasthat(STAGE, "options", 60, 450,
    ("ask", "\U0001F916 Population d'IA ? (5 \u00e0 50, vide = inchang\u00e9)"),
    ("if", ("not", ("cmp", "=", ("answer",), "")),
        ("set", "population", ("answer",)),) + clamp("population", 5, 50),
    ("ask", "Mutation \u00b1 ? (2 \u00e0 40, vide = inchang\u00e9)"),
    ("if", ("not", ("cmp", "=", ("answer",), "")),
        ("set", "mutation", ("answer",)),) + clamp("mutation", 2, 40),
    ("ask", "Vitesse de d\u00e9part ? (4 \u00e0 10, vide = inchang\u00e9)"),
    ("if", ("not", ("cmp", "=", ("answer",), "")),
        ("set", "vitesse", ("answer",)),) + clamp("vitesse", 4, 10),
    ("ask", "Intervalle des vagues en s ? (1 \u00e0 3, ex : 1.5, vide = inchang\u00e9)"),
    ("if", ("not", ("cmp", "=", ("answer",), "")),
        ("set", "intervalle", ("answer",)),) + clamp("intervalle", 1, 3),
    ("ask", "Force du saut ? (8 \u00e0 20, vide = inchang\u00e9)"),
    ("if", ("not", ("cmp", "=", ("answer",), "")),
        ("set", FORCE, ("answer",)),) + clamp(FORCE, 8, 20),
    ("ask", "Gravit\u00e9 ? (1 = lune, 3 = lourd, vide = inchang\u00e9)"),
    ("if", ("not", ("cmp", "=", ("answer",), "")),
        ("set", GRAV, ("answer",)),) + clamp(GRAV, 1, 3),
    ("ask", "Bonus d'arriv\u00e9e ? (10 \u00e0 50, vide = inchang\u00e9)"),
    ("if", ("not", ("cmp", "=", ("answer",), "")),
        ("set", BONUS, ("answer",)),) + clamp(BONUS, 10, 50),
    ("ask", "P\u00e9nalit\u00e9 de mort ? (0 \u00e0 5, vide = inchang\u00e9)"),
    ("if", ("not", ("cmp", "=", ("answer",), "")),
        ("set", PENAL, ("answer",)),) + clamp(PENAL, 0, 5),
    ("ask", "Taille des obstacles en % ? (60 \u00e0 140, vide = inchang\u00e9)"),
    ("if", ("not", ("cmp", "=", ("answer",), "")),
        ("set", TOBS, ("answer",)),) + clamp(TOBS, 60, 140))

# ---- Stage : bouton STATS -> ecran de statistiques avec graphique
bcasthat(STAGE, "voirStats", 60, 700,
    ("backdrop", "Stats"),
    ("hidevar", "vivants"),
    ("hidevar", "niveau"),
    *show_mons(MON_STATS),
    ("set", "ecranStats", 1),
    ("hidevar", "apprentissage"),
    ("broadcast", "majGraph"))

# ---- Stage : bouton MENU -> retour au menu principal (stoppe la partie en cours)
bcasthat(STAGE, "retourMenu", 60, 830,
    ("stopother",),
    ("broadcast", "tue"),
    ("set", "d\u00e9marr\u00e9", 0),
    ("backdrop", "Menu"),
    ("set", "ecranStats", 0),
    ("broadcast", "effacePoints"),
    *hide_mons(MON_GAME + MON_STATS))

# ---- Stage : boucle des generations (apres le menu)
bcasthat(STAGE, "demarrer", 60, 620,
    ("deleteall", "genes"),
    ("deleteall", "genesB"),
    ("deleteall", "fitness"),
    ("forever",
        ("if", ("cmp", "=", V("bestFit"), 0),
            ("deleteall", SURVC)),
        ("if", ("cmp", ">", V("bestFit"), V("precBest")),
            ("set", "precBest", V("bestFit")),
            ("set", "stagn", 0)),
        ("if", ("cmp", "<", V("bestFit"), ("op", "+", V("precBest"), 0.5)),
            ("change", "stagn", 1)),
        ("ifelse", ("cmp", ">", V("stagn"), 2),
            [("set", "mutation", ("op", "+", V("mutationBase"), 12)),
             *clamp("mutation", 2, 40)],
            [("set", "mutation", V("mutationBase"))]),
        ("deleteall", "genes"),
        ("deleteall", "genesB"),
        ("deleteall", "genesC"),
        ("deleteall", "genesD"),
        ("deleteall", "genesE"),
        ("deleteall", "fitness"),
        ("set", "indexClones", 0),
        ("set", "apprentissage", ("op", "+", 15,
            ("op", "*", 10, ("op", "-", V(G), 1)))),
        ("if", ("cmp", ">", V("apprentissage"), 100),
            ("set", "apprentissage", 100)),
        ("set", "niveauFini", 0),
        ("broadcast", "nouveauNiveau"),
        ("waituntil", ("cmp", "=", V("niveauFini"), 1)),
        ("set", "leaderX", -225),
        ("set", "vivants", V("population")),
        ("repeat", V("population"),
            ("change", "indexClones", 1),
            ("ifelse", ("cmp", ">", ("length", SURVG), 0),
                [("set", "geneTmp", ("item", SURVG,
                    ("rand", 1, ("length", SURVG)))),
                 ("if", ("not", ("cmp", ">", ("rand", 1, 100), V("mutation"))),
                     ("set", "geneTmp", ("op", "+", V("geneTmp"),
                         ("rand", ("op", "*", V("mutation"), -1), V("mutation")))))],
                [("set", "geneTmp", ("rand", 0, 120))]),
            ("if", ("cmp", "<", V("geneTmp"), 0),
                ("set", "geneTmp", 0)),
            ("if", ("cmp", ">", V("geneTmp"), 120),
                ("set", "geneTmp", 120)),
            ("addlist", "genes", V("geneTmp")),
            ("ifelse", ("cmp", ">", ("length", SURVB), 0),
                [("set", "geneTmp", ("item", SURVB,
                    ("rand", 1, ("length", SURVB)))),
                 ("if", ("not", ("cmp", ">", ("rand", 1, 100), V("mutation"))),
                     ("set", "geneTmp", ("op", "+", V("geneTmp"),
                         ("rand", ("op", "*", V("mutation"), -1), V("mutation")))))],
                [("set", "geneTmp", ("rand", 0, 35))]),
            ("if", ("cmp", "<", V("geneTmp"), 0),
                ("set", "geneTmp", 0)),
            ("if", ("cmp", ">", V("geneTmp"), 35),
                ("set", "geneTmp", 35)),
            ("addlist", "genesB", V("geneTmp")),
            ("ifelse", ("cmp", ">", ("length", SURVC), 0),
                [("set", "geneTmp", ("item", SURVC,
                    ("rand", 1, ("length", SURVC)))),
                 ("if", ("not", ("cmp", ">", ("rand", 1, 100), V("mutation"))),
                     ("set", "geneTmp", ("op", "+", V("geneTmp"),
                         ("rand", ("op", "*", V("mutation"), -1), V("mutation")))))],
                [("set", "geneTmp", ("rand", -40, 100))]),
            ("if", ("cmp", "<", V("geneTmp"), -100),
                ("set", "geneTmp", -100)),
            ("if", ("cmp", ">", V("geneTmp"), 100),
                ("set", "geneTmp", 100)),
            ("addlist", "genesC", V("geneTmp")),
            ("ifelse", ("cmp", ">", ("length", SURVD), 0),
                [("set", "geneTmp", ("item", SURVD,
                    ("rand", 1, ("length", SURVD)))),
                 ("if", ("not", ("cmp", ">", ("rand", 1, 100), V("mutation"))),
                     ("set", "geneTmp", ("op", "+", V("geneTmp"),
                         ("rand", ("op", "*", V("mutation"), -1), V("mutation")))))],
                [("set", "geneTmp", ("rand", 0, 100))]),
            *clamp("geneTmp", 0, 100),
            ("addlist", "genesD", V("geneTmp")),
            ("ifelse", ("cmp", ">", ("length", SURVE), 0),
                [("set", "geneTmp", ("item", SURVE,
                    ("rand", 1, ("length", SURVE)))),
                 ("if", ("not", ("cmp", ">", ("rand", 1, 100), V("mutation"))),
                     ("set", "geneTmp", ("op", "+", V("geneTmp"),
                         ("rand", ("op", "*", V("mutation"), -1), V("mutation")))))],
                [("set", "geneTmp", ("rand", 0, 100))]),
            *clamp("geneTmp", 0, 100),
            ("addlist", "genesE", V("geneTmp")),
            ("addlist", "fitness", 0),
            ("cloneof", "IA")),
        ("resettimer",),
        ("waituntil", ("or",
            ("cmp", "=", V("vivants"), 0),
            ("cmp", ">", ("timer",), V("tempsMax")))),
        ("broadcast", "tue"),
        ("waituntil", ("cmp", "=", V("vivants"), 0)),
        ("set", "nbSurv", ("mathop", "floor",
            ("op", "/", V("population"), 2))),
        ("if", ("cmp", "<", V("nbSurv"), 1),
            ("set", "nbSurv", 1)),
        ("repeat", ("op", "-", V("population"), V("nbSurv")),
            ("set", "worstFit", 999999),
            ("set", "worstI", 1),
            ("set", "i", 1),
            ("repeat", V("population"),
                ("if", ("and",
                    ("cmp", "<", ("item", "fitness", V("i")), V("worstFit")),
                    ("cmp", ">", ("item", "fitness", V("i")), -1)),
                    ("set", "worstFit", ("item", "fitness", V("i"))),
                    ("set", "worstI", V("i"))),
                ("change", "i", 1)),
            ("replace", "fitness", V("worstI"), -1)),
        ("deleteall", SURVG),
        ("deleteall", SURVB),
        ("deleteall", SURVC),
        ("deleteall", SURVD),
        ("deleteall", SURVE),
        ("set", "i", 1),
        ("repeat", V("population"),
            ("if", ("cmp", ">", ("item", "fitness", V("i")), -1),
                ("addlist", SURVG, ("item", "genes", V("i"))),
                ("addlist", SURVB, ("item", "genesB", V("i"))),
                ("addlist", SURVC, ("item", "genesC", V("i"))),
                ("addlist", SURVD, ("item", "genesD", V("i"))),
                ("addlist", SURVE, ("item", "genesE", V("i")))),
            ("change", "i", 1)),
        ("set", "survivants", ("length", SURVG)),
        ("if", ("cmp", "=", V("ecranStats"), 0),
            ("broadcast", "selection")),
        ("set", "i", 1),
        ("set", "bestFit", 0),
        ("set", "bestI", 1),
        ("repeat", ("length", "fitness"),
            ("if", ("cmp", ">", ("item", "fitness", V("i")), V("bestFit")),
                ("set", "bestFit", ("item", "fitness", V("i"))),
                ("set", "bestI", V("i"))),
            ("change", "i", 1)),
        ("if", ("cmp", ">", V("bestFit"), V("record")),
            ("set", "record", V("bestFit")),
            ("broadcast", "recordBanner")),
        ("addlist", "histo", V("bestFit")),
        ("if", ("cmp", ">", ("length", "histo"), 30),
            ("delete", "histo", 1)),
        ("if", ("cmp", "=", V("ecranStats"), 1),
            ("broadcast", "majGraph")),
        ("set", GENE, ("item", "genes", V("bestI"))),
        ("set", GENEB, ("item", "genesB", V("bestI"))),
        ("set", GENEC, ("item", "genesC", V("bestI"))),
        ("set", GENED, ("item", "genesD", V("bestI"))),
        ("set", GENEE, ("item", "genesE", V("bestI"))),
        ("change", G, 1),
        ("change", "vitesse", 0.2),
        ("if", ("cmp", ">", V("bestFit"), ("op", "+", 1, V("niveau"))),
            ("change", "niveau", 1),
            ("change", "vitesse", 0.3),
            ("if", ("cmp", ">", V("vitesse"), 12),
                ("set", "vitesse", 12)),
            ("broadcast", "niveauUp"))))

# ---- IA : atterrissage sur les iles flottantes (EN DESCENDANT uniquement)
# le bot se pose sur une ile s'il tombe dans sa fenetre, et retombe dans le
# vide s'il en sort par les cotes : impossible de rester en l'air (anti-vol)
def atterri_plat(n):
    return ("if", ("and",
        ("cmp", "=", V("auSol"), 0),
        ("cmp", "<", ("item", "platX", n), 9000),
        ("cmp", ">", V("monX"), ("op", "-", ("item", "platX", n), 45)),
        ("cmp", "<", V("monX"), ("op", "+", ("item", "platX", n), 45)),
        ("cmp", "<", ("ypos",), ("op", "+", ("item", "platY", n), 14)),
        ("cmp", ">", ("ypos",), ("op", "-", ("item", "platY", n), 12))),
        ("sety", ("op", "+", ("item", "platY", n), 5)),
        ("set", "vy", 0),
        ("set", "auSol", 1))


def quitte_plat(n):
    return ("if", ("and",
        ("cmp", "<", ("item", "platX", n), 9000),
        ("cmp", ">", V("monX"), ("op", "-", ("item", "platX", n), 45)),
        ("cmp", "<", V("monX"), ("op", "+", ("item", "platX", n), 45)),
        ("cmp", ">", ("ypos",), ("op", "-", ("item", "platY", n), 10)),
        ("cmp", "<", ("ypos",), ("op", "+", ("item", "platY", n), 40))),
        ("set", "surPlat", 1))

# ---- IA : obstacle le plus proche DEVANT moi (scan deroule des 6 slots)
def scan_devant(n):
    return ("if", ("and",
        ("cmp", "=", ("item", "slotVivant", n), 1),
        ("cmp", ">", ("item", "slotX", n), ("op", "-", V("monX"), 12))),
        ("if", ("cmp", "<",
            ("op", "-", ("item", "slotX", n), V("monX")), V("obDist")),
            ("set", "obDist", ("op", "-", ("item", "slotX", n), V("monX")))))

# ---- IA : obstacle deja franchi (compte les obstacles derriere moi)
def compte_slot(n):
    return ("if", ("and",
        ("cmp", "=", ("item", "slotVivant", n), 1),
        ("cmp", "<", ("item", "slotX", n), ("op", "-", V("monX"), 12))),
        ("change", "ptsTmp", 1))

# ---- IA : vie d'un clone (LES BOTS BOUGENT EUX-MEMES)
# le clone recopie lui-meme indexClones (global) : la boucle de la scene rend la
# main apres chaque iteration, donc la valeur lue est bien celle de sa creation
# 3 canaux INDEPENDANTS (peuvent s'activer en meme temps : 2 ou 3 actions a la
# fois) : canal marche (gene marche : signe = direction, valeur = chance de
# marcher), canal saut (gene du meilleur = distance de declenchement) et canal
# recul (gene recul = il recule a gauche pour prendre de l'elan)
def decision_bot():
    return (
        ("ifelse", ("cmp", ">", V("monGeneC"), 10),
            [("if", ("cmp", "<", ("rand", 1, 100), V("monGeneC")),
                ("change", "monX", ("op", "/", V("vitesse"), 3)))],
            [("if", ("cmp", "<", V("monGeneC"), -10),
                ("if", ("cmp", "<", ("rand", 1, 100),
                    ("op", "*", -1, V("monGeneC"))),
                    ("change", "monX",
                        ("op", "*", ("op", "/", V("vitesse"), 3), -1))))]),
        ("if", ("cmp", "<", V("obDist"), V("monGene")),
            ("set", "vy", V(FORCE)),
            ("set", "auSol", 0)),
        ("if", ("and",
            ("cmp", "<", V("obDist"), V("monGene2")),
            ("cmp", "<", V("recul"), 12)),
            ("change", "monX", ("op", "*", ("op", "/", V("vitesse"), 9), -1)),
            ("change", "recul", 1)))

clonehat(IA, 60, 20,
    ("set", "monIndex", V("indexClones")),
    ("set", "monGene", ("item", "genes", V("monIndex"))),
    ("set", "monGene2", ("item", "genesB", V("monIndex"))),
    ("set", "monGeneC", ("item", "genesC", V("monIndex"))),
    ("set", "monGeneD", ("item", "genesD", V("monIndex"))),
    ("set", "monGeneE", ("item", "genesE", V("monIndex"))),
    ("set", "djFait", 0),
    ("set", "dashFait", 0),
    ("set", "stompFait", 0),
    ("show",),
    ("set", "monX", ("op", "+", -225, ("rand", 0, 15))),
    ("goto", ("op", "-", V("monX"), V("cameraX")), -65),
    ("set", "vy", 0),
    ("set", "mesPoints", 0),
    ("set", "bonusPts", 0),
    ("set", "pieceRecu", 0),
    ("set", "platRecu", 0),
    ("set", "auSol", 1),
    ("set", "recul", 0),
    ("set", "precPts", 0),
    ("set", "tempsMur", 0),
    ("forever",
        ("if", ("not", ("touching", "Obstacle")),
            ("set", "stompFait", 0)),
        ("if", ("cmp", "=", V("auSol"), 0),
            ("changey", V("vy")),
            ("change", "vy", ("op", "*", -1, V(GRAV))),
            ("if", ("cmp", "<", ("ypos",), -65),
                ("sety", -65),
                ("set", "vy", 0),
                ("set", "auSol", 1)),
            ("ifelse", ("cmp", ">", ("rand", 1, 100), V("apprentissage")),
                [],
                [("if", ("and",
                    ("cmp", "=", V("djFait"), 0),
                    ("cmp", "<", ("rand", 1, 100), V("monGeneD"))),
                    ("set", "vy", ("op", "*", V(FORCE), 0.85)),
                    ("set", "djFait", 1)),
                 ("if", ("and",
                    ("cmp", "=", V("dashFait"), 0),
                    ("cmp", "<", ("rand", 1, 100), V("monGeneE"))),
                    ("change", "monX", ("op", "/", V("vitesse"), 2)),
                    ("set", "dashFait", 1))])),
        ("if", ("cmp", "=", V("auSol"), 1),
            ("set", "djFait", 0),
            ("set", "dashFait", 0)),
        ("if", ("and",
            ("cmp", "=", V("auSol"), 0),
            ("cmp", "<", V("vy"), 0)),
            atterri_plat(1), atterri_plat(2), atterri_plat(3),
            atterri_plat(4), atterri_plat(5), atterri_plat(6),
            atterri_plat(7), atterri_plat(8), atterri_plat(9), atterri_plat(10),
            atterri_plat(11), atterri_plat(12), atterri_plat(13),
            atterri_plat(14), atterri_plat(15), atterri_plat(16),
            atterri_plat(17), atterri_plat(18)),
        ("set", "surPlat", 0),
        quitte_plat(1), quitte_plat(2), quitte_plat(3),
        quitte_plat(4), quitte_plat(5), quitte_plat(6),
        quitte_plat(7), quitte_plat(8), quitte_plat(9), quitte_plat(10),
        quitte_plat(11), quitte_plat(12), quitte_plat(13),
        quitte_plat(14), quitte_plat(15), quitte_plat(16),
        quitte_plat(17), quitte_plat(18),
        ("if", ("and",
            ("cmp", "=", V("auSol"), 1),
            ("cmp", ">", ("ypos",), -63),
            ("cmp", "=", V("surPlat"), 0)),
            ("set", "auSol", 0)),
        ("if", ("and",
            ("cmp", "=", V("platRecu"), 0),
            ("and",
                ("cmp", "=", V("auSol"), 1),
                ("cmp", ">", V("surPlat"), 0))),
            ("set", "platRecu", 1),
            ("change", "bonusPts", 1)),
        ("if", ("and",
            ("cmp", "=", V("pieceRecu"), 0),
            ("touching", "Piece")),
            ("set", "pieceRecu", 1),
            ("ifelse", ("cmp", "=", V("mode"), 4),
                [("change", "bonusPts", 6)],
                [("change", "bonusPts", 2)]),
            ("sound", "coin")),
        ("if", ("cmp", "=", V("auSol"), 1),
            ("set", "obDist", 9999),
            *[scan_devant(n) for n in range(1, 31)],
            ("if", ("cmp", ">", V("obDist"),
                ("op", "+", V("monGene2"), 60)),
                ("set", "recul", 0)),
            ("ifelse", ("cmp", ">", ("rand", 1, 100), V("apprentissage")),
                [("if", ("cmp", "=", ("rand", 1, 5), 1),
                    ("change", "monX", ("op", "*", ("op", "/", V("vitesse"), 9), -1))),
                 ("if", ("cmp", ">", ("rand", 1, 5), 2),
                    ("change", "monX", ("op", "/", V("vitesse"), 9))),
                 ("if", ("cmp", "<", ("rand", 1, 100), 8),
                    ("set", "vy", V(FORCE)),
                    ("set", "auSol", 0))],
                [*decision_bot()])),
        ("if", ("cmp", "=", V("auSol"), 0),
            ("change", "monX", ("op", "/", V("vitesse"), 3))),
        ("if", ("cmp", "<", V("monX"), -235),
            ("set", "monX", -235)),
        ("ifelse", ("cmp", "<", V("monX"), MUR_GAUCHE_X),
            [("change", "tempsMur", 1),
             ("if", ("cmp", ">", V("tempsMur"), TEMPS_MUR_LIMITE),
                ("change", "bonusPts", -PENALITE_MUR))],
            [("set", "tempsMur", 0)]),
        ("if", ("cmp", ">", V("monX"), V("leaderX")),
            ("set", "leaderX", V("monX"))),
        ("setx", ("op", "-", V("monX"), V("cameraX"))),
        ("ifelse", ("cmp", "=", V("monX"), V("leaderX")),
            [("seteffect", "ghost", 0)],
            [("seteffect", "ghost", 42)]),
        ("ifelse", ("cmp", ">", V("vy"), 0),
            [("setsize", 112)],
            [("ifelse", ("cmp", "<", V("vy"), 0),
                [("setsize", 90)],
                [("setsize", 100)])]),
        ("set", "ptsTmp", 0),
        *[compte_slot(n) for n in range(1, 31)],
        ("set", "mesPoints", ("op", "+", V("ptsTmp"), V("bonusPts"))),
        ("if", ("cmp", ">", V("mesPoints"), V("precPts")),
            ("broadcast", "bravo")),
        ("set", "precPts", V("mesPoints")),
        ("if", ("cmp", ">", V("monX"), V("finX")),
            ("ifelse", ("cmp", ">", V("mesPoints"), 0),
                [("replace", "fitness", V("monIndex"),
                    ("op", "+", V("mesPoints"), V(BONUS))),
                 ("broadcast", "arrivee")],
                [("replace", "fitness", V("monIndex"), 0),
                 ("broadcast", "oups")]),
            ("change", "vivants", -1),
            ("hide",),
            ("deleteclone",)),
        ("if", ("and",
            ("cmp", "=", V("auSol"), 0),
            ("cmp", "<", V("vy"), 0),
            ("cmp", ">", V("bossHP"), 0),
            ("cmp", "=", V("stompFait"), 0),
            ("cmp", "<", ("mathop", "abs",
                ("op", "-", V("monX"), V("bossX"))), 77),
            ("cmp", ">", ("ypos",), ("op", "+", V("bossY"), 20))),
            ("set", "vy", ("op", "*", V(FORCE), 1.1)),
            ("set", "stompFait", 1),
            ("change", "bossHP", -1),
            ("change", "bonusPts", 3),
            ("if", ("cmp", "<", V("bossHP"), 1),
                ("change", "bonusPts", 5))),
        ("if", ("and",
            ("touching", "Obstacle"),
            ("cmp", "=", V("stompFait"), 0)),
            ("replace", "fitness", V("monIndex"), 0),
            ("if", ("cmp", ">", V("mesPoints"), V(PENAL)),
                ("replace", "fitness", V("monIndex"),
                    ("op", "-", V("mesPoints"), V(PENAL)))),
            ("sound", "boom"),
            ("change", "vivants", -1),
            ("hide",),
            ("broadcast", "oups"),
            ("deleteclone",))))

# ---- IA : fin forcee (timeout de generation)
# garde-fou : les sprites originaux (monIndex = 0) ne touchent a rien
# temps imparti ecoule : fitness = points + progression vers l'arrivee
# (monX/500, plafonne a ~+9) : les bots les plus proches de la fin sont sautes
# en priorite, et ceux qui ont fini gardent leur bonus d'arrivee (10 a 50)
bcasthat(IA, "tue", 460, 20,
    ("if", ("cmp", ">", V("monIndex"), 0),
        ("replace", "fitness", V("monIndex"),
            ("op", "+", V("mesPoints"), ("op", "/", V("monX"), 500))),
        ("if", ("cmp", "<", ("item", "fitness", V("monIndex")), 0),
            ("replace", "fitness", V("monIndex"), 0)),
        ("change", "vivants", -1),
        ("deleteclone",)))


# ---- Boutons : visibilite (init au drapeau, puis selon l'ecran) + clic
# les boutons n'apparaissent qu'apres le drapeau vert : ainsi les boucles du jeu
# (obstacles, positions) sont toujours initialisees avant de pouvoir cliquer
for BTN, action in ((BTN_PLAY, "choixMode"), (BTN_STATS, "voirStats"),
                    (BTN_OPT, "options")):
    flaghat(BTN, 60, 20,
        ("if", ("cmp", "=", V("d\u00e9marr\u00e9"), 0), ("show",)),
        ("if", ("cmp", "=", V("d\u00e9marr\u00e9"), 1), ("hide",)))
    backdrophat(BTN, "Menu", 60, 100, ("show",))
    backdrophat(BTN, "ChoixMode", 60, 140, ("hide",))
    backdrophat(BTN, "Jeu", 60, 180, ("hide",))
    backdrophat(BTN, "Stats", 60, 260, ("hide",))
    clickedhat(BTN, 60, 340, ("broadcast", action))
    flaghat(BTN, 60, 420,
        ("forever", ("ifelse", ("touching", "_mouse_"),
            [("setsize", 108)],
            [("setsize", 100)])))

# ---- Bouton MODE : cycle Classique -> Sprint -> Marathon -> Tresor -> Chaos
flaghat(BTN_MODE, 60, 20,
    ("if", ("cmp", "=", V("d\u00e9marr\u00e9"), 0), ("show",)),
    ("if", ("cmp", "=", V("d\u00e9marr\u00e9"), 1), ("hide",)))
backdrophat(BTN_MODE, "Menu", 60, 100, ("show",))
backdrophat(BTN_MODE, "ChoixMode", 60, 140, ("hide",))
backdrophat(BTN_MODE, "Jeu", 60, 180, ("hide",))
backdrophat(BTN_MODE, "Stats", 60, 260, ("hide",))
clickedhat(BTN_MODE, 60, 340,
    ("change", "mode", 1),
    ("if", ("cmp", ">", V("mode"), len(MODE_LABELS)), ("set", "mode", 1)),
    *[("if", ("cmp", "=", V("mode"), k + 1), ("costume", name))
      for k, name in enumerate(MODE_LABELS)])
flaghat(BTN_MODE, 60, 500,
    ("forever", ("ifelse", ("touching", "_mouse_"),
        [("setsize", 108)],
        [("setsize", 100)])))

# ---- Ecran de choix du mode : ouvert par le bouton JOUER. Un gros bouton par
# mode : cliquer un mode le selectionne et lance la simulation direct
for k, btn in enumerate(MODE_BTNS, 1):
    flaghat(btn, 60, 20, ("hide",))
    backdrophat(btn, "Menu", 60, 100, ("hide",))
    backdrophat(btn, "ChoixMode", 60, 140, ("show",))
    backdrophat(btn, "Jeu", 60, 180, ("hide",))
    backdrophat(btn, "Stats", 60, 220, ("hide",))
    clickedhat(btn, 60, 260,
        ("set", "mode", k),
        ("broadcast", "lancerJeu"))
    flaghat(btn, 60, 340,
        ("forever", ("ifelse", ("touching", "_mouse_"),
            [("setsize", 108)],
            [("setsize", 100)])))

flaghat(BTN_BACK, 60, 20,
    ("if", ("cmp", "=", V("d\u00e9marr\u00e9"), 0), ("hide",)),
    ("if", ("cmp", "=", V("d\u00e9marr\u00e9"), 1), ("show",)))
backdrophat(BTN_BACK, "Menu", 60, 100, ("hide",))
backdrophat(BTN_BACK, "ChoixMode", 60, 140, ("show",))
backdrophat(BTN_BACK, "Jeu", 60, 180, ("show",))
backdrophat(BTN_BACK, "Stats", 60, 260, ("show",))
clickedhat(BTN_BACK, 60, 340, ("broadcast", "retourMenu"))
flaghat(BTN_BACK, 60, 420,
    ("forever", ("ifelse", ("touching", "_mouse_"),
        [("setsize", 108)],
        [("setsize", 100)])))

# ---- Nuages : decore qui defile en parallaxe (vitesse liee au jeu)
flaghat(NUAGE, 60, 20, ("hide",), ("set", "estClone", 0))
backdrophat(NUAGE, "Menu", 60, 100, ("hide",))
backdrophat(NUAGE, "ChoixMode", 60, 140, ("hide",))
backdrophat(NUAGE, "Stats", 60, 180, ("hide",))
backdrophat(NUAGE, "Jeu", 60, 260,
    ("goto", -60, 120),
    ("show",),
    ("cloneof", "_myself_"),
    ("cloneof", "_myself_"))
clonehat(NUAGE, 60, 420,
    ("set", "estClone", 1),
    ("goto", ("rand", -240, 260), ("rand", 60, 160)),
    ("set", "nuageV", ("op", "/", ("rand", 3, 8), 10)),
    ("forever",
        ("changex", ("op", "*", V("vitesse"), ("op", "*", V("nuageV"), -0.1))),
        ("if", ("cmp", "<", ("xpos",), -280),
            ("goto", 290, ("rand", 60, 160)))))
bcasthat(NUAGE, "tue", 60, 700,
    ("if", ("cmp", "=", V("estClone"), 1),
        ("deleteclone",)))

# ---- Annonce : banniere NIVEAU SUPERIEUR affichee 2 secondes
flaghat(ANNONCE, 60, 20, ("hide",))
bcasthat(ANNONCE, "niveauUp", 60, 120,
    ("sound", "niveau"),
    ("front",),
    ("costume", "Banniere"),
    ("goto", 0, 60),
    ("show",),
    ("wait", 2),
    ("hide",))
bcasthat(ANNONCE, "recordBanner", 60, 240,
    ("sound", "fanfare"),
    ("front",),
    ("costume", "record"),
    ("goto", 0, 60),
    ("show",),
    ("wait", 2),
    ("hide",))

# ---- Pop : RECOMPENSES visuelles des IA
# +1 ⭐ quand une IA depasse un obstacle, croix rouge quand elle meurt,
# drapeau +20 quand une IA franchit la ligne d'arrivee
flaghat(POP, 60, 20, ("hide",))
backdrophat(POP, "Menu", 60, 100, ("hide",))
backdrophat(POP, "Stats", 60, 180, ("hide",))
# garde-fou : les clones-étincelles ne relancent pas les effets
bcasthat(POP, "bravo", 60, 260,
    ("if", ("cmp", "=", V("spark"), 0),
        ("costume", "plus"),
        ("goto", ("rand", -80, 80), ("rand", 30, 70)),
        ("front",),
        ("show",),
        ("wait", 0.4),
        ("hide",)))
bcasthat(POP, "oups", 60, 480,
    ("if", ("cmp", "=", V("spark"), 0),
        ("costume", "croix"),
        ("goto", ("rand", -80, 80), ("rand", -10, 30)),
        ("front",),
        ("show",),
        ("wait", 0.4),
        ("hide",),
        ("set", "sparkI", 0),
        ("repeat", 5,
            ("change", "sparkI", 1),
            ("set", "vx", ("rand", -7, 7)),
            ("set", "vy", ("rand", 1, 8)),
            ("cloneof", "_myself_"))))
bcasthat(POP, "arrivee", 60, 700,
    ("if", ("cmp", "=", V("spark"), 0),
        ("costume", "arrivee"),
        ("goto", 0, 40),
        ("front",),
        ("show",),
        ("wait", 1),
        ("hide",)))
bcasthat(POP, "selection", 60, 940,
    ("if", ("cmp", "=", V("spark"), 0),
        ("costume", "selection"),
        ("goto", 0, 40),
        ("front",),
        ("show",),
        ("wait", 1),
        ("hide",)))
# étincelle d'explosion : un clone s'envole, retombe et rétrécit
clonehat(POP, 60, 1200,
    ("if", ("cmp", "=", V("spark"), 0),
        ("set", "spark", 1),
        ("set", "sparkT", 0),
        ("costume", "spark"),
        ("changex", ("rand", -6, 6)),
        ("changey", ("rand", -6, 6)),
        ("setsize", 90),
        ("front",),
        ("show",),
        ("repeat", 13,
            ("changex", V("vx")),
            ("changey", V("vy")),
            ("change", "vy", -1.4),
            ("change", "sparkT", 1),
            ("setsize", ("op", "-", 90, ("op", "*", 7, V("sparkT"))))),
        ("deleteclone",)))

# ---- Point : GRAPHIQUE de la recompense (ecran Stats)
# un clone = un point de la courbe : x = generation, y = recompense du meilleur.
# la liste histo garde les 30 dernieres generations
def graph_axes():
    return ("if", ("cmp", "=", V("estClone"), 0),
        ("set", "graphI", 0),
        ("repeatuntil", ("cmp", ">", V("graphI"), ("length", "histo")),
            ("change", "graphI", 1),
            ("if", ("not", ("cmp", ">", V("graphI"), ("length", "histo"))),
                ("set", "graphX", ("op", "+", -218, ("op", "*", 13, V("graphI")))),
                ("set", "graphY", ("op", "+", -120,
                    ("op", "*", 5, ("item", "histo", V("graphI"))))),
                ("if", ("cmp", ">", V("graphY"), 55),
                    ("set", "graphY", 55)),
                ("if", ("cmp", "<", V("graphY"), -120),
                    ("set", "graphY", -120)),
                ("cloneof", "_myself_"))))

flaghat(POINT, 60, 20, ("hide",), ("set", "estClone", 0))
backdrophat(POINT, "Menu", 60, 100, ("hide",))
bcasthat(POINT, "majGraph", 60, 180,
    graph_axes())
clonehat(POINT, 60, 420,
    ("set", "estClone", 1),
    ("if", ("cmp", "=", V("ecranStats"), 1),
        ("goto", V("graphX"), V("graphY")),
        ("show",)))
bcasthat(POINT, "effacePoints", 60, 620,
    ("if", ("cmp", "=", V("estClone"), 1),
        ("deleteclone",)))
bcasthat(POINT, "tue", 60, 720,
    ("if", ("cmp", "=", V("estClone"), 1),
        ("deleteclone",)))

# ---- Obstacle : slots (6 places max)
def libere_slot():
    return (
        ("replace", "slotVivant", V("monSlot"), 0),
        ("replace", "slotX", V("monSlot"), 9999))

flaghat(OBS, 60, 20,
    ("hide",),
    ("deleteall", "slotX"),
    ("deleteall", "slotVivant"),
    ("repeat", 30,
        ("addlist", "slotX", 9999),
        ("addlist", "slotVivant", 0)))

def cherche_slot():
    return (
        ("set", "jLoc", 1),
        ("set", "slotIdx", 0),
        ("repeatuntil", ("or",
            ("cmp", ">", V("slotIdx"), 0),
            ("cmp", ">", V("jLoc"), 30)),
            ("ifelse", ("and",
                ("cmp", "<", V("jLoc"), 31),
                ("cmp", "=", ("item", "slotVivant", V("jLoc")), 0)),
                [("set", "slotIdx", V("jLoc"))],
                [("change", "jLoc", 1)])))

def cherche_plat():
    return (
        ("set", "jLoc2", 1),
        ("set", "platIdx", 0),
        ("repeatuntil", ("or",
            ("cmp", ">", V("platIdx"), 0),
            ("cmp", ">", V("jLoc2"), 18)),
            ("ifelse", ("and",
                ("cmp", "<", V("jLoc2"), 19),
                ("cmp", "=", ("item", "platX", V("jLoc2")), 9999)),
                [("set", "platIdx", V("jLoc2"))],
                [("change", "jLoc2", 1)])))

# ---- Obstacle : NIVEAU STATIQUE de la generation (auto-genere UNE fois)
# tout le niveau est pose d'un coup : obstacles et plateformes IMMOBILES a des
# positions fixes. Ce sont les IA qui se deplacent elles-memes (droite/gauche/
# saut). Un nouveau niveau est genere quand tous les bots sont morts ou que le
# dernier a franchi la ligne d'arrivee
def etape_niveau():
    return (
        ("set", "xSpawn", ("op", "+", 300,
            ("op", "+", ("op", "*",
                ("op", "/", ("op", "-", V("finX"), 400), ("op", "+", V("nbEv"), 1)),
                ("op", "-", V("iLoc"), 1)),
                ("rand", -130, 170)))),
        ("if", ("cmp", "<", V("xSpawn"), ("op", "+", V("xPrev"), ESPACEMENT_MIN)),
            ("set", "xSpawn", ("op", "+", V("xPrev"), ESPACEMENT_MIN))),
        ("if", ("cmp", ">", V("xSpawn"), ("op", "-", V("finX"), 50)),
            ("set", "xSpawn", ("op", "-", V("finX"), 50))),
        ("set", "xPrev", V("xSpawn")),
        ("set", "typeTmp", ("rand", 1, 100)),
        ("ifelse", ("and",
            ("cmp", "<", V("typeTmp"), 16),
            ("cmp", "<", V("ilesPrevues"), 15)),
            [("set", "typeTmp", 5)],
            [("if", ("cmp", "<", V("typeTmp"), 16),
                ("set", "typeTmp", 1))]),
        ("ifelse", ("and",
            ("cmp", ">", V("typeTmp"), 15),
            ("cmp", "<", V("typeTmp"), 30),
            ("cmp", "<", V("ilesPrevues"), 18)),
            [("set", "typeTmp", 4)],
            [("if", ("and",
                ("cmp", ">", V("typeTmp"), 15),
                ("cmp", "<", V("typeTmp"), 30)),
                ("set", "typeTmp", 2))]),
        ("if", ("and",
            ("cmp", ">", V("typeTmp"), 29),
            ("cmp", "<", V("typeTmp"), 38)),
            ("set", "typeTmp", 1)),
        ("if", ("and",
            ("cmp", ">", V("typeTmp"), 37),
            ("cmp", "<", V("typeTmp"), 44)),
            ("set", "typeTmp", 2)),
        ("if", ("and",
            ("cmp", ">", V("typeTmp"), 43),
            ("cmp", "<", V("typeTmp"), 49)),
            ("set", "typeTmp", 3)),
        ("if", ("and",
            ("cmp", ">", V("typeTmp"), 48),
            ("cmp", "<", V("typeTmp"), 54)),
            ("set", "typeTmp", 6)),
        ("if", ("and",
            ("cmp", ">", V("typeTmp"), 53),
            ("cmp", "<", V("typeTmp"), 59)),
            ("set", "typeTmp", 7)),
        ("if", ("and",
            ("cmp", ">", V("typeTmp"), 58),
            ("cmp", "<", V("typeTmp"), 63)),
            ("set", "typeTmp", 8)),
        ("if", ("and",
            ("cmp", ">", V("typeTmp"), 62),
            ("cmp", "<", V("typeTmp"), 68)),
            ("set", "typeTmp", 9)),
        ("if", ("and",
            ("cmp", ">", V("typeTmp"), 67),
            ("cmp", "<", V("typeTmp"), 72)),
            ("set", "typeTmp", 10)),
        ("if", ("and",
            ("cmp", ">", V("typeTmp"), 71),
            ("cmp", "<", V("typeTmp"), 76)),
            ("set", "typeTmp", 11)),
        ("if", ("and",
            ("cmp", ">", V("typeTmp"), 75),
            ("cmp", "<", V("typeTmp"), 79)),
            ("set", "typeTmp", 12)),
        ("if", ("and",
            ("cmp", ">", V("typeTmp"), 78),
            ("cmp", "<", V("typeTmp"), 82)),
            ("set", "typeTmp", 13)),
        ("if", ("and",
            ("cmp", ">", V("typeTmp"), 81),
            ("cmp", "<", V("typeTmp"), 85)),
            ("set", "typeTmp", 14)),
        ("if", ("and",
            ("cmp", ">", V("typeTmp"), 84),
            ("cmp", "<", V("typeTmp"), 89)),
            ("set", "typeTmp", 15)),
        ("if", ("cmp", ">", V("typeTmp"), 88),
            ("set", "typeTmp", 16)),
        ("set", "tailleTmp", ("op", "+", V(TOBS), ("rand", -20, 20))),
        ("if", ("cmp", ">", V("tailleTmp"), 135),
            ("set", "tailleTmp", 135)),
        ("if", ("cmp", "<", V("tailleTmp"), 70),
            ("set", "tailleTmp", 70)),
        ("if", ("cmp", "=", V("typeTmp"), 5),
            ("set", "tailleTmp", 240)),
        ("if", ("cmp", "=", V("typeTmp"), 7),
            ("set", "tailleTmp", 90)),
        ("if", ("cmp", "=", V("typeTmp"), 8),
            ("set", "tailleTmp", 140)),
        ("if", ("cmp", "=", V("typeTmp"), 9),
            ("set", "tailleTmp", 110)),
        ("if", ("cmp", "=", V("typeTmp"), 10),
            ("set", "tailleTmp", 110)),
        ("if", ("cmp", "=", V("typeTmp"), 11),
            ("set", "tailleTmp", 110)),
        ("if", ("cmp", "=", V("typeTmp"), 12),
            ("set", "tailleTmp", 130)),
        ("if", ("cmp", "=", V("typeTmp"), 13),
            ("set", "tailleTmp", 130)),
        ("if", ("cmp", "=", V("typeTmp"), 14),
            ("set", "tailleTmp", 160)),
        ("if", ("cmp", "=", V("typeTmp"), 15),
            ("set", "tailleTmp", 150)),
        ("if", ("cmp", "=", V("typeTmp"), 16),
            ("set", "tailleTmp", 150)),
        ("ifelse", ("cmp", "=", V("typeTmp"), 4),
            [("set", "hautTmp", ("rand", -52, 5))],
            [("set", "hautTmp", -1000)]),
        ("if", ("cmp", "=", V("typeTmp"), 10),
            ("set", "hautTmp", -8)),
        ("if", ("cmp", "=", V("typeTmp"), 14),
            ("set", "hautTmp", -12)),
        ("addlist", "lvlType", V("typeTmp")),
        ("addlist", "lvlD", V("xSpawn")),
        ("addlist", "lvlHaut", V("hautTmp")),
        ("addlist", "lvlTaille", V("tailleTmp")),
        ("if", ("cmp", "=", V("typeTmp"), 4),
            ("change", "ilesPrevues", 1)),
        ("if", ("cmp", "=", V("typeTmp"), 5),
            ("addlist", "lvlType", 4),
            ("addlist", "lvlD", ("op", "-", V("xSpawn"), 110)),
            ("addlist", "lvlHaut", 28),
            ("addlist", "lvlTaille", V(TOBS)),
            ("addlist", "lvlType", 4),
            ("addlist", "lvlD", ("op", "+", V("xSpawn"), 90)),
            ("addlist", "lvlHaut", 34),
            ("addlist", "lvlTaille", V(TOBS)),
            ("addlist", "lvlType", 4),
            ("addlist", "lvlD", ("op", "+", V("xSpawn"), 220)),
            ("addlist", "lvlHaut", 30),
            ("addlist", "lvlTaille", V(TOBS)),
            ("change", "ilesPrevues", 3),
            ("set", "xPrev", ("op", "+", V("xSpawn"), 220))),
        ("if", ("cmp", "=", V("typeTmp"), 4),
            ("ifelse", ("cmp", "<", ("rand", 1, 100), 40),
                [("addlist", "lvlType", 6),
                 ("addlist", "lvlD", V("xSpawn")),
                 ("addlist", "lvlHaut", ("op", "+", V("hautTmp"), 20)),
                 ("addlist", "lvlTaille", V(TOBS))],
                [("if", ("cmp", "=", V("mode"), 4),
                    ("if", ("cmp", "<", ("rand", 1, 100), 80),
                        ("addlist", "piecesX", V("xSpawn")),
                        ("addlist", "piecesY", ("op", "+", V("hautTmp"), 20)))),
                 ("if", ("and",
                     ("not", ("cmp", "=", V("mode"), 4)),
                     ("cmp", "<", ("rand", 1, 100), 40)),
                     ("addlist", "piecesX", V("xSpawn")),
                     ("addlist", "piecesY", ("op", "+", V("hautTmp"), 20)))])),
        ("if", ("and",
            ("cmp", "<", V("typeTmp"), 4),
            ("cmp", "=", V("mode"), 4),
            ("cmp", "<", ("rand", 1, 100), 70)),
            ("addlist", "piecesX", ("op", "+", V("xSpawn"), 80)),
            ("addlist", "piecesY", -42)),
        ("if", ("and",
            ("cmp", "<", V("typeTmp"), 4),
            ("not", ("cmp", "=", V("mode"), 4)),
            ("cmp", "<", ("rand", 1, 100), 25)),
            ("addlist", "piecesX", ("op", "+", V("xSpawn"), 80)),
            ("addlist", "piecesY", -42)),
        ("if", ("and",
            ("cmp", "<", V("typeTmp"), 4),
            ("cmp", "<", ("rand", 1, 100), 30)),
            ("addlist", "lvlType", ("rand", 1, 3)),
            ("addlist", "lvlD", ("op", "+", V("xSpawn"), 140)),
            ("addlist", "lvlHaut", -1000),
            ("addlist", "lvlTaille", ("op", "+", V(TOBS), ("rand", -25, 0)))),
        ("if", ("and",
            ("cmp", "<", V("typeTmp"), 4),
            ("cmp", "<", ("rand", 1, 100), 25)),
            ("addlist", "lvlType", 6),
            ("addlist", "lvlD", ("op", "+", V("xSpawn"), 40)),
            ("addlist", "lvlHaut", -1000),
            ("addlist", "lvlTaille", 70)))

bcasthat(OBS, "nouveauNiveau", 60, 20,
    ("set", "maGen", V(G)),
    ("deleteall", "lvlType"),
    ("deleteall", "lvlD"),
    ("deleteall", "lvlHaut"),
    ("deleteall", "lvlTaille"),
    ("deleteall", "piecesX"),
    ("deleteall", "piecesY"),
    ("set", "nbEv", 2),
    ("change", "nbEv", ("op", "*", V("niveau"), 3)),
    ("change", "nbEv", V("nbEvExtra")),
    ("if", ("cmp", ">", V("nbEv"), NB_EV_MAX),
        ("set", "nbEv", NB_EV_MAX)),
    ("if", ("cmp", "<", V("nbEv"), 2),
        ("set", "nbEv", 2)),
    ("set", "xPrev", -1000),
    ("set", "ilesPrevues", 0),
    ("set", "iLoc", 0),
    ("repeatuntil", ("cmp", ">", V("iLoc"), V("nbEv")),
        ("change", "iLoc", 1),
        ("if", ("not", ("cmp", ">", V("iLoc"), V("nbEv"))),
            *etape_niveau())),
    ("set", "bossHP", 0),
    ("if", ("cmp", "=", V("mode"), 6),
        ("addlist", "lvlType", 17),
        ("addlist", "lvlD", ("op", "-", V("finX"), 250)),
        ("addlist", "lvlHaut", -27),
        ("addlist", "lvlTaille", 140)),
    ("set", "nbTotal", ("length", "lvlD")),
    ("set", "iLoc", 0),
    ("repeatuntil", ("or",
        ("cmp", ">", V("iLoc"), V("nbTotal")),
        ("or",
            ("cmp", "=", V("d\u00e9marr\u00e9"), 0),
            ("cmp", "<", V(G), V("maGen")))),
        ("change", "iLoc", 1),
        ("if", ("not", ("cmp", ">", V("iLoc"), V("nbTotal"))),
            ("set", "xSpawn", ("item", "lvlD", V("iLoc"))),
            ("if", ("cmp", "=", ("item", "lvlType", V("iLoc")), 4),
                *cherche_plat(),
                ("if", ("cmp", ">", V("platIdx"), 0),
                    ("set", "hauteurPlat", ("item", "lvlHaut", V("iLoc"))),
                    ("cloneof", "Plateforme"))),
            ("if", ("not", ("cmp", "=", ("item", "lvlType", V("iLoc")), 4)),
                *cherche_slot(),
                ("if", ("cmp", ">", V("slotIdx"), 0),
                    ("replace", "slotVivant", V("slotIdx"), 1),
                    ("set", "tailleObstacle", ("item", "lvlTaille", V("iLoc"))),
                    ("set", "typeObstacle", ("item", "lvlType", V("iLoc"))),
                    ("set", "yObstacle", ("item", "lvlHaut", V("iLoc"))),
                    ("cloneof", "_myself_"))))),
    ("if", ("or",
        ("cmp", "=", V("d\u00e9marr\u00e9"), 0),
        ("cmp", "<", V(G), V("maGen"))),
        ("broadcast", "tue")),
    ("if", ("cmp", "=", V("d\u00e9marr\u00e9"), 1),
        ("broadcast", "piecesPretes")),
    ("set", "niveauFini", 1))

# ---- Obstacle : vie d'un clone (IMMOBILE : pose une fois a sa place fixe)
# publie sa position dans slotX une seule fois ; libere son slot uniquement
# quand le broadcast tue arrête la generation
clonehat(OBS, 60, 900,
    ("set", "monSlot", V("slotIdx")),
    ("set", "maTaille", V("tailleObstacle")),
    ("set", "monType", V("typeObstacle")),
    ("set", "monX", V("xSpawn")),
    ("set", "pousse", 15),
    ("set", "baseX", V("xSpawn")),
    ("set", "baseY", V("yObstacle")),
    ("set", "dirObs", 1),
    ("set", "tObs", ("rand", 0, 59)),
    ("ifelse", ("cmp", ">", V("monSlot"), 0),
        [("ifelse", ("cmp", "<", V("yObstacle"), -900),
            [("goto", ("op", "-", V("monX"), V("cameraX")), ("op", "+", -80,
                ("op", "/", ("op", "*", 30, V("maTaille")), 100)))],
            [("goto", ("op", "-", V("monX"), V("cameraX")), V("yObstacle"))]),
         ("setsize", 15),
         ("if", ("cmp", "=", V("monType"), 1), ("costume", "cactus")),
         ("if", ("cmp", "=", V("monType"), 2), ("costume", "rocher")),
         ("if", ("cmp", "=", V("monType"), 3), ("costume", "buisson")),
         ("if", ("cmp", "=", V("monType"), 5), ("costume", "mur")),
         ("if", ("cmp", "=", V("monType"), 6), ("costume", "pique")),
         ("if", ("cmp", "=", V("monType"), 7), ("costume", "trou")),
         ("if", ("cmp", "=", V("monType"), 8), ("costume", "fosse")),
         ("if", ("cmp", "=", V("monType"), 9), ("costume", "marcheur")),
         ("if", ("cmp", "=", V("monType"), 10), ("costume", "volant")),
         ("if", ("cmp", "=", V("monType"), 11), ("costume", "rouleau")),
         ("if", ("cmp", "=", V("monType"), 12), ("costume", "brasier")),
         ("if", ("cmp", "=", V("monType"), 13), ("costume", "scie")),
         ("if", ("cmp", "=", V("monType"), 14), ("costume", "plafond")),
         ("if", ("cmp", "=", V("monType"), 15), ("costume", "tour")),
         ("if", ("cmp", "=", V("monType"), 16), ("costume", "lave")),
         ("if", ("cmp", "=", V("monType"), 17),
             ("costume", "boss"),
             ("set", "bossHP", 3),
             ("set", "bossX", V("monX")),
             ("set", "bossY", V("baseY"))),
         ("show",),
         ("replace", "slotX", V("monSlot"), V("monX")),
         ("forever",
             ("change", "tObs", 1),
             ("setx", ("op", "-", V("monX"), V("cameraX"))),
             ("ifelse", ("cmp", "<", ("op", "-", V("monX"), V("cameraX")), -280),
                 [("hide",)],
                 [("show",)]),
             ("if", ("cmp", "<", V("pousse"), 100),
                 ("change", "pousse", 25)),
             ("if", ("cmp", ">", V("pousse"), 100),
                 ("set", "pousse", 100)),
             ("setsize", ("op", "/",
                 ("op", "*", V("maTaille"), V("pousse")), 100)),
             ("if", ("cmp", "=", V("monType"), 9),
                 ("change", "monX", ("op", "*", 0.9, V("dirObs"))),
                 ("if", ("cmp", ">", V("monX"), ("op", "+", V("baseX"), 50)),
                     ("set", "dirObs", -1)),
                 ("if", ("cmp", "<", V("monX"), ("op", "-", V("baseX"), 50)),
                     ("set", "dirObs", 1))),
             ("if", ("cmp", "=", V("monType"), 10),
                 ("sety", ("op", "+", V("baseY"),
                     ("op", "*", 20, ("mathop", "sin", ("op", "*", 5, V("tObs"))))))),
             ("if", ("cmp", "=", V("monType"), 11),
                 ("change", "monX", -1.1),
                 ("if", ("cmp", "<", V("monX"), ("op", "-", V("baseX"), 170)),
                     ("set", "monX", ("op", "+", V("baseX"), 50)))),
             ("if", ("cmp", "=", V("monType"), 12),
                 ("ifelse", ("cmp", "<", ("op", "%", V("tObs"), 60), 30),
                     [("show",), ("costume", "brasier")],
                     [("hide",)])),
             ("if", ("cmp", "=", V("monType"), 13),
                 ("turn", 24)),
             ("if", ("cmp", "=", V("monType"), 17),
                 ("set", "bossX", V("monX")),
                 ("set", "bossY", V("baseY")),
                 ("ifelse", ("cmp", ">", V("leaderX"), V("monX")),
                     [("set", "dirObs", 1)],
                     [("set", "dirObs", -1)]),
                 ("change", "monX", ("op", "*", 0.8, V("dirObs"))),
                 ("if", ("cmp", ">", V("monX"), ("op", "+", V("baseX"), 160)),
                     ("set", "monX", ("op", "+", V("baseX"), 160))),
                 ("if", ("cmp", "<", V("monX"), ("op", "-", V("baseX"), 160)),
                     ("set", "monX", ("op", "-", V("baseX"), 160))),
                 ("if", ("cmp", "<", V("bossHP"), 1),
                     *libere_slot(),
                     ("set", "bossX", 99999),
                     ("set", "bossY", -999),
                     ("deleteclone",))))],
        [("deleteclone",)]))

# ---- Obstacle : fin forcee (timeout de generation)
# garde-fou : l'original (monSlot = 0) ne fait rien
bcasthat(OBS, "tue", 460, 20,
    ("if", ("cmp", ">", V("monSlot"), 0),) + libere_slot() + (("deleteclone",),))

# ---- Piece : pieces dorees a ramasser (+2 recompense par IA qui la touche)
# posees par le generateur (apres certains obstacles au sol, sur certaines iles)
# : immobiles, suivent la camera, se cachent derriere elle, supprimees a la fin
# de la generation. Chaque bot ne ramasse chaque piece qu'une fois (pieceRecu).
flaghat(PIECE, 60, 20, ("hide",))
backdrophat(PIECE, "Menu", 60, 100, ("hide",))
backdrophat(PIECE, "Stats", 60, 180, ("hide",))
bcasthat(PIECE, "piecesPretes", 60, 260,
    ("set", "pClone", 0),
    ("set", "pLoc", 0),
    ("repeatuntil", ("or",
        ("cmp", ">", V("pLoc"), ("length", "piecesX")),
        ("cmp", "=", V("d\u00e9marr\u00e9"), 0)),
        ("change", "pLoc", 1),
        ("if", ("not", ("cmp", ">", V("pLoc"), ("length", "piecesX"))),
            ("set", "pX", ("item", "piecesX", V("pLoc"))),
            ("set", "pY", ("item", "piecesY", V("pLoc"))),
            ("cloneof", "_myself_"))))
bcasthat(PIECE, "tue", 460, 460,
    ("if", ("cmp", ">", V("pClone"), 0),
        ("deleteclone",)))
clonehat(PIECE, 60, 700,
    ("set", "pClone", 1),
    ("goto", ("op", "-", V("pX"), V("cameraX")), V("pY")),
    ("show",),
    ("forever",
        ("setx", ("op", "-", V("pX"), V("cameraX"))),
        ("ifelse", ("cmp", "<", ("op", "-", V("pX"), V("cameraX")), -280),
            [("hide",)],
            [("show",)])))

# ---- Plateforme : iles flottantes (18 slots max)
# chaque plateforme publie sa position reelle dans platX/platY a chaque image :
# les IA y atterrissent dessus ; le parcours (sprite Obstacle) decide quand et
# a quelle hauteur les creer
flaghat(PLAT, 60, 20,
    ("hide",),
    ("deleteall", "platX"),
    ("deleteall", "platY"),
    ("repeat", 18,
        ("addlist", "platX", 9999),
        ("addlist", "platY", 0)))

backdrophat(PLAT, "Menu", 60, 100, ("hide",))
backdrophat(PLAT, "Stats", 60, 180, ("hide",))

clonehat(PLAT, 60, 700,
    ("set", "monSlot", V("platIdx")),
    ("set", "monY", V("hauteurPlat")),
    ("set", "monX", V("xSpawn")),
    ("ifelse", ("cmp", ">", V("monSlot"), 0),
        [("goto", ("op", "-", V("monX"), V("cameraX")), V("monY")),
         ("show",),
         ("replace", "platX", V("monSlot"), V("monX")),
         ("replace", "platY", V("monSlot"), V("monY")),
         ("forever", ("setx", ("op", "-", V("monX"), V("cameraX"))))],
        [("deleteclone",)]))

bcasthat(PLAT, "tue", 460, 100,
    ("if", ("cmp", ">", V("monSlot"), 0),
        ("replace", "platX", V("monSlot"), 9999),
        ("deleteclone",)))

# ---------------------------------------------------------------- assets
def sound_wav(samples, rate=22050):
    import io, struct, wave
    buf = io.BytesIO()
    w = wave.open(buf, "wb")
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(rate)
    frames = b"".join(struct.pack("<h", max(-32767, min(32767, int(s * 32767))))
                      for s in samples)
    w.writeframes(frames)
    w.close()
    return buf.getvalue()

def tone(freq, dur, vol=0.6, sweep_to=None):
    n = int(22050 * dur)
    out = []
    import math
    ph = 0.0
    for i in range(n):
        t = i / n
        f = freq if sweep_to is None else freq + (sweep_to - freq) * t
        ph += 2 * math.pi * f / 22050
        env = (1 - t) * (1 - t)
        out.append(vol * env * math.sin(ph))
    return out

def noise_burst(dur, vol=0.5):
    import math, random
    random.seed(7)
    n = int(22050 * dur)
    out = []
    for i in range(n):
        t = i / n
        env = (1 - t) * (1 - t)
        out.append(vol * env * (random.random() * 2 - 1) * math.sin(math.pi * t))
    return out

BOOM_WAV = sound_wav(noise_burst(0.28, 0.55) +
                     [a + b for a, b in zip(noise_burst(0.28, 0.3),
                      tone(170, 0.28, 0.8, sweep_to=40))])
COIN_WAV = sound_wav(tone(988, 0.09, 0.5) + tone(1319, 0.14, 0.5))
FANFARE_WAV = sound_wav(tone(523, 0.13, 0.55) + tone(659, 0.13, 0.55) +
                        tone(784, 0.13, 0.55) + tone(1047, 0.30, 0.6))
NIVEAU_WAV = sound_wav(tone(250, 0.45, 0.5, sweep_to=950) +
                       tone(1250, 0.2, 0.25))

def svg(w, h, body):
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" '
            'viewBox="0 0 %d %d">%s</svg>' % (w, h, w, h, body))

IA_SVG = svg(26, 26,
    '<defs>'
    '<radialGradient id="face" cx="0.42" cy="0.35" r="0.95">'
    '<stop offset="0" stop-color="#fff8f0"/><stop offset="0.55" stop-color="#f7e4da"/>'
    '<stop offset="1" stop-color="#d99f96"/></radialGradient>'
    '<linearGradient id="horns" x1="0" y1="0" x2="0" y2="1">'
    '<stop offset="0" stop-color="#ff7a4d"/><stop offset="0.5" stop-color="#e63946"/>'
    '<stop offset="1" stop-color="#6b0e1c"/></linearGradient>'
    '<radialGradient id="eyeg" cx="0.5" cy="0.5" r="0.5">'
    '<stop offset="0" stop-color="#ff2e2e" stop-opacity="0.85"/>'
    '<stop offset="1" stop-color="#ff2e2e" stop-opacity="0"/></radialGradient>'
    '</defs>'
    '<polygon points="5.5,6.5 8,0.5 10.5,5" fill="url(#horns)" stroke="#3d0710" stroke-width="1" stroke-linejoin="round"/>'
    '<polygon points="20.5,6.5 18,0.5 15.5,5" fill="url(#horns)" stroke="#3d0710" stroke-width="1" stroke-linejoin="round"/>'
    '<polygon points="7,5.5 8.2,2.6 9.3,4.6" fill="#ffd95e" opacity="0.9"/>'
    '<polygon points="19,5.5 17.8,2.6 16.7,4.6" fill="#ffd95e" opacity="0.9"/>'
    '<circle cx="13" cy="13.5" r="11.5" fill="#1a070b" opacity="0.35"/>'
    '<circle cx="13" cy="13.5" r="11" fill="url(#face)" stroke="#1a070b" stroke-width="2"/>'
    '<ellipse cx="8" cy="7.5" rx="3" ry="1.6" fill="#ffffff" opacity="0.55"/>'
    '<circle cx="9" cy="11.5" r="4.6" fill="url(#eyeg)"/>'
    '<circle cx="17" cy="11.5" r="4.6" fill="url(#eyeg)"/>'
    '<circle cx="9" cy="11.5" r="3" fill="#ff2e2e" stroke="#7a1020" stroke-width="0.8"/>'
    '<circle cx="17" cy="11.5" r="3" fill="#ff2e2e" stroke="#7a1020" stroke-width="0.8"/>'
    '<circle cx="9.4" cy="11.9" r="1.5" fill="#1a070b"/><circle cx="16.6" cy="11.9" r="1.5" fill="#1a070b"/>'
    '<circle cx="8.3" cy="10.3" r="0.9" fill="#ffffff"/><circle cx="16.3" cy="10.3" r="0.9" fill="#ffffff"/>'
    '<path d="M 8 17 Q 13 22.5 18 17 Q 13 19.5 8 17 Z" fill="#4a0714" stroke="#1a070b" stroke-width="1"/>'
    '<polygon points="9.5,17.6 11,17.9 10.2,19.4" fill="#f5efe6"/>'
    '<polygon points="12.3,18.3 13.7,18.3 13,19.8" fill="#f5efe6"/>'
    '<polygon points="15,17.9 16.5,17.6 15.8,19.4" fill="#f5efe6"/>')

OBS_SVG = svg(24, 60,
    '<defs>'
    '<linearGradient id="cact" x1="0" y1="0" x2="1" y2="0">'
    '<stop offset="0" stop-color="#571b26"/><stop offset="0.45" stop-color="#7a2c3a"/>'
    '<stop offset="1" stop-color="#2b0a12"/></linearGradient>'
    '<radialGradient id="crackg" cx="0.5" cy="0.5" r="0.5">'
    '<stop offset="0" stop-color="#ff2e2e" stop-opacity="0.9"/>'
    '<stop offset="1" stop-color="#ff2e2e" stop-opacity="0"/></radialGradient>'
    '</defs>'
    '<ellipse cx="12" cy="58.5" rx="13" ry="3" fill="#0d0205" opacity="0.55"/>'
    '<polygon points="-6,27 4,21.5 4,30.5" fill="#4a1420" stroke="#1a070b" stroke-width="1.5" stroke-linejoin="round"/>'
    '<polygon points="30,17 20,12.5 20,21.5" fill="#4a1420" stroke="#1a070b" stroke-width="1.5" stroke-linejoin="round"/>'
    '<polygon points="4,58 6.5,5 12,1 17.5,5 20,58" fill="url(#cact)" stroke="#1a070b" stroke-width="2" stroke-linejoin="round"/>'
    '<polygon points="6.5,5 12,1 17.5,5 12,8.5" fill="#8d3546" stroke="#1a070b" stroke-width="1" stroke-linejoin="round"/>'
    '<line x1="7" y1="10" x2="6" y2="56" stroke="#2b0a12" stroke-width="1.2" opacity="0.8"/>'
    '<line x1="17" y1="10" x2="18" y2="56" stroke="#2b0a12" stroke-width="1.2" opacity="0.8"/>'
    '<line x1="12" y1="9" x2="12" y2="57" stroke="#571b26" stroke-width="1" opacity="0.6"/>'
    '<circle cx="12" cy="24" r="5.5" fill="url(#crackg)"/>'
    '<polyline points="9,13 12,18 10,24 13.5,30.5" stroke="#ff4d4d" stroke-width="1.7" fill="none" stroke-linecap="round"/>'
    '<polyline points="15.5,19 13,26 16.5,34 14,43" stroke="#ff4d4d" stroke-width="1.4" fill="none" stroke-linecap="round"/>'
    '<polyline points="10,40 12,44 10.5,49" stroke="#ff7a4d" stroke-width="1.1" fill="none" stroke-linecap="round" opacity="0.8"/>'
    '<circle cx="9.2" cy="13.5" r="0.9" fill="#ffb3b3"/>'
    '<circle cx="13.6" cy="31" r="0.9" fill="#ffb3b3"/>'
    '<polygon points="5,52 8,49.5 7.5,53.5" fill="#571b26"/>'
    '<polygon points="17,54 19.5,51 20,55" fill="#571b26"/>')

MENU_SCENE = (
    '<defs>'
    '<linearGradient id="sky" x1="0" y1="0" x2="0" y2="1">'
    '<stop offset="0" stop-color="#0d0106"/><stop offset="0.4" stop-color="#3d0714"/>'
    '<stop offset="0.75" stop-color="#7a1626"/><stop offset="1" stop-color="#a4253a"/></linearGradient>'
    '<radialGradient id="moonglow" cx="0.5" cy="0.5" r="0.5">'
    '<stop offset="0" stop-color="#ff5540" stop-opacity="0.5"/>'
    '<stop offset="0.55" stop-color="#ff3b3b" stop-opacity="0.18"/>'
    '<stop offset="1" stop-color="#ff3b3b" stop-opacity="0"/></radialGradient>'
    '<radialGradient id="moonface" cx="0.42" cy="0.38" r="0.85">'
    '<stop offset="0" stop-color="#ff9d7a"/><stop offset="0.6" stop-color="#ff5540"/>'
    '<stop offset="1" stop-color="#c22a3a"/></radialGradient>'
    '<linearGradient id="hotel" x1="0" y1="0" x2="0" y2="1">'
    '<stop offset="0" stop-color="#2b0a14"/><stop offset="1" stop-color="#12030a"/></linearGradient>'
    '<radialGradient id="signglow" cx="0.5" cy="0.5" r="0.5">'
    '<stop offset="0" stop-color="#ff4fa3" stop-opacity="0.55"/>'
    '<stop offset="1" stop-color="#ff4fa3" stop-opacity="0"/></radialGradient>'
    '<linearGradient id="sol" x1="0" y1="0" x2="0" y2="1">'
    '<stop offset="0" stop-color="#1d0810"/><stop offset="1" stop-color="#05010a"/></linearGradient>'
    '<radialGradient id="vig1" cx="0.5" cy="0.45" r="0.72">'
    '<stop offset="0.62" stop-color="#000000" stop-opacity="0"/>'
    '<stop offset="1" stop-color="#000000" stop-opacity="0.5"/></radialGradient>'
    '</defs>'
    '<rect width="480" height="360" fill="url(#sky)"/>'
    '<ellipse cx="80" cy="70" rx="95" ry="95" fill="url(#moonglow)"/>'
    '<circle cx="80" cy="70" r="26" fill="url(#moonface)"/>'
    '<circle cx="72" cy="62" r="6" fill="#c22a3a" opacity="0.55"/>'
    '<circle cx="90" cy="78" r="4" fill="#c22a3a" opacity="0.45"/>'
    '<circle cx="82" cy="58" r="2.5" fill="#c22a3a" opacity="0.4"/>'
    '<polygon points="384,36 389.4,52 406,52 392.5,61.8 397.6,78 384,68.4 370.4,78 375.5,61.8 362,52 378.6,52" '
    'fill="#ffd95e" stroke="#a8821a" stroke-width="1.2" stroke-linejoin="round"/>'
    '<polygon points="384,42 387.4,52 397,52 389.5,58 392.5,68 384,62 375.5,68 378.5,58 371,52 380.6,52" '
    'fill="#a4253a" opacity="0.85"/>'
    '<circle cx="60" cy="150" r="1.6" fill="#ffb3b3"/><circle cx="130" cy="110" r="1.2" fill="#ffb3b3"/>'
    '<circle cx="220" cy="70" r="1.8" fill="#ffb3b3"/><circle cx="320" cy="120" r="1.2" fill="#ffb3b3"/>'
    '<circle cx="150" cy="90" r="1.4" fill="#ffd0d0"/><circle cx="430" cy="170" r="1.6" fill="#ffb3b3"/>'
    '<circle cx="260" cy="42" r="1.1" fill="#ffd0d0"/><circle cx="180" cy="140" r="1.1" fill="#ffd0d0"/>'
    '<circle cx="400" cy="130" r="1.3" fill="#ffd0d0"/><circle cx="40" cy="105" r="1.1" fill="#ffd0d0"/>'
    '<polygon points="432,88 433.6,93 439,93 434.5,96.2 436,101 432,98 428,101 429.5,96.2 425,93 430.4,93" fill="#ffd95e" opacity="0.9"/>'
    '<rect x="12" y="196" width="44" height="104" fill="#16040a" stroke="#05010a" stroke-width="2"/>'
    '<rect x="18" y="206" width="8" height="11" fill="#f4c430" opacity="0.75"/>'
    '<rect x="34" y="206" width="8" height="11" fill="#f4c430" opacity="0.5"/>'
    '<rect x="18" y="228" width="8" height="11" fill="#f4c430" opacity="0.6"/>'
    '<rect x="34" y="228" width="8" height="11" fill="#ff7a4d" opacity="0.55"/>'
    '<rect x="18" y="250" width="8" height="11" fill="#f4c430" opacity="0.45"/>'
    '<rect x="34" y="250" width="8" height="11" fill="#f4c430" opacity="0.65"/>'
    '<polygon points="12,196 34,182 56,196" fill="#1d060c" stroke="#05010a" stroke-width="2"/>'
    '<rect x="378" y="186" width="58" height="114" fill="#16040a" stroke="#05010a" stroke-width="2"/>'
    '<rect x="386" y="198" width="9" height="12" fill="#f4c430" opacity="0.7"/>'
    '<rect x="404" y="198" width="9" height="12" fill="#ff7a4d" opacity="0.55"/>'
    '<rect x="422" y="198" width="9" height="12" fill="#f4c430" opacity="0.6"/>'
    '<rect x="386" y="222" width="9" height="12" fill="#f4c430" opacity="0.5"/>'
    '<rect x="404" y="222" width="9" height="12" fill="#f4c430" opacity="0.75"/>'
    '<rect x="422" y="222" width="9" height="12" fill="#ff7a4d" opacity="0.5"/>'
    '<rect x="386" y="246" width="9" height="12" fill="#f4c430" opacity="0.55"/>'
    '<rect x="404" y="246" width="9" height="12" fill="#f4c430" opacity="0.45"/>'
    '<rect x="422" y="246" width="9" height="12" fill="#f4c430" opacity="0.65"/>'
    '<polygon points="378,186 407,170 436,186" fill="#1d060c" stroke="#05010a" stroke-width="2"/>'
    '<polygon points="448,214 476,214 476,300 448,300" fill="#10030a"/>'
    '<rect x="138" y="128" width="204" height="176" fill="url(#hotel)" stroke="#05010a" stroke-width="2.5"/>'
    '<polygon points="130,128 240,62 350,128" fill="#240811" stroke="#05010a" stroke-width="2.5"/>'
    '<polygon points="130,128 240,62 350,128" fill="none" stroke="#a8821a" stroke-width="1.4" opacity="0.5"/>'
    '<line x1="240" y1="62" x2="240" y2="44" stroke="#05010a" stroke-width="4"/>'
    '<polygon points="240,36 243,44 251,44 245,49 247,57 240,52 233,57 235,49 229,44 237,44" fill="#ffd95e" stroke="#a8821a" stroke-width="1"/>'
    '<rect x="222" y="84" width="36" height="46" fill="#240811" stroke="#05010a" stroke-width="2"/>'
    '<ellipse cx="240" cy="146" rx="60" ry="16" fill="url(#signglow)"/>'
    '<text x="242" y="121" font-family="sans-serif" font-size="24" font-weight="bold" fill="#7a0a38" '
    'opacity="0.8" text-anchor="middle">IA HOTEL</text>'
    '<text x="240" y="119" font-family="sans-serif" font-size="24" font-weight="bold" fill="#ff8fc0" '
    'text-anchor="middle">IA HOTEL</text>'
    '<rect x="152" y="152" width="17" height="22" fill="#ffd95e" opacity="0.92"/>'
    '<rect x="190" y="152" width="17" height="22" fill="#ffd95e" opacity="0.55"/>'
    '<rect x="271" y="152" width="17" height="22" fill="#ffd95e" opacity="0.85"/>'
    '<rect x="309" y="152" width="17" height="22" fill="#ff9d2e" opacity="0.6"/>'
    '<rect x="152" y="196" width="17" height="22" fill="#ffd95e" opacity="0.65"/>'
    '<rect x="200" y="196" width="17" height="22" fill="#ff9d2e" opacity="0.5"/>'
    '<rect x="266" y="196" width="17" height="22" fill="#ffd95e" opacity="0.8"/>'
    '<rect x="309" y="196" width="17" height="22" fill="#ffd95e" opacity="0.5"/>'
    '<rect x="171" y="240" width="17" height="22" fill="#ffd95e" opacity="0.6"/>'
    '<rect x="290" y="240" width="17" height="22" fill="#ff9d2e" opacity="0.55"/>'
    '<rect x="228" y="252" width="26" height="52" fill="#05010a" stroke="#a8821a" stroke-width="1" opacity="0.95"/>'
    '<ellipse cx="120" cy="300" rx="160" ry="18" fill="#57121f" opacity="0.35"/>'
    '<ellipse cx="360" cy="306" rx="170" ry="16" fill="#57121f" opacity="0.3"/>'
    '<rect y="296" width="480" height="64" fill="url(#sol)"/>'
    '<rect y="296" width="480" height="3" fill="#ff3b3b" opacity="0.5"/>'
    '<path d="M 30 316 L 55 320 L 48 326 L 70 330" stroke="#ff3b3b" stroke-width="2" fill="none" opacity="0.65" stroke-linecap="round"/>'
    '<path d="M 390 322 L 415 318 L 410 328 L 440 326" stroke="#ff5540" stroke-width="2" fill="none" opacity="0.6" stroke-linecap="round"/>'
    '<path d="M 150 342 L 175 338 L 170 348" stroke="#ff3b3b" stroke-width="1.6" fill="none" opacity="0.45" stroke-linecap="round"/>'
    '<circle cx="95" cy="250" r="1.4" fill="#ff7a4d" opacity="0.85"/>'
    '<circle cx="410" cy="240" r="1.2" fill="#ff7a4d" opacity="0.7"/>'
    '<circle cx="380" cy="275" r="1" fill="#ffb347" opacity="0.8"/>'
    '<circle cx="70" cy="270" r="1" fill="#ffb347" opacity="0.6"/>'
    '<circle cx="445" cy="205" r="0.9" fill="#ff7a4d" opacity="0.75"/>'
    '<text x="243" y="266" font-family="sans-serif" font-size="38" font-weight="bold" '
    'fill="#05010a" opacity="0.65" text-anchor="middle">IA APPREND</text>'
    '<text x="241" y="263" font-family="sans-serif" font-size="38" font-weight="bold" '
    'fill="#ff4fa3" opacity="0.6" text-anchor="middle">IA APPREND</text>'
    '<text x="240" y="261" font-family="sans-serif" font-size="38" font-weight="bold" '
    'fill="#f5efe6" text-anchor="middle">IA APPREND</text>'
    '<text x="240" y="292" font-family="sans-serif" font-size="26" font-weight="bold" '
    'fill="#ffd95e" text-anchor="middle">\u00c0 JOUER \U0001F916</text>'
    '<text x="240" y="326" font-family="sans-serif" font-size="12" fill="#d98a9d" '
    'text-anchor="middle">Des d\u00e9mons tr\u00e8s cons au d\u00e9part qui deviennent des champions</text>'
    '<text x="240" y="346" font-family="sans-serif" font-size="12" fill="#ffd95e" '
    'text-anchor="middle">\u25b6 Appuie d&apos;abord sur le drapeau vert \u2022 Maj + drapeau = mode turbo</text>'
    '<rect width="480" height="360" fill="url(#vig1)"/>')

MENU_BG = svg(480, 360, MENU_SCENE)

# ---- Decor dedie de l'ecran de choix : scene du menu assombrie + panneau neon
MODECHOIX_BG = svg(480, 360, MENU_SCENE +
    '<rect width="480" height="360" fill="#0d0205" opacity="0.55"/>'
    '<rect x="46" y="46" width="388" height="298" rx="20" fill="#ff4fa3" opacity="0.16"/>'
    '<rect x="50" y="50" width="380" height="290" rx="16" fill="#160409" opacity="0.9"'
    ' stroke="#e63946" stroke-width="3"/>'
    '<rect x="57" y="57" width="366" height="276" rx="11" fill="none" stroke="#ff8fc0"'
    ' stroke-width="1.2" opacity="0.45"/>'
    '<polygon points="50,52 62,36 74,52" fill="#1d060c" stroke="#e63946" stroke-width="1.5"/>'
    '<polygon points="406,52 418,36 430,52" fill="#1d060c" stroke="#e63946" stroke-width="1.5"/>'
    '<text x="242" y="82" font-family="sans-serif" font-size="20" font-weight="bold" '
    'fill="#7a0a38" text-anchor="middle">CHOISIS TON MODE DE JEU</text>'
    '<text x="240" y="80" font-family="sans-serif" font-size="20" font-weight="bold" '
    'fill="#ffe9ec" text-anchor="middle">CHOISIS TON MODE DE JEU</text>'
    '<text x="240" y="91" font-family="sans-serif" font-size="10" fill="#ff8fc0" '
    'text-anchor="middle">Clique un mode pour lancer la simulation</text>'
    '<polygon points="75,309 77,315 83,315 78,319 80,325 75,321 70,325 72,319 67,315 73,315"'
    ' fill="#ffd95e" opacity="0.9"/>'
    '<polygon points="405,309 407,315 413,315 408,319 410,325 405,321 400,325 402,319 397,315 403,315"'
    ' fill="#ffd95e" opacity="0.9"/>'
    '<rect width="480" height="360" fill="url(#vig1)"/>')

JEU_BG = svg(480, 360,
    '<defs>'
    '<linearGradient id="g2" x1="0" y1="0" x2="0" y2="1">'
    '<stop offset="0" stop-color="#16030a"/><stop offset="0.45" stop-color="#3d0714"/>'
    '<stop offset="0.8" stop-color="#6b1424"/><stop offset="1" stop-color="#8d1f30"/></linearGradient>'
    '<radialGradient id="mg2" cx="0.5" cy="0.5" r="0.5">'
    '<stop offset="0" stop-color="#ff5540" stop-opacity="0.5"/>'
    '<stop offset="0.6" stop-color="#ff3b3b" stop-opacity="0.15"/>'
    '<stop offset="1" stop-color="#ff3b3b" stop-opacity="0"/></radialGradient>'
    '<radialGradient id="mf2" cx="0.42" cy="0.38" r="0.85">'
    '<stop offset="0" stop-color="#ff9d7a"/><stop offset="0.6" stop-color="#ff5540"/>'
    '<stop offset="1" stop-color="#c22a3a"/></radialGradient>'
    '<linearGradient id="g3" x1="0" y1="0" x2="0" y2="1">'
    '<stop offset="0" stop-color="#33121a"/><stop offset="1" stop-color="#0d0106"/></linearGradient>'
    '<radialGradient id="vig2" cx="0.5" cy="0.45" r="0.75">'
    '<stop offset="0.65" stop-color="#000000" stop-opacity="0"/>'
    '<stop offset="1" stop-color="#000000" stop-opacity="0.42"/></radialGradient>'
    '</defs>'
    '<rect width="480" height="360" fill="url(#g2)"/>'
    '<ellipse cx="420" cy="52" rx="85" ry="85" fill="url(#mg2)"/>'
    '<circle cx="420" cy="52" r="24" fill="url(#mf2)"/>'
    '<circle cx="413" cy="46" r="5" fill="#c22a3a" opacity="0.5"/>'
    '<circle cx="427" cy="60" r="3.5" fill="#c22a3a" opacity="0.45"/>'
    '<circle cx="60" cy="40" r="1.5" fill="#ffb3b3"/><circle cx="150" cy="70" r="1.1" fill="#ffb3b3"/>'
    '<circle cx="240" cy="35" r="1.4" fill="#ffd0d0"/><circle cx="320" cy="60" r="1" fill="#ffb3b3"/>'
    '<circle cx="100" cy="110" r="1" fill="#ffd0d0"/><circle cx="370" cy="120" r="1.2" fill="#ffb3b3"/>'
    '<polygon points="-30,262 60,185 130,225 190,175 260,262" fill="#1d0810"/>'
    '<polygon points="170,262 260,180 330,230 400,190 500,262" fill="#2b0f18"/>'
    '<rect x="28" y="204" width="34" height="58" fill="#150409"/>'
    '<rect x="34" y="212" width="7" height="9" fill="#f4c430" opacity="0.6"/>'
    '<rect x="46" y="212" width="7" height="9" fill="#ff9d2e" opacity="0.45"/>'
    '<rect x="34" y="230" width="7" height="9" fill="#f4c430" opacity="0.5"/>'
    '<rect x="46" y="230" width="7" height="9" fill="#f4c430" opacity="0.55"/>'
    '<rect x="404" y="196" width="40" height="66" fill="#150409"/>'
    '<rect x="410" y="205" width="8" height="10" fill="#f4c430" opacity="0.6"/>'
    '<rect x="424" y="205" width="8" height="10" fill="#f4c430" opacity="0.5"/>'
    '<rect x="410" y="224" width="8" height="10" fill="#ff9d2e" opacity="0.5"/>'
    '<rect x="424" y="224" width="8" height="10" fill="#f4c430" opacity="0.6"/>'
    '<ellipse cx="110" cy="262" rx="150" ry="14" fill="#57121f" opacity="0.4"/>'
    '<ellipse cx="350" cy="264" rx="160" ry="12" fill="#57121f" opacity="0.35"/>'
    '<rect y="258" width="480" height="102" fill="url(#g3)"/>'
    '<rect y="258" width="480" height="5" fill="#8d1f30"/>'
    '<rect y="263" width="480" height="2" fill="#ff4d4d" opacity="0.4"/>'
    '<path d="M 40 300 L 58 296 L 70 304 L 84 300 L 92 314 L 78 310" stroke="#ff4d4d" stroke-width="2.2" fill="none" stroke-linecap="round" opacity="0.75"/>'
    '<path d="M 180 330 L 202 336 L 208 326 L 226 332 L 240 334" stroke="#ff5540" stroke-width="2.4" fill="none" stroke-linecap="round" opacity="0.7"/>'
    '<path d="M 330 295 L 352 291 L 358 305 L 340 301" stroke="#ff4d4d" stroke-width="2.2" fill="none" stroke-linecap="round" opacity="0.7"/>'
    '<path d="M 420 340 L 436 344 L 444 332 L 456 340" stroke="#ff5540" stroke-width="2.2" fill="none" stroke-linecap="round" opacity="0.65"/>'
    '<path d="M 100 315 L 112 311 L 120 318 L 108 322" stroke="#ff2e2e" stroke-width="1.8" fill="none" stroke-linecap="round" opacity="0.55"/>'
    '<path d="M 260 350 L 274 344 L 285 346 L 279 354" stroke="#ff2e2e" stroke-width="1.8" fill="none" stroke-linecap="round" opacity="0.5"/>'
    '<path d="M 150 288 L 166 292 L 160 296" stroke="#ff3b3b" stroke-width="1.6" fill="none" stroke-linecap="round" opacity="0.4"/>'
    '<path d="M 305 322 L 318 318 L 324 326" stroke="#ff3b3b" stroke-width="1.6" fill="none" stroke-linecap="round" opacity="0.45"/>'
    '<ellipse cx="65" cy="282" rx="5" ry="2" fill="#3d0714"/>'
    '<ellipse cx="145" cy="306" rx="4" ry="1.8" fill="#3d0714"/>'
    '<ellipse cx="238" cy="296" rx="6" ry="2.2" fill="#2b050e"/>'
    '<ellipse cx="310" cy="336" rx="5" ry="2" fill="#3d0714"/>'
    '<ellipse cx="390" cy="290" rx="4.5" ry="1.8" fill="#2b050e"/>'
    '<ellipse cx="35" cy="340" rx="6" ry="2.2" fill="#2b050e"/>'
    '<ellipse cx="450" cy="308" rx="4" ry="1.6" fill="#3d0714"/>'
    '<line x1="90" y1="275" x2="112" y2="275" stroke="#57121f" stroke-width="1.5" opacity="0.7"/>'
    '<line x1="250" y1="282" x2="268" y2="282" stroke="#57121f" stroke-width="1.5" opacity="0.6"/>'
    '<line x1="360" y1="318" x2="385" y2="318" stroke="#57121f" stroke-width="1.5" opacity="0.65"/>'
    '<line x1="150" y1="330" x2="170" y2="330" stroke="#57121f" stroke-width="1.3" opacity="0.55"/>'
    '<line x1="420" y1="300" x2="438" y2="300" stroke="#57121f" stroke-width="1.3" opacity="0.6"/>'
    '<circle cx="55" cy="278" r="1.4" fill="#ffb347" opacity="0.9"/>'
    '<circle cx="205" cy="288" r="1.1" fill="#ff7a4d" opacity="0.8"/>'
    '<circle cx="300" cy="272" r="1.3" fill="#ffb347" opacity="0.85"/>'
    '<circle cx="140" cy="345" r="1" fill="#ff7a4d" opacity="0.7"/>'
    '<circle cx="395" cy="310" r="1.2" fill="#ffb347" opacity="0.75"/>'
    '<rect width="480" height="360" fill="url(#vig2)"/>')

STATS_BG = svg(480, 360,
    '<defs>'
    '<linearGradient id="g4" x1="0" y1="0" x2="0" y2="1">'
    '<stop offset="0" stop-color="#12030a"/><stop offset="1" stop-color="#2b0a18"/></linearGradient>'
    '<linearGradient id="goldf" x1="0" y1="0" x2="0" y2="1">'
    '<stop offset="0" stop-color="#ffe066"/><stop offset="1" stop-color="#a8821a"/></linearGradient>'
    '<radialGradient id="tg2" cx="0.5" cy="0.32" r="0.65">'
    '<stop offset="0" stop-color="#ff4fa3" stop-opacity="0.16"/>'
    '<stop offset="1" stop-color="#ff4fa3" stop-opacity="0"/></radialGradient>'
    '</defs>'
    '<rect width="480" height="360" fill="url(#g4)"/>'
    '<rect width="480" height="360" fill="url(#tg2)"/>'
    '<rect x="4" y="4" width="472" height="352" fill="none" stroke="#571b26" stroke-width="2"/>'
    '<rect x="9" y="9" width="462" height="342" fill="none" stroke="url(#goldf)" stroke-width="1.2" opacity="0.55"/>'
    '<polygon points="14,14 26,14 14,26" fill="url(#goldf)" opacity="0.7"/>'
    '<polygon points="466,14 454,14 466,26" fill="url(#goldf)" opacity="0.7"/>'
    '<polygon points="14,346 26,346 14,334" fill="url(#goldf)" opacity="0.7"/>'
    '<polygon points="466,346 454,346 466,334" fill="url(#goldf)" opacity="0.7"/>'
    '<line x1="30" y1="105" x2="420" y2="105" stroke="#3d1a26" stroke-width="1"/>'
    '<line x1="30" y1="145" x2="420" y2="145" stroke="#3d1a26" stroke-width="1"/>'
    '<line x1="30" y1="185" x2="420" y2="185" stroke="#3d1a26" stroke-width="1"/>'
    '<line x1="30" y1="225" x2="420" y2="225" stroke="#3d1a26" stroke-width="1"/>'
    '<line x1="30" y1="265" x2="420" y2="265" stroke="#3d1a26" stroke-width="1"/>'
    '<line x1="30" y1="305" x2="420" y2="305" stroke="#3d1a26" stroke-width="1"/>'
    '<line x1="22" y1="100" x2="22" y2="310" stroke="#a4253a" stroke-width="2.5"/>'
    '<line x1="22" y1="310" x2="425" y2="310" stroke="#a4253a" stroke-width="2.5"/>'
    '<circle cx="22" cy="100" r="3" fill="url(#goldf)"/>'
    '<circle cx="22" cy="310" r="3" fill="url(#goldf)"/>'
    '<circle cx="425" cy="310" r="3" fill="url(#goldf)"/>'
    '<text x="242" y="33" font-family="sans-serif" font-size="24" font-weight="bold" '
    'fill="#05010a" opacity="0.7" text-anchor="middle">\U0001F4CA COURBE DE R\u00c9COMPENSE</text>'
    '<text x="240" y="31" font-family="sans-serif" font-size="24" font-weight="bold" '
    'fill="#ffd95e" text-anchor="middle">\U0001F4CA COURBE DE R\u00c9COMPENSE</text>'
    '<text x="240" y="54" font-family="sans-serif" font-size="12" fill="#d98a9d" '
    'text-anchor="middle">r\u00e9compense de la meilleure IA \u00e0 chaque g\u00e9n\u00e9ration (+1 obstacle, pi\u00e8ces, bonus arriv\u00e9e, -p\u00e9nalit\u00e9 si mort)</text>'
    '<text x="30" y="98" font-family="sans-serif" font-size="11" fill="#d98a9d">r\u00e9compense</text>'
    '<text x="425" y="325" font-family="sans-serif" font-size="11" fill="#d98a9d" '
    'text-anchor="end">g\u00e9n\u00e9rations \u2192</text>'
    '<text x="240" y="350" font-family="sans-serif" font-size="14" font-weight="bold" fill="#ffd95e" '
    'text-anchor="middle">\u25c0 Clique sur MENU pour revenir</text>')

PLAY_SVG = svg(170, 50,
    '<defs><linearGradient id="bred" x1="0" y1="0" x2="0" y2="1">'
    '<stop offset="0" stop-color="#ff5a6e"/><stop offset="0.5" stop-color="#e63946"/>'
    '<stop offset="1" stop-color="#8d1024"/></linearGradient>'
    '<linearGradient id="bglow" x1="0" y1="0" x2="0" y2="1">'
    '<stop offset="0" stop-color="#ff8fa3" stop-opacity="0.5"/>'
    '<stop offset="1" stop-color="#ff8fa3" stop-opacity="0"/></linearGradient></defs>'
    '<rect x="3" y="9" width="168" height="44" rx="14" fill="#0d0205" opacity="0.6"/>'
    '<rect x="0" y="0" width="170" height="50" rx="14" fill="url(#bglow)"/>'
    '<rect x="2" y="2" width="166" height="46" rx="12" fill="url(#bred)" stroke="#4a0714" stroke-width="3"/>'
    '<rect x="6" y="5" width="158" height="19" rx="10" fill="#ffffff" opacity="0.22"/>'
    '<rect x="6" y="38" width="158" height="7" rx="3.5" fill="#4a0714" opacity="0.35"/>'
    '<polygon points="70,15 70,35 86,25" fill="#ffd95e" stroke="#a8821a" stroke-width="1" stroke-linejoin="round"/>'
    '<text x="103" y="33" font-family="sans-serif" font-size="21" font-weight="bold" '
    'fill="#f5efe6" text-anchor="middle">JOUER</text>')

STATS_BTN_SVG = svg(170, 50,
    '<defs><linearGradient id="bpur" x1="0" y1="0" x2="0" y2="1">'
    '<stop offset="0" stop-color="#b07ae8"/><stop offset="0.5" stop-color="#8a4fd8"/>'
    '<stop offset="1" stop-color="#4a1f80"/></linearGradient>'
    '<linearGradient id="pglow" x1="0" y1="0" x2="0" y2="1">'
    '<stop offset="0" stop-color="#c9a0ff" stop-opacity="0.5"/>'
    '<stop offset="1" stop-color="#c9a0ff" stop-opacity="0"/></linearGradient></defs>'
    '<rect x="3" y="9" width="168" height="44" rx="14" fill="#0d0205" opacity="0.6"/>'
    '<rect x="0" y="0" width="170" height="50" rx="14" fill="url(#pglow)"/>'
    '<rect x="2" y="2" width="166" height="46" rx="12" fill="url(#bpur)" stroke="#2b0f4a" stroke-width="3"/>'
    '<rect x="6" y="5" width="158" height="19" rx="10" fill="#ffffff" opacity="0.2"/>'
    '<rect x="6" y="38" width="158" height="7" rx="3.5" fill="#2b0f4a" opacity="0.35"/>'
    '<rect x="62" y="30" width="5" height="12" fill="#f5efe6" opacity="0.95"/>'
    '<rect x="71" y="24" width="5" height="18" fill="#ffd95e"/>'
    '<rect x="80" y="18" width="5" height="24" fill="#ff8fa3"/>'
    '<rect x="89" y="27" width="5" height="15" fill="#f5efe6" opacity="0.85"/>'
    '<text x="118" y="33" font-family="sans-serif" font-size="19" font-weight="bold" '
    'fill="#f5efe6" text-anchor="middle">STATS</text>')

OPT_SVG = svg(170, 50,
    '<defs><linearGradient id="bgold" x1="0" y1="0" x2="0" y2="1">'
    '<stop offset="0" stop-color="#ffe066"/><stop offset="0.5" stop-color="#f4c430"/>'
    '<stop offset="1" stop-color="#b8860b"/></linearGradient>'
    '<linearGradient id="gglow" x1="0" y1="0" x2="0" y2="1">'
    '<stop offset="0" stop-color="#fff3b0" stop-opacity="0.6"/>'
    '<stop offset="1" stop-color="#fff3b0" stop-opacity="0"/></linearGradient></defs>'
    '<rect x="3" y="9" width="168" height="44" rx="14" fill="#0d0205" opacity="0.6"/>'
    '<rect x="0" y="0" width="170" height="50" rx="14" fill="url(#gglow)"/>'
    '<rect x="2" y="2" width="166" height="46" rx="12" fill="url(#bgold)" stroke="#7a5a00" stroke-width="3"/>'
    '<rect x="6" y="5" width="158" height="19" rx="10" fill="#ffffff" opacity="0.3"/>'
    '<rect x="6" y="38" width="158" height="7" rx="3.5" fill="#7a5a00" opacity="0.3"/>'
    '<circle cx="74" cy="25" r="8" fill="none" stroke="#4a3608" stroke-width="3"/>'
    '<circle cx="74" cy="25" r="3" fill="#4a3608"/>'
    '<line x1="74" y1="13" x2="74" y2="17" stroke="#4a3608" stroke-width="3" stroke-linecap="round"/>'
    '<line x1="74" y1="33" x2="74" y2="37" stroke="#4a3608" stroke-width="3" stroke-linecap="round"/>'
    '<line x1="62" y1="25" x2="66" y2="25" stroke="#4a3608" stroke-width="3" stroke-linecap="round"/>'
    '<line x1="82" y1="25" x2="86" y2="25" stroke="#4a3608" stroke-width="3" stroke-linecap="round"/>'
    '<text x="106" y="32" font-family="sans-serif" font-size="18" font-weight="bold" '
    'fill="#4a3608" text-anchor="middle">OPTIONS</text>')

BACK_SVG = svg(110, 38,
    '<defs><linearGradient id="bck" x1="0" y1="0" x2="0" y2="1">'
    '<stop offset="0" stop-color="#574049"/><stop offset="1" stop-color="#241a1f"/></linearGradient></defs>'
    '<rect x="3" y="6" width="106" height="34" rx="10" fill="#0d0205" opacity="0.6"/>'
    '<rect x="2" y="2" width="106" height="34" rx="9" fill="url(#bck)" stroke="#0d0205" stroke-width="3"/>'
    '<rect x="5" y="4" width="100" height="14" rx="7" fill="#ffffff" opacity="0.12"/>'
    '<polygon points="30,12 30,28 42,20" fill="#ffd95e" stroke="#a8821a" stroke-width="0.8" stroke-linejoin="round"/>'
    '<text x="66" y="26" font-family="sans-serif" font-size="16" font-weight="bold" '
    'fill="#f5efe6" text-anchor="middle">MENU</text>')

# ---- Bouton MODE : 5 modes de jeu (clic = mode suivant)
def mode_btn_svg(label):
    return svg(170, 50,
        '<defs><linearGradient id="mgb" x1="0" y1="0" x2="0" y2="1">'
        '<stop offset="0" stop-color="#ffb3c1"/><stop offset="0.5" stop-color="#e63946"/>'
        '<stop offset="1" stop-color="#7a1f2e"/></linearGradient></defs>'
        '<rect x="3" y="9" width="168" height="44" rx="14" fill="#0d0205" opacity="0.6"/>'
        '<rect x="2" y="2" width="166" height="46" rx="12" fill="url(#mgb)" stroke="#4a0d18" stroke-width="3"/>'
        '<rect x="6" y="5" width="158" height="19" rx="10" fill="#ffffff" opacity="0.25"/>'
        '<text x="85" y="24" font-family="sans-serif" font-size="12" font-weight="bold" '
        'fill="#4a0d18" text-anchor="middle">MODE (clic : suivant)</text>'
        '<text x="85" y="42" font-family="sans-serif" font-size="16" font-weight="bold" '
        'fill="#ffe9ec" text-anchor="middle">' + label + '</text>')

MODE_SVGS = [mode_btn_svg(t) for t in MODE_LABELS]

# ---- Ecran de choix du mode : un gros bouton colore par mode (icone + nom +
# description), cliquer un mode le selectionne et lance la simulation direct
MODE_STYLES = [
    ("CLASSIQUE", "#ffb3c1", "#e63946", "#8d1024", "#4a0714",
     "la course d'\u00e9volution",
     '<line x1="20" y1="12" x2="20" y2="38" stroke="#ffe9ec" stroke-width="2.5"'
     ' stroke-linecap="round"/>'
     '<polygon points="20,13 34,17.5 20,22" fill="#ffe9ec"/>'),
    ("SPRINT", "#ffd9a3", "#f77f2f", "#8d3d10", "#4a2005",
     "25 s, vitesse +2",
     '<polygon points="29,9 19,26 25,26 22,41 33,23 27,23" fill="#ffe9ec"'
     ' stroke="#ffe9ec" stroke-width="1" stroke-linejoin="round"/>'),
    ("MARATHON", "#d5b3f5", "#8a4fd8", "#4a1f80", "#2a0f50",
     "90 s, monde g\u00e9ant",
     '<polygon points="13,38 23,17 29,28 33,22 40,38" fill="#ffe9ec"'
     ' stroke="#ffe9ec" stroke-width="1" stroke-linejoin="round"/>'
     '<polygon points="21,22 23,17 25,21 23,24" fill="#8a4fd8"/>'),
    ("TRESOR", "#fff3b0", "#f2b62f", "#8d6a10", "#4a3405",
     "pi\u00e8ces d'or bonus",
     '<circle cx="27" cy="25" r="10" fill="#ffe9ec"/>'
     '<circle cx="27" cy="25" r="6.5" fill="none" stroke="#f2b62f" stroke-width="1.8"/>'
     '<line x1="27" y1="20" x2="27" y2="30" stroke="#f2b62f" stroke-width="1.8"'
     ' stroke-linecap="round"/>'),
    ("CHAOS", "#ffb3e0", "#e6399b", "#7a1050", "#400a2c",
     "2x obstacles, 40 s",
     '<polygon points="27,10 30,21 41,25 30,29 27,40 24,29 13,25 24,21"'
     ' fill="#ffe9ec"/>'),
    ("COMBAT", "#ffb3a3", "#c22a3a", "#5a0f1e", "#30060e",
     "boss d\u00e9mon, 3 PV",
     '<line x1="22" y1="33" x2="33" y2="17" stroke="#ffe9ec" stroke-width="3"'
     ' stroke-linecap="round"/>'
     '<line x1="17" y1="27" x2="26" y2="36" stroke="#ffe9ec" stroke-width="2.5"'
     ' stroke-linecap="round"/>'
     '<circle cx="16" cy="37" r="2.2" fill="#ffe9ec"/>'),
]

def mode_pick_svg(idx):
    name, c1, c2, c3, c5, desc, icon = MODE_STYLES[idx]
    return svg(170, 50,
        '<defs><linearGradient id="pg' + str(idx) + '" x1="0" y1="0" x2="0" y2="1">'
        '<stop offset="0" stop-color="' + c1 + '"/><stop offset="0.5" stop-color="' + c2 + '"/>'
        '<stop offset="1" stop-color="' + c3 + '"/></linearGradient></defs>'
        '<rect x="3" y="9" width="168" height="44" rx="14" fill="#0d0205" opacity="0.6"/>'
        '<rect x="2" y="2" width="166" height="46" rx="12" fill="url(#pg' + str(idx) + ')"'
        ' stroke="' + c5 + '" stroke-width="3"/>'
        '<rect x="6" y="5" width="158" height="17" rx="8.5" fill="#ffffff" opacity="0.22"/>'
        '<rect x="6" y="36" width="158" height="9" rx="4.5" fill="#0d0205" opacity="0.18"/>'
        '<circle cx="26" cy="25" r="17" fill="#0d0205" opacity="0.55"/>'
        '<circle cx="26" cy="25" r="17" fill="none" stroke="' + c1 + '" stroke-width="2"/>'
        + icon +
        '<text x="106" y="27" font-family="sans-serif" font-size="15" font-weight="bold" '
        'fill="#ffe9ec" text-anchor="middle">' + name + '</text>'
        '<text x="106" y="41" font-family="sans-serif" font-size="9" '
        'fill="#ffe9ec" opacity="0.85" text-anchor="middle">' + desc + '</text>')

MODE_PICK_SVGS = [mode_pick_svg(k) for k in range(len(MODE_STYLES))]

# ---- BOSS du mode COMBAT : grand demon qui pourchasse le bot de tete
# 3 PV : les bots le battent en lui retombant dessus (stomp), +3 pts par coup
BOSS_SVG = svg(110, 54,
    '<defs>'
    '<linearGradient id="boscorps" x1="0" y1="0" x2="0" y2="1">'
    '<stop offset="0" stop-color="#ff5540"/><stop offset="0.6" stop-color="#c22a3a"/>'
    '<stop offset="1" stop-color="#7a1626"/></linearGradient>'
    '<radialGradient id="bosoeil" cx="0.4" cy="0.4" r="0.7">'
    '<stop offset="0" stop-color="#ffd95e"/><stop offset="1" stop-color="#ff8c00"/>'
    '</radialGradient></defs>'
    '<ellipse cx="55" cy="50" rx="50" ry="4" fill="#0d0205" opacity="0.45"/>'
    '<path d="M 15 46 Q 10 30 22 22 Q 30 17 42 18 L 68 18 Q 80 17 88 22 Q 100 30 95 46 Z"'
    ' fill="url(#boscorps)" stroke="#4a0d18" stroke-width="2.5"/>'
    '<path d="M 22 22 L 12 6 L 26 16 Z" fill="#2b0a14" stroke="#1a0508" stroke-width="1.5"/>'
    '<path d="M 88 22 L 98 6 L 84 16 Z" fill="#2b0a14" stroke="#1a0508" stroke-width="1.5"/>'
    '<ellipse cx="38" cy="27" rx="7" ry="5.5" fill="url(#bosoeil)"/>'
    '<ellipse cx="72" cy="27" rx="7" ry="5.5" fill="url(#bosoeil)"/>'
    '<circle cx="38" cy="27" r="2.2" fill="#1a0508"/>'
    '<circle cx="72" cy="27" r="2.2" fill="#1a0508"/>'
    '<path d="M 40 38 Q 55 30 70 38" stroke="#4a0d18" stroke-width="2.5" fill="none" stroke-linecap="round"/>'
    '<path d="M 44 37 L 47 42 M 52 35.5 L 55 40.5 M 60 35.5 L 63 40.5 M 68 37 L 71 42"'
    ' stroke="#ffffff" stroke-width="2.2" stroke-linecap="round"/>'
    '<path d="M 30 46 Q 27 50 24 51 M 80 46 Q 83 50 86 51" stroke="#7a1626" stroke-width="2" fill="none"/>'
    '<circle cx="52" cy="22" r="1.8" fill="#ffd95e" opacity="0.9"/>'
    '<circle cx="58" cy="22" r="1.8" fill="#ffd95e" opacity="0.9"/>')

CLOUD_SVG = svg(90, 40,
    '<defs>'
    '<radialGradient id="smoke" cx="0.5" cy="0.42" r="0.62">'
    '<stop offset="0" stop-color="#7a2c3a"/><stop offset="0.6" stop-color="#4a1420"/>'
    '<stop offset="1" stop-color="#1a0508"/></radialGradient>'
    '</defs>'
    '<ellipse cx="30" cy="26" rx="24" ry="13" fill="url(#smoke)" opacity="0.92"/>'
    '<ellipse cx="55" cy="20" rx="28" ry="15" fill="url(#smoke)" opacity="0.92"/>'
    '<ellipse cx="72" cy="28" rx="20" ry="11" fill="url(#smoke)" opacity="0.92"/>'
    '<ellipse cx="48" cy="14" rx="14" ry="6" fill="#8d3546" opacity="0.5"/>'
    '<ellipse cx="24" cy="19" rx="9" ry="4" fill="#8d3546" opacity="0.4"/>'
    '<circle cx="66" cy="12" r="1.1" fill="#ffb3b3" opacity="0.8"/>'
    '<circle cx="37" cy="10" r="0.9" fill="#ffb3b3" opacity="0.7"/>')

PLAT_SVG = svg(100, 18,
    '<defs>'
    '<linearGradient id="gazon" x1="0" y1="0" x2="0" y2="1">'
    '<stop offset="0" stop-color="#a4133c"/><stop offset="1" stop-color="#5c0714"/></linearGradient>'
    '<linearGradient id="terre" x1="0" y1="0" x2="0" y2="1">'
    '<stop offset="0" stop-color="#3a1118"/><stop offset="1" stop-color="#12030a"/></linearGradient>'
    '</defs>'
    '<path d="M 4 10 L 10 15.5 L 24 13 L 40 16.5 L 58 13 L 74 16 L 88 13.5 L 96 10 Z" '
    'fill="url(#terre)" stroke="#0d0205" stroke-width="1.5"/>'
    '<rect x="1" y="4.5" width="98" height="7" rx="3.5" fill="url(#gazon)" stroke="#4a0d18" stroke-width="1.5"/>'
    '<line x1="8" y1="6" x2="30" y2="6" stroke="#ff4fa3" stroke-width="1.2" opacity="0.35" stroke-linecap="round"/>'
    '<line x1="45" y1="6.5" x2="70" y2="6.5" stroke="#ff4fa3" stroke-width="1.2" opacity="0.25" stroke-linecap="round"/>'
    '<polygon points="28,13.5 30,17 26.5,15.5" fill="#ff4d4d" opacity="0.55"/>'
    '<polygon points="52,13.5 55,16.5 50.5,15" fill="#ff4d4d" opacity="0.45"/>'
    '<polygon points="76,13 78.5,16 74.5,15" fill="#ff4d4d" opacity="0.5"/>'
    '<circle cx="16" cy="5.5" r="1.3" fill="#ffd95e" opacity="0.95"/>'
    '<circle cx="42" cy="4.8" r="1.1" fill="#ffd95e" opacity="0.85"/>'
    '<circle cx="68" cy="5.5" r="1.2" fill="#ffd95e" opacity="0.9"/>'
    '<circle cx="90" cy="6.2" r="1" fill="#ffd95e" opacity="0.8"/>'
    '<path d="M 12 3.5 Q 20 1.5 28 3.5" stroke="#ff7a9d" stroke-width="1" fill="none" opacity="0.5" stroke-linecap="round"/>'
    '<path d="M 60 3.5 Q 70 1.5 80 3.5" stroke="#ff7a9d" stroke-width="1" fill="none" opacity="0.4" stroke-linecap="round"/>')

BAND_SVG = svg(300, 70,
    '<defs>'
    '<linearGradient id="band" x1="0" y1="0" x2="0" y2="1">'
    '<stop offset="0" stop-color="#d91e4a"/><stop offset="0.55" stop-color="#a4133c"/>'
    '<stop offset="1" stop-color="#5c0714"/></linearGradient>'
    '<linearGradient id="bandgold" x1="0" y1="0" x2="0" y2="1">'
    '<stop offset="0" stop-color="#ffe066"/><stop offset="1" stop-color="#c9971c"/></linearGradient>'
    '</defs>'
    '<rect x="8" y="14" width="296" height="58" rx="18" fill="#0d0205" opacity="0.55"/>'
    '<rect x="3" y="3" width="294" height="62" rx="16" fill="url(#band)" stroke="#3d0710" stroke-width="4"/>'
    '<rect x="9" y="8" width="282" height="27" rx="12" fill="#ffffff" opacity="0.12"/>'
    '<line x1="3" y1="3" x2="297" y2="3" stroke="#ffd95e" stroke-width="2" opacity="0.8"/>'
    '<line x1="3" y1="65" x2="297" y2="65" stroke="#ffd95e" stroke-width="2" opacity="0.55"/>'
    '<polygon points="24,15 27,24 36,24 29,29.5 31.5,38 24,32.5 16.5,38 19,29.5 12,24 21,24" '
    'fill="url(#bandgold)" stroke="#7a5a00" stroke-width="1" stroke-linejoin="round"/>'
    '<polygon points="276,15 279,24 288,24 281,29.5 283.5,38 276,32.5 268.5,38 271,29.5 264,24 273,24" '
    'fill="url(#bandgold)" stroke="#7a5a00" stroke-width="1" stroke-linejoin="round"/>'
    '<text x="150" y="47" font-family="sans-serif" font-size="25" font-weight="bold" '
    'fill="#3d0710" opacity="0.6" text-anchor="middle">NIVEAU SUP\u00c9RIEUR !</text>'
    '<text x="150" y="45" font-family="sans-serif" font-size="25" font-weight="bold" '
    'fill="url(#bandgold)" text-anchor="middle">NIVEAU SUP\u00c9RIEUR !</text>')

POP_PLUS_SVG = svg(46, 46,
    '<defs><radialGradient id="ppg" cx="0.5" cy="0.5" r="0.5">'
    '<stop offset="0" stop-color="#ffd95e" stop-opacity="0.55"/>'
    '<stop offset="1" stop-color="#ffd95e" stop-opacity="0"/></radialGradient>'
    '<linearGradient id="ppgold" x1="0" y1="0" x2="0" y2="1">'
    '<stop offset="0" stop-color="#ffe066"/><stop offset="1" stop-color="#e09a12"/></linearGradient></defs>'
    '<circle cx="23" cy="23" r="22" fill="url(#ppg)"/>'
    '<text x="22" y="33" font-family="sans-serif" font-size="29" font-weight="bold" '
    'fill="#3d0710" opacity="0.55" text-anchor="middle">+1</text>'
    '<text x="21" y="32" font-family="sans-serif" font-size="29" font-weight="bold" '
    'fill="url(#ppgold)" stroke="#7a5a00" stroke-width="0.8" text-anchor="middle">+1</text>'
    '<polygon points="37,6 38.6,10.4 43,10.4 39.5,13 40.7,17.5 37,14.8 33.3,17.5 34.5,13 31,10.4 35.4,10.4" '
    'fill="#fff3b0" stroke="#c9971c" stroke-width="0.7" stroke-linejoin="round"/>'
    '<circle cx="9" cy="12" r="1.6" fill="#fff3b0" opacity="0.9"/>'
    '<circle cx="13" cy="40" r="1.2" fill="#ffd95e" opacity="0.8"/>')

BAND2_SVG = svg(300, 70,
    '<defs>'
    '<linearGradient id="bgold2" x1="0" y1="0" x2="0" y2="1">'
    '<stop offset="0" stop-color="#ffe066"/><stop offset="0.5" stop-color="#f4c430"/>'
    '<stop offset="1" stop-color="#a8821a"/></linearGradient>'
    '<radialGradient id="bhalo" cx="0.5" cy="0.5" r="0.5">'
    '<stop offset="0.4" stop-color="#ffd95e" stop-opacity="0.5"/>'
    '<stop offset="1" stop-color="#ffd95e" stop-opacity="0"/></radialGradient>'
    '</defs>'
    '<rect x="8" y="14" width="296" height="58" rx="18" fill="#0d0205" opacity="0.55"/>'
    '<rect x="3" y="3" width="294" height="62" rx="16" fill="url(#bgold2)" stroke="#5c400a" stroke-width="4"/>'
    '<rect x="9" y="8" width="282" height="26" rx="12" fill="#ffffff" opacity="0.3"/>'
    '<line x1="3" y1="3" x2="297" y2="3" stroke="#fff3b0" stroke-width="2.5" opacity="0.9"/>'
    '<line x1="3" y1="65" x2="297" y2="65" stroke="#7a5a00" stroke-width="2.5" opacity="0.7"/>'
    '<polygon points="24,14 27.5,24 38,24 29.5,30 32.5,40 24,34 15.5,40 18.5,30 10,24 20.5,24" '
    'fill="#a4133c" stroke="#5c0714" stroke-width="1" stroke-linejoin="round"/>'
    '<polygon points="276,14 279.5,24 290,24 281.5,30 284.5,40 276,34 267.5,40 270.5,30 262,24 272.5,24" '
    'fill="#a4133c" stroke="#5c0714" stroke-width="1" stroke-linejoin="round"/>'
    '<text x="151" y="47" font-family="sans-serif" font-size="24" font-weight="bold" '
    'fill="#5c400a" opacity="0.65" text-anchor="middle">NOUVEAU RECORD !</text>'
    '<text x="150" y="45" font-family="sans-serif" font-size="24" font-weight="bold" '
    'fill="#a4133c" text-anchor="middle">NOUVEAU RECORD !</text>')

SPARK_SVG = svg(14, 14,
    '<defs><radialGradient id="spark" cx="0.42" cy="0.38" r="0.7">'
    '<stop offset="0" stop-color="#fff3b0"/><stop offset="0.5" stop-color="#ffb347"/>'
    '<stop offset="1" stop-color="#ff3b1a"/></radialGradient></defs>'
    '<circle cx="7" cy="7" r="6.4" fill="url(#spark)"/>'
    '<circle cx="5" cy="5" r="1.7" fill="#fffbe0" opacity="0.95"/>')

POP_CROIX_SVG = svg(36, 36,
    '<defs><radialGradient id="pcx" cx="0.5" cy="0.5" r="0.5">'
    '<stop offset="0" stop-color="#ff2e2e" stop-opacity="0.45"/>'
    '<stop offset="1" stop-color="#ff2e2e" stop-opacity="0"/></radialGradient></defs>'
    '<circle cx="18" cy="18" r="18" fill="url(#pcx)"/>'
    '<circle cx="18" cy="18" r="13.5" fill="#1a070b" opacity="0.65"/>'
    '<circle cx="18" cy="18" r="13.5" fill="none" stroke="#e63946" stroke-width="1.6" opacity="0.7"/>'
    '<line x1="11" y1="11" x2="25" y2="25" stroke="#ff2e2e" stroke-width="5.5" stroke-linecap="round"/>'
    '<line x1="25" y1="11" x2="11" y2="25" stroke="#ff2e2e" stroke-width="5.5" stroke-linecap="round"/>'
    '<line x1="12.5" y1="12.5" x2="17" y2="17" stroke="#ffb3b3" stroke-width="1.6" stroke-linecap="round" opacity="0.85"/>')

POP_ARR_SVG = svg(180, 46,
    '<defs><linearGradient id="parr" x1="0" y1="0" x2="0" y2="1">'
    '<stop offset="0" stop-color="#ff5a6e"/><stop offset="0.55" stop-color="#e63946"/>'
    '<stop offset="1" stop-color="#8d1024"/></linearGradient>'
    '<linearGradient id="pargold" x1="0" y1="0" x2="0" y2="1">'
    '<stop offset="0" stop-color="#ffe066"/><stop offset="1" stop-color="#c9971c"/></linearGradient></defs>'
    '<rect x="3" y="8" width="176" height="38" rx="13" fill="#0d0205" opacity="0.6"/>'
    '<rect x="1" y="1" width="174" height="38" rx="12" fill="url(#parr)" stroke="#4a0714" stroke-width="3"/>'
    '<rect x="5" y="4" width="166" height="16" rx="8" fill="#ffffff" opacity="0.16"/>'
    '<rect x="10" y="12" width="9" height="9" fill="#f5efe6"/>'
    '<rect x="19" y="21" width="9" height="9" fill="#f5efe6"/>'
    '<rect x="10" y="12" width="9" height="9" fill="#1a070b" opacity="0.85" transform="translate(9,0)"/>'
    '<rect x="28" y="12" width="9" height="9" fill="#1a070b" opacity="0.85"/>'
    '<text x="100" y="30" font-family="sans-serif" font-size="19" font-weight="bold" '
    'fill="url(#pargold)" text-anchor="middle">ARRIV\u00c9E !</text>')

POP_SEL_SVG = svg(200, 46,
    '<defs><linearGradient id="psel" x1="0" y1="0" x2="0" y2="1">'
    '<stop offset="0" stop-color="#b07ae8"/><stop offset="0.55" stop-color="#8a4fd8"/>'
    '<stop offset="1" stop-color="#4a1f80"/></linearGradient></defs>'
    '<rect x="3" y="8" width="196" height="38" rx="13" fill="#0d0205" opacity="0.55"/>'
    '<rect x="1" y="1" width="194" height="38" rx="12" fill="url(#psel)" stroke="#2b0f4a" stroke-width="3"/>'
    '<rect x="5" y="4" width="186" height="16" rx="8" fill="#ffffff" opacity="0.14"/>'
    '<path d="M 22 10 Q 30 16 22 22 Q 14 28 22 36" stroke="#ffd95e" stroke-width="2.2" fill="none" stroke-linecap="round"/>'
    '<path d="M 34 10 Q 26 16 34 22 Q 42 28 34 36" stroke="#c9a0ff" stroke-width="2.2" fill="none" stroke-linecap="round"/>'
    '<line x1="24" y1="13" x2="32" y2="13" stroke="#ffffff" stroke-width="1.4" opacity="0.8"/>'
    '<line x1="24" y1="22" x2="32" y2="22" stroke="#ffffff" stroke-width="1.4" opacity="0.8"/>'
    '<line x1="24" y1="31" x2="32" y2="31" stroke="#ffffff" stroke-width="1.4" opacity="0.8"/>'
    '<text x="115" y="30" font-family="sans-serif" font-size="18" font-weight="bold" '
    'fill="#ffffff" text-anchor="middle">S\u00c9LECTION -50%</text>')

ROCHER_SVG = svg(24, 60,
    '<defs>'
    '<linearGradient id="roche" x1="0" y1="0" x2="1" y2="0.15">'
    '<stop offset="0" stop-color="#5b5b66"/><stop offset="0.45" stop-color="#8d8d99"/>'
    '<stop offset="0.75" stop-color="#6b6b76"/><stop offset="1" stop-color="#3d3d46"/></linearGradient>'
    '<radialGradient id="eglow" cx="0.5" cy="0.5" r="0.5">'
    '<stop offset="0" stop-color="#ff2e2e" stop-opacity="0.5"/>'
    '<stop offset="1" stop-color="#ff2e2e" stop-opacity="0"/></radialGradient>'
    '</defs>'
    '<ellipse cx="12" cy="58.5" rx="12" ry="3" fill="#0d0205" opacity="0.55"/>'
    '<path d="M 3 58 L 3 14 Q 3 2 12 2 Q 21 2 21 14 L 21 58 Z" fill="url(#roche)" stroke="#23232a" stroke-width="2"/>'
    '<path d="M 5.5 13 Q 5.5 5 11 4" stroke="#c3c3cc" stroke-width="1.6" fill="none" stroke-linecap="round" opacity="0.9"/>'
    '<path d="M 18.5 10 Q 19.5 20 19 30" stroke="#3d3d46" stroke-width="1.4" fill="none" opacity="0.8"/>'
    '<circle cx="12" cy="25" r="6" fill="url(#eglow)"/>'
    '<polygon points="12,21.5 13.2,25 17,25 14,27.3 15.1,31 12,28.8 8.9,31 10,27.3 7,25 10.8,25" '
    'fill="#5c0f1e" stroke="#2b060e" stroke-width="0.8" stroke-linejoin="round"/>'
    '<path d="M 7 40 L 12 42 L 17 40" stroke="#4a4a52" stroke-width="1.5" fill="none" stroke-linecap="round"/>'
    '<path d="M 8 46.5 L 12 48 L 16 46.5" stroke="#4a4a52" stroke-width="1.3" fill="none" stroke-linecap="round"/>'
    '<path d="M 9 52 L 12 53.2 L 15 52" stroke="#4a4a52" stroke-width="1.1" fill="none" stroke-linecap="round"/>'
    '<polygon points="5,55 8,52.5 7.5,56.5" fill="#57121f" opacity="0.85"/>'
    '<polygon points="18,50 20.5,47.5 20.8,51.5" fill="#57121f" opacity="0.85"/>')

BUISSON_SVG = svg(24, 60,
    '<defs>'
    '<radialGradient id="feu1" cx="0.4" cy="0.35" r="0.85">'
    '<stop offset="0" stop-color="#574049"/><stop offset="1" stop-color="#2b1d23"/></radialGradient>'
    '<radialGradient id="feu2" cx="0.5" cy="0.5" r="0.5">'
    '<stop offset="0" stop-color="#ff4d4d" stop-opacity="0.6"/>'
    '<stop offset="1" stop-color="#ff4d4d" stop-opacity="0"/></radialGradient>'
    '</defs>'
    '<ellipse cx="12" cy="59" rx="11" ry="2.5" fill="#0d0205" opacity="0.55"/>'
    '<path d="M 12 58 L 11 30 M 12 40 L 5 33 M 12 36 L 19 29 M 11 48 L 4 44 M 13 46 L 20 41" '
    'stroke="#3d2b33" stroke-width="2.5" fill="none" stroke-linecap="round"/>'
    '<ellipse cx="12" cy="50" rx="11.5" ry="9.5" fill="url(#feu1)" stroke="#1a1015" stroke-width="2"/>'
    '<ellipse cx="4.5" cy="53" rx="6.5" ry="7" fill="#3d2b33" stroke="#1a1015" stroke-width="2"/>'
    '<ellipse cx="19.5" cy="53" rx="6.5" ry="7" fill="#3d2b33" stroke="#1a1015" stroke-width="2"/>'
    '<path d="M 3 49 Q 8 45 12 49 Q 17 45 21.5 49" stroke="#5c4450" stroke-width="1.2" fill="none" opacity="0.9"/>'
    '<circle cx="9" cy="48" r="2.6" fill="url(#feu2)"/>'
    '<circle cx="15.5" cy="54" r="2.6" fill="url(#feu2)"/>'
    '<circle cx="12.5" cy="44" r="2.4" fill="url(#feu2)"/>'
    '<circle cx="9" cy="48" r="1.7" fill="#e63946"/><circle cx="15" cy="54" r="1.7" fill="#e63946"/>'
    '<circle cx="12" cy="44" r="1.7" fill="#ff2e2e"/><circle cx="19" cy="50.5" r="1.4" fill="#ff2e2e"/>'
    '<circle cx="5.5" cy="50" r="1.3" fill="#ff2e2e"/>'
    '<circle cx="8.4" cy="47.2" r="0.5" fill="#ffd0d0"/><circle cx="11.4" cy="43.3" r="0.5" fill="#ffd0d0"/>')

MUR_SVG = svg(24, 60,
    '<defs>'
    '<linearGradient id="brik" x1="0" y1="0" x2="1" y2="0">'
    '<stop offset="0" stop-color="#574850"/><stop offset="0.5" stop-color="#3d2f36"/>'
    '<stop offset="1" stop-color="#241a1f"/></linearGradient>'
    '<radialGradient id="wing" cx="0.5" cy="0.5" r="0.5">'
    '<stop offset="0" stop-color="#ffb347" stop-opacity="0.95"/>'
    '<stop offset="1" stop-color="#ffb347" stop-opacity="0"/></radialGradient>'
    '</defs>'
    '<rect x="1" y="1" width="22" height="58" fill="url(#brik)" stroke="#0d0205" stroke-width="2"/>'
    '<line x1="1" y1="12" x2="23" y2="12" stroke="#0d0205" stroke-width="1.5"/>'
    '<line x1="1" y1="23" x2="23" y2="23" stroke="#0d0205" stroke-width="1.5"/>'
    '<line x1="1" y1="34" x2="23" y2="34" stroke="#0d0205" stroke-width="1.5"/>'
    '<line x1="1" y1="45" x2="23" y2="45" stroke="#0d0205" stroke-width="1.5"/>'
    '<line x1="12" y1="1" x2="12" y2="12" stroke="#0d0205" stroke-width="1.5"/>'
    '<line x1="6" y1="12" x2="6" y2="23" stroke="#0d0205" stroke-width="1.5"/>'
    '<line x1="18" y1="12" x2="18" y2="23" stroke="#0d0205" stroke-width="1.5"/>'
    '<line x1="12" y1="23" x2="12" y2="34" stroke="#0d0205" stroke-width="1.5"/>'
    '<line x1="6" y1="34" x2="6" y2="45" stroke="#0d0205" stroke-width="1.5"/>'
    '<line x1="18" y1="34" x2="18" y2="45" stroke="#0d0205" stroke-width="1.5"/>'
    '<line x1="12" y1="45" x2="12" y2="58" stroke="#0d0205" stroke-width="1.5"/>'
    '<rect x="2.5" y="2.5" width="3" height="55" fill="#8d7a84" opacity="0.18"/>'
    '<circle cx="9.5" cy="29" r="4.5" fill="url(#wing)"/>'
    '<circle cx="16.5" cy="51" r="4" fill="url(#wing)"/>'
    '<rect x="7" y="25" width="5" height="8" rx="2.5" fill="#ffd95e" opacity="0.95"/>'
    '<rect x="14" y="47" width="5" height="8" rx="2.5" fill="#ff9d2e" opacity="0.9"/>'
    '<rect x="7" y="25" width="5" height="3" rx="1.5" fill="#fff3b0" opacity="0.85"/>'
    '<polygon points="17,6 21,10 19,14 15,13" fill="#0d0205" opacity="0.55"/>'
    '<polyline points="4,38 7,41 5,45" stroke="#0d0205" stroke-width="1.2" fill="none" opacity="0.7"/>'
    '<rect x="3" y="3" width="4" height="7" fill="#571b26" opacity="0.8"/>')

PIQUE_SVG = svg(24, 60,
    '<defs>'
    '<linearGradient id="spi1" x1="0" y1="0" x2="1" y2="0">'
    '<stop offset="0" stop-color="#e8e8f2"/><stop offset="0.5" stop-color="#b8b8c4"/>'
    '<stop offset="1" stop-color="#71717e"/></linearGradient>'
    '<linearGradient id="spi2" x1="0" y1="0" x2="1" y2="0">'
    '<stop offset="0" stop-color="#f5f5fb"/><stop offset="0.55" stop-color="#d0d0da"/>'
    '<stop offset="1" stop-color="#8b8b98"/></linearGradient>'
    '<linearGradient id="base" x1="0" y1="0" x2="0" y2="1">'
    '<stop offset="0" stop-color="#4a3b42"/><stop offset="1" stop-color="#1a1015"/></linearGradient>'
    '<radialGradient id="tg" cx="0.5" cy="0.7" r="0.6">'
    '<stop offset="0" stop-color="#ff2e2e" stop-opacity="0.85"/>'
    '<stop offset="1" stop-color="#ff2e2e" stop-opacity="0"/></radialGradient>'
    '</defs>'
    '<polygon points="1,58 4.5,34 8,58" fill="url(#spi1)" stroke="#3d3d46" stroke-width="1.4" stroke-linejoin="round"/>'
    '<polygon points="7,58 12,27 17,58" fill="url(#spi2)" stroke="#3d3d46" stroke-width="1.4" stroke-linejoin="round"/>'
    '<polygon points="16,58 19.5,34 23,58" fill="url(#spi1)" stroke="#3d3d46" stroke-width="1.4" stroke-linejoin="round"/>'
    '<polygon points="12,27 13.2,33 10.8,33" fill="#f5f5fb"/>'
    '<circle cx="12" cy="30.5" r="4" fill="url(#tg)"/>'
    '<circle cx="4.5" cy="37.5" r="3" fill="url(#tg)"/>'
    '<circle cx="19.5" cy="37.5" r="3" fill="url(#tg)"/>'
    '<polygon points="4.5,34 5.6,39 3.4,39" fill="#ff4d4d" opacity="0.85"/>'
    '<polygon points="12,27 13.5,36 10.5,36" fill="#ff2e2e" opacity="0.9"/>'
    '<polygon points="19.5,34 20.6,39 18.4,39" fill="#ff4d4d" opacity="0.85"/>'
    '<rect x="1" y="54" width="22" height="5" rx="1" fill="url(#base)" stroke="#0d0205" stroke-width="1.4"/>'
    '<line x1="3" y1="55.5" x2="8" y2="55.5" stroke="#8d7a84" stroke-width="0.9" opacity="0.5"/>'
    '<line x1="13" y1="57" x2="19" y2="57" stroke="#8d7a84" stroke-width="0.9" opacity="0.4"/>')

TROU_SVG = svg(30, 24,
    '<defs>'
    '<radialGradient id="hole" cx="0.5" cy="0.45" r="0.62">'
    '<stop offset="0" stop-color="#000000"/><stop offset="0.72" stop-color="#0d0205"/>'
    '<stop offset="1" stop-color="#2b0a12"/></radialGradient>'
    '</defs>'
    '<ellipse cx="15" cy="14" rx="14" ry="9" fill="url(#hole)" stroke="#3d0714" stroke-width="2"/>'
    '<path d="M 3 10 Q 8 5 15 6 Q 24 5.5 27 11" fill="none" stroke="#7a2c3a" stroke-width="1.6" opacity="0.9"/>'
    '<polygon points="6,11 9,8.5 12,11" fill="#1a070b"/>'
    '<polygon points="18,10.5 21,8 24,10.8" fill="#1a070b"/>'
    '<ellipse cx="15" cy="13" rx="9" ry="4.5" fill="#000000"/>')

FOSSE_SVG = svg(34, 24,
    '<defs>'
    '<radialGradient id="pit" cx="0.5" cy="0.45" r="0.6">'
    '<stop offset="0" stop-color="#000000"/><stop offset="0.7" stop-color="#0d0205"/>'
    '<stop offset="1" stop-color="#2b0a12"/></radialGradient>'
    '</defs>'
    '<ellipse cx="17" cy="14" rx="16" ry="9" fill="url(#pit)" stroke="#3d0714" stroke-width="2"/>'
    '<path d="M 2 11 Q 10 4 17 5.5 Q 26 4.5 32 11" fill="none" stroke="#7a2c3a" stroke-width="1.6" opacity="0.9"/>'
    '<polygon points="5,11 8,8 11,11" fill="#1a070b"/>'
    '<polygon points="13,10 16,7.5 19,10" fill="#1a070b"/>'
    '<polygon points="22,10.5 25,8 28,11" fill="#1a070b"/>'
    '<ellipse cx="17" cy="13" rx="12" ry="4.5" fill="#000000"/>'
    '<polygon points="8,16 10,13.5 12,16" fill="#571b26" opacity="0.8"/>'
    '<polygon points="23,16 25,13.5 27,16" fill="#571b26" opacity="0.8"/>')

MARCHEUR_SVG = svg(30, 28,
    '<defs>'
    '<radialGradient id="impb" cx="0.4" cy="0.3" r="0.9">'
    '<stop offset="0" stop-color="#a4253a"/><stop offset="0.6" stop-color="#7a1626"/>'
    '<stop offset="1" stop-color="#3d0714"/></radialGradient>'
    '<radialGradient id="impeye" cx="0.5" cy="0.5" r="0.5">'
    '<stop offset="0" stop-color="#ffd95e" stop-opacity="0.95"/>'
    '<stop offset="1" stop-color="#ffd95e" stop-opacity="0"/></radialGradient>'
    '</defs>'
    '<ellipse cx="15" cy="26" rx="10" ry="2.4" fill="#0d0205" opacity="0.55"/>'
    '<polygon points="8,26 9,19 12,19 12,26" fill="#4a0714" stroke="#1a070b" stroke-width="1.2"/>'
    '<polygon points="18,26 18,19 21,19 22,26" fill="#4a0714" stroke="#1a070b" stroke-width="1.2"/>'
    '<polygon points="7,3 10,0.5 11.5,4" fill="#ff7a4d" stroke="#1a070b" stroke-width="1" stroke-linejoin="round"/>'
    '<polygon points="23,3 20,0.5 18.5,4" fill="#ff7a4d" stroke="#1a070b" stroke-width="1" stroke-linejoin="round"/>'
    '<ellipse cx="15" cy="12" rx="9" ry="8.5" fill="url(#impb)" stroke="#1a070b" stroke-width="1.8"/>'
    '<circle cx="11" cy="10" r="3.4" fill="url(#impeye)"/>'
    '<circle cx="19" cy="10" r="3.4" fill="url(#impeye)"/>'
    '<circle cx="11" cy="10" r="1.6" fill="#ffd95e" stroke="#7a5b10" stroke-width="0.6"/>'
    '<circle cx="19" cy="10" r="1.6" fill="#ffd95e" stroke="#7a5b10" stroke-width="0.6"/>'
    '<polygon points="11.5,9.4 12.4,10 11.5,10.6" fill="#1a070b"/>'
    '<polygon points="19.5,9.4 18.6,10 19.5,10.6" fill="#1a070b"/>'
    '<path d="M 10 16 Q 15 20 20 16 Q 17.5 17.5 15 17 Q 12.5 17.5 10 16 Z" fill="#ffd95e" stroke="#1a070b" stroke-width="0.8"/>'
    '<polygon points="12,16.4 13.2,16.7 12.6,18" fill="#f5efe6"/>'
    '<polygon points="15,16.8 16.2,16.8 15.6,18.2" fill="#f5efe6"/>')

VOLANT_SVG = svg(32, 22,
    '<defs>'
    '<linearGradient id="wingL" x1="0" y1="0" x2="1" y2="1">'
    '<stop offset="0" stop-color="#a4253a"/><stop offset="1" stop-color="#4a0714"/></linearGradient>'
    '<linearGradient id="wingR" x1="1" y1="0" x2="0" y2="1">'
    '<stop offset="0" stop-color="#a4253a"/><stop offset="1" stop-color="#4a0714"/></linearGradient>'
    '<radialGradient id="skul" cx="0.42" cy="0.35" r="0.9">'
    '<stop offset="0" stop-color="#f5efe6"/><stop offset="0.7" stop-color="#c9b8ac"/>'
    '<stop offset="1" stop-color="#8d7a84"/></radialGradient>'
    '</defs>'
    '<path d="M 10 11 Q 2 3 0.5 8 Q 3 12 1 15 Q 6 15 10 13 Z" fill="url(#wingL)" stroke="#1a070b" stroke-width="1.2"/>'
    '<path d="M 22 11 Q 30 3 31.5 8 Q 29 12 31 15 Q 26 15 22 13 Z" fill="url(#wingR)" stroke="#1a070b" stroke-width="1.2"/>'
    '<circle cx="16" cy="11" r="6.5" fill="url(#skul)" stroke="#1a070b" stroke-width="1.6"/>'
    '<circle cx="13.6" cy="9.5" r="2.2" fill="#1a070b"/>'
    '<circle cx="18.4" cy="9.5" r="2.2" fill="#1a070b"/>'
    '<circle cx="13.9" cy="9.2" r="0.8" fill="#ff2e2e"/>'
    '<circle cx="18.1" cy="9.2" r="0.8" fill="#ff2e2e"/>'
    '<polygon points="14,14.5 16,16 18,14.5 16,18.5" fill="#1a070b"/>'
    '<line x1="12" y1="14" x2="14.5" y2="14.8" stroke="#1a070b" stroke-width="0.8"/>'
    '<line x1="20" y1="14" x2="17.5" y2="14.8" stroke="#1a070b" stroke-width="0.8"/>')

ROULEAU_SVG = svg(28, 28,
    '<defs>'
    '<radialGradient id="bold" cx="0.4" cy="0.35" r="0.9">'
    '<stop offset="0" stop-color="#8d7a84"/><stop offset="0.55" stop-color="#57414b"/>'
    '<stop offset="1" stop-color="#1a1015"/></radialGradient>'
    '<radialGradient id="boldg" cx="0.5" cy="0.5" r="0.5">'
    '<stop offset="0" stop-color="#ff2e2e" stop-opacity="0.75"/>'
    '<stop offset="1" stop-color="#ff2e2e" stop-opacity="0"/></radialGradient>'
    '</defs>'
    '<polygon points="14,0.5 16.5,3.5 20,2 20.5,5.5 24.5,6 23.5,9.5 27,12 24.5,14.5 27,17.5 23.5,19 24,22.5 20.5,23 20,26.5 16.5,25.5 14,28 11.5,25.5 8,26.5 7.5,23 4,22.5 4.5,19 1,17.5 3.5,14.5 1,12 4.5,9.5 3.5,6 7.5,5.5 8,2 11.5,3.5" fill="url(#bold)" stroke="#0d0205" stroke-width="1.6" stroke-linejoin="round"/>'
    '<circle cx="14" cy="14" r="12" fill="url(#boldg)"/>'
    '<circle cx="14" cy="14" r="7" fill="none" stroke="#0d0205" stroke-width="1.4"/>'
    '<circle cx="14" cy="14" r="2.5" fill="#e63946" stroke="#0d0205" stroke-width="1"/>'
    '<line x1="14" y1="7" x2="14" y2="11.5" stroke="#0d0205" stroke-width="1.3"/>'
    '<line x1="14" y1="16.5" x2="14" y2="21" stroke="#0d0205" stroke-width="1.3"/>'
    '<line x1="7" y1="14" x2="11.5" y2="14" stroke="#0d0205" stroke-width="1.3"/>'
    '<line x1="16.5" y1="14" x2="21" y2="14" stroke="#0d0205" stroke-width="1.3"/>')

BRASIER_SVG = svg(26, 46,
    '<defs>'
    '<linearGradient id="flam" x1="0" y1="1" x2="0" y2="0">'
    '<stop offset="0" stop-color="#ff2e2e"/><stop offset="0.4" stop-color="#ff7a4d"/>'
    '<stop offset="0.75" stop-color="#ffd95e"/><stop offset="1" stop-color="#fff3c4"/></linearGradient>'
    '<radialGradient id="fleglow" cx="0.5" cy="0.6" r="0.6">'
    '<stop offset="0" stop-color="#ff7a4d" stop-opacity="0.7"/>'
    '<stop offset="1" stop-color="#ff7a4d" stop-opacity="0"/></radialGradient>'
    '</defs>'
    '<circle cx="13" cy="26" r="13" fill="url(#fleglow)"/>'
    '<path d="M 5 44 Q 2 32 7 24 Q 6 18 10 14 Q 10 8 13 2 Q 16 8 16 14 Q 20 18 19 24 Q 24 32 21 44 Z" fill="url(#flam)" stroke="#7a1626" stroke-width="1.6" stroke-linejoin="round"/>'
    '<path d="M 9 42 Q 8 34 11 28 Q 10 22 13 16 Q 16 22 15 28 Q 18 34 17 42 Z" fill="#fff3c4" opacity="0.85"/>'
    '<polygon points="13,2 14.2,7 11.8,7" fill="#fffbe8"/>'
    '<rect x="4" y="42" width="18" height="4" rx="1.5" fill="#1a1015" stroke="#0d0205" stroke-width="1.2"/>')

SCIE_SVG = svg(30, 30,
    '<defs>'
    '<radialGradient id="sawb" cx="0.42" cy="0.38" r="0.9">'
    '<stop offset="0" stop-color="#e8e8f2"/><stop offset="0.6" stop-color="#a8a8b8"/>'
    '<stop offset="1" stop-color="#57575f"/></radialGradient>'
    '<radialGradient id="sawg" cx="0.5" cy="0.5" r="0.5">'
    '<stop offset="0" stop-color="#ff2e2e" stop-opacity="0.8"/>'
    '<stop offset="1" stop-color="#ff2e2e" stop-opacity="0"/></radialGradient>'
    '</defs>'
    '<circle cx="15" cy="15" r="14.5" fill="url(#sawg)"/>'
    '<polygon points="15,0.5 17,4 20.5,2.5 20.5,6.5 24.5,6.5 23,10 27,12 24.5,15 27,18 23,20 24.5,23.5 20.5,23.5 20.5,27.5 17,26 15,29.5 13,26 9.5,27.5 9.5,23.5 5.5,23.5 7,20 3,18 5.5,15 3,12 7,10 5.5,6.5 9.5,6.5 9.5,2.5 13,4" fill="url(#sawb)" stroke="#2d2d34" stroke-width="1.5" stroke-linejoin="round"/>'
    '<circle cx="15" cy="15" r="8.5" fill="none" stroke="#2d2d34" stroke-width="1.6"/>'
    '<circle cx="15" cy="15" r="3" fill="#e63946" stroke="#0d0205" stroke-width="1.2"/>'
    '<circle cx="15" cy="15" r="1" fill="#ffd95e"/>'
    '<line x1="15" y1="7.5" x2="15" y2="11" stroke="#2d2d34" stroke-width="1.4"/>'
    '<line x1="15" y1="19" x2="15" y2="22.5" stroke="#2d2d34" stroke-width="1.4"/>'
    '<line x1="7.5" y1="15" x2="11" y2="15" stroke="#2d2d34" stroke-width="1.4"/>'
    '<line x1="19" y1="15" x2="22.5" y2="15" stroke="#2d2d34" stroke-width="1.4"/>')

PLAFOND_SVG = svg(60, 20,
    '<defs>'
    '<linearGradient id="ceil" x1="0" y1="0" x2="0" y2="1">'
    '<stop offset="0" stop-color="#3d0714"/><stop offset="1" stop-color="#1a070b"/></linearGradient>'
    '<linearGradient id="cspi" x1="0" y1="0" x2="0" y2="1">'
    '<stop offset="0" stop-color="#e8e8f2"/><stop offset="1" stop-color="#8b8b98"/></linearGradient>'
    '</defs>'
    '<rect x="1" y="1" width="58" height="7" rx="2" fill="url(#ceil)" stroke="#0d0205" stroke-width="1.4"/>'
    '<polygon points="4,8 9,19 14,8" fill="url(#cspi)" stroke="#3d3d46" stroke-width="1.2" stroke-linejoin="round"/>'
    '<polygon points="18,8 24,19 30,8" fill="url(#cspi)" stroke="#3d3d46" stroke-width="1.2" stroke-linejoin="round"/>'
    '<polygon points="34,8 40,19 46,8" fill="url(#cspi)" stroke="#3d3d46" stroke-width="1.2" stroke-linejoin="round"/>'
    '<polygon points="50,8 55,19 58,8" fill="url(#cspi)" stroke="#3d3d46" stroke-width="1.2" stroke-linejoin="round"/>'
    '<polygon points="24,8 25.6,14 22.4,14" fill="#ff2e2e" opacity="0.85"/>'
    '<polygon points="40,8 41.6,14 38.4,14" fill="#ff2e2e" opacity="0.85"/>'
    '<line x1="6" y1="3.5" x2="54" y2="3.5" stroke="#8d7a84" stroke-width="0.8" opacity="0.45"/>')

TOUR_SVG = svg(26, 40,
    '<defs>'
    '<linearGradient id="crate" x1="0" y1="0" x2="1" y2="1">'
    '<stop offset="0" stop-color="#8d5a2b"/><stop offset="0.5" stop-color="#6b3f1d"/>'
    '<stop offset="1" stop-color="#3d220e"/></linearGradient>'
    '<linearGradient id="crate2" x1="0" y1="0" x2="1" y2="1">'
    '<stop offset="0" stop-color="#a4253a"/><stop offset="0.5" stop-color="#7a1626"/>'
    '<stop offset="1" stop-color="#3d0714"/></linearGradient>'
    '</defs>'
    '<ellipse cx="13" cy="38.5" rx="12" ry="2.4" fill="#0d0205" opacity="0.55"/>'
    '<rect x="2" y="26" width="22" height="12" fill="url(#crate)" stroke="#1a070b" stroke-width="1.6"/>'
    '<line x1="2" y1="32" x2="24" y2="32" stroke="#1a070b" stroke-width="1.2"/>'
    '<line x1="13" y1="26" x2="13" y2="38" stroke="#1a070b" stroke-width="1.2"/>'
    '<rect x="3.5" y="14" width="19" height="11" fill="url(#crate2)" stroke="#1a070b" stroke-width="1.6"/>'
    '<line x1="3.5" y1="19.5" x2="22.5" y2="19.5" stroke="#1a070b" stroke-width="1.1"/>'
    '<rect x="5.5" y="4" width="15" height="9.5" fill="url(#crate)" stroke="#1a070b" stroke-width="1.6"/>'
    '<line x1="5.5" y1="8.75" x2="20.5" y2="8.75" stroke="#1a070b" stroke-width="1"/>'
    '<polygon points="13,1 15,4 11,4" fill="#ffd95e" stroke="#1a070b" stroke-width="0.8"/>')

LAVE_SVG = svg(38, 16,
    '<defs>'
    '<linearGradient id="lav" x1="0" y1="0" x2="0" y2="1">'
    '<stop offset="0" stop-color="#ffd95e"/><stop offset="0.35" stop-color="#ff7a4d"/>'
    '<stop offset="1" stop-color="#c81d25"/></linearGradient>'
    '<radialGradient id="lavg" cx="0.5" cy="0.4" r="0.7">'
    '<stop offset="0" stop-color="#ff7a4d" stop-opacity="0.8"/>'
    '<stop offset="1" stop-color="#ff7a4d" stop-opacity="0"/></radialGradient>'
    '</defs>'
    '<ellipse cx="19" cy="9" rx="18.5" ry="6.5" fill="url(#lavg)"/>'
    '<path d="M 1 8 Q 5 4.5 9 7 Q 13 4 17 6.5 Q 21 3.5 25 6.5 Q 29 4 33 7 Q 36 5 37 8 Q 34 13 28 13.5 Q 19 14.5 10 13.5 Q 4 13 1 8 Z" fill="url(#lav)" stroke="#7a1626" stroke-width="1.4"/>'
    '<path d="M 6 9 Q 10 7.5 14 9" fill="none" stroke="#fff3c4" stroke-width="1" opacity="0.75"/>'
    '<path d="M 22 9.5 Q 26 8 30 9.5" fill="none" stroke="#fff3c4" stroke-width="1" opacity="0.75"/>'
    '<circle cx="12" cy="6.5" r="1.1" fill="#fff3c4" opacity="0.9"/>'
    '<circle cx="27" cy="7" r="0.9" fill="#fff3c4" opacity="0.9"/>')

PIECE_SVG = svg(18, 18,
    '<defs>'
    '<radialGradient id="coing" cx="0.38" cy="0.32" r="0.95">'
    '<stop offset="0" stop-color="#fff3b0"/><stop offset="0.45" stop-color="#ffd95e"/>'
    '<stop offset="0.8" stop-color="#f4c430"/><stop offset="1" stop-color="#a8821a"/></radialGradient>'
    '<radialGradient id="halog" cx="0.5" cy="0.5" r="0.5">'
    '<stop offset="0.55" stop-color="#ffd95e" stop-opacity="0.55"/>'
    '<stop offset="1" stop-color="#ffd95e" stop-opacity="0"/></radialGradient>'
    '</defs>'
    '<circle cx="9" cy="9" r="9" fill="url(#halog)"/>'
    '<circle cx="9" cy="9" r="7.6" fill="url(#coing)" stroke="#7a5a00" stroke-width="1.6"/>'
    '<circle cx="9" cy="9" r="5.2" fill="none" stroke="#c9971c" stroke-width="0.8" opacity="0.9"/>'
    '<polygon points="9,5.2 10.2,7.7 13,8 10.9,9.9 11.5,12.7 9,11.3 6.5,12.7 7.1,9.9 5,8 7.8,7.7" '
    'fill="#a8721a" stroke="#7a5a00" stroke-width="0.6" stroke-linejoin="round"/>'
    '<path d="M 4.2 5.5 Q 6.5 3 9.5 3.4" stroke="#fffbe0" stroke-width="1.5" fill="none" stroke-linecap="round" opacity="0.95"/>'
    '<circle cx="13.6" cy="6.4" r="0.8" fill="#fffbe0" opacity="0.9"/>')

POINT_SVG = svg(10, 10,
    '<circle cx="5" cy="5" r="5" fill="#ffd95e" opacity="0.28"/>'
    '<circle cx="5" cy="5" r="3.6" fill="#f4c430" stroke="#7a5a00" stroke-width="1.2"/>'
    '<circle cx="3.8" cy="3.8" r="1.1" fill="#fffbe0" opacity="0.95"/>')

def asset(svg):
    data = svg.encode("utf-8")
    md5 = hashlib.md5(data).hexdigest()
    return md5, md5 + ".svg", data

def asset_raw(data, ext):
    md5 = hashlib.md5(data).hexdigest()
    return md5, md5 + "." + ext, data

def sound_dict(name, triple):
    md5, f, d = triple
    return {"name": name, "assetId": md5, "md5ext": f, "dataFormat": "wav",
            "format": "", "rate": 22050, "sampleCount": len(d) // 2}

md_bg, f_bg, d_bg = asset(MENU_BG)
md_jeu, f_jeu, d_jeu = asset(JEU_BG)
md_stats, f_stats, d_stats = asset(STATS_BG)
md_ia, f_ia, d_ia = asset(IA_SVG)
md_ob, f_ob, d_ob = asset(OBS_SVG)
md_trou, f_trou, d_trou = asset(TROU_SVG)
md_fosse, f_fosse, d_fosse = asset(FOSSE_SVG)
md_march, f_march, d_march = asset(MARCHEUR_SVG)
md_volant, f_volant, d_volant = asset(VOLANT_SVG)
md_roul, f_roul, d_roul = asset(ROULEAU_SVG)
md_bras, f_bras, d_bras = asset(BRASIER_SVG)
md_scie, f_scie, d_scie = asset(SCIE_SVG)
md_plaf, f_plaf, d_plaf = asset(PLAFOND_SVG)
md_tour, f_tour, d_tour = asset(TOUR_SVG)
md_lave, f_lave, d_lave = asset(LAVE_SVG)
md_boss, f_boss, d_boss = asset(BOSS_SVG)
md_play, f_play, d_play = asset(PLAY_SVG)
md_statbtn, f_statbtn, d_statbtn = asset(STATS_BTN_SVG)
md_back, f_back, d_back = asset(BACK_SVG)
md_opt, f_opt, d_opt = asset(OPT_SVG)
MODE_ASSETS = [asset(s) for s in MODE_SVGS]
MODE_PICK_ASSETS = [asset(s) for s in MODE_PICK_SVGS]
md_mchoix, f_mchoix, d_mchoix = asset(MODECHOIX_BG)
md_cloud, f_cloud, d_cloud = asset(CLOUD_SVG)
md_band, f_band, d_band = asset(BAND_SVG)
md_plat, f_plat, d_plat = asset(PLAT_SVG)
md_pp, f_pp, d_pp = asset(POP_PLUS_SVG)
md_pc, f_pc, d_pc = asset(POP_CROIX_SVG)
md_pa, f_pa, d_pa = asset(POP_ARR_SVG)
md_ps, f_ps, d_ps = asset(POP_SEL_SVG)
md_ro, f_ro, d_ro = asset(ROCHER_SVG)
md_bu, f_bu, d_bu = asset(BUISSON_SVG)
md_pt, f_pt, d_pt = asset(POINT_SVG)
md_mu, f_mu, d_mu = asset(MUR_SVG)
md_pi, f_pi, d_pi = asset(PIQUE_SVG)
md_piece, f_piece, d_piece = asset(PIECE_SVG)
md_band2, f_band2, d_band2 = asset(BAND2_SVG)
md_spark, f_spark, d_spark = asset(SPARK_SVG)
md_boom, f_boom, d_boom = asset_raw(BOOM_WAV, "wav")
md_coin, f_coin, d_coin = asset_raw(COIN_WAV, "wav")
md_fanf, f_fanf, d_fanf = asset_raw(FANFARE_WAV, "wav")
md_niv, f_niv, d_niv = asset_raw(NIVEAU_WAV, "wav")

ALL_ASSETS = [(f_bg, d_bg), (f_jeu, d_jeu), (f_stats, d_stats), (f_ia, d_ia),
              (f_ob, d_ob), (f_play, d_play), (f_statbtn, d_statbtn),
              (f_back, d_back), (f_opt, d_opt), (f_cloud, d_cloud),
              (f_band, d_band), (f_plat, d_plat), (f_pp, d_pp), (f_pc, d_pc),
              (f_pa, d_pa), (f_ps, d_ps), (f_ro, d_ro), (f_bu, d_bu),
              (f_pt, d_pt), (f_mu, d_mu), (f_pi, d_pi), (f_piece, d_piece),
              (f_band2, d_band2), (f_spark, d_spark),
              (f_boom, d_boom), (f_coin, d_coin), (f_fanf, d_fanf), (f_niv, d_niv),
              *[(fa[1], fa[2]) for fa in MODE_PICK_ASSETS], (f_mchoix, d_mchoix)]

# ---------------------------------------------------------------- targets json
def costume(name, md5ext, cx, cy):
    return {"assetId": md5ext.split(".")[0], "name": name, "md5ext": md5ext,
            "dataFormat": "svg", "rotationCenterX": cx, "rotationCenterY": cy}

def vars_dict(t):
    return {vid(n): [n, v] for n, v in t.vars.items()}

def lists_dict(t):
    return {lid(n): [n, []] for n in t.lists}

BROADCASTS = {BCAST[name]: BC_NAME[name] for name in BCAST}

stage = {
    "isStage": True, "name": "Stage",
    "variables": vars_dict(STAGE), "lists": lists_dict(STAGE),
    "broadcasts": BROADCASTS, "blocks": STAGE.blocks, "comments": {},
    "currentCostume": 0, "costumes": [
        costume("Menu", f_bg, 240, 180),
        costume("ChoixMode", f_mchoix, 240, 180),
        costume("Jeu", f_jeu, 240, 180),
        costume("Stats", f_stats, 240, 180)],
    "sounds": [], "volume": 100, "layerOrder": 0,
    "tempo": 60, "videoTransparency": 50, "videoState": "on",
    "textToSpeechLanguage": None,
}

ia = {
    "isStage": False, "name": "IA",
    "variables": vars_dict(IA), "lists": {}, "broadcasts": BROADCASTS,
    "blocks": IA.blocks, "comments": {}, "currentCostume": 0,
    "costumes": [costume("IA", f_ia, 13, 13)],
    "sounds": [sound_dict("boom", (md_boom, f_boom, d_boom)),
               sound_dict("coin", (md_coin, f_coin, d_coin))],
    "volume": 20,
    "layerOrder": 4, "visible": False, "x": -300, "y": 200, "size": 100,
    "direction": 90, "draggable": False, "rotationStyle": "don't rotate",
}

obs = {
    "isStage": False, "name": "Obstacle",
    "variables": vars_dict(OBS), "lists": {}, "broadcasts": BROADCASTS,
    "blocks": OBS.blocks, "comments": {}, "currentCostume": 0,
    "costumes": [costume("cactus", f_ob, 12, 30),
                 costume("rocher", f_ro, 12, 30),
                 costume("buisson", f_bu, 12, 30),
                 costume("mur", f_mu, 12, 30),
                 costume("pique", f_pi, 12, 30),
                 costume("trou", f_trou, 15, 12),
                 costume("fosse", f_fosse, 17, 12),
                 costume("marcheur", f_march, 15, 14),
                 costume("volant", f_volant, 16, 11),
                 costume("rouleau", f_roul, 14, 14),
                 costume("brasier", f_bras, 13, 23),
                 costume("scie", f_scie, 15, 15),
                 costume("plafond", f_plaf, 30, 10),
                 costume("tour", f_tour, 13, 20),
                 costume("lave", f_lave, 19, 8),
                 costume("boss", f_boss, 55, 27)], "sounds": [], "volume": 100,
    "layerOrder": 3, "visible": False, "x": 300, "y": -50, "size": 100,
    "direction": 90, "draggable": False, "rotationStyle": "all around",
}

nuage = {
    "isStage": False, "name": "Nuage",
    "variables": vars_dict(NUAGE), "lists": {}, "broadcasts": BROADCASTS,
    "blocks": NUAGE.blocks, "comments": {}, "currentCostume": 0,
    "costumes": [costume("Nuage", f_cloud, 45, 20)], "sounds": [], "volume": 100,
    "layerOrder": 1, "visible": False, "x": -60, "y": 120, "size": 100,
    "direction": 90, "draggable": False, "rotationStyle": "don't rotate",
}

plat = {
    "isStage": False, "name": "Plateforme",
    "variables": vars_dict(PLAT), "lists": {}, "broadcasts": BROADCASTS,
    "blocks": PLAT.blocks, "comments": {}, "currentCostume": 0,
    "costumes": [costume("Plateforme", f_plat, 50, 9)], "sounds": [], "volume": 100,
    "layerOrder": 2, "visible": False, "x": 300, "y": 0, "size": 100,
    "direction": 90, "draggable": False, "rotationStyle": "don't rotate",
}

monitors = []
MON_POS = {"temps": (-238, 158), "niveau": (-238, 130), G: (-238, 102), "record": (-238, 74),
           "vivants": (-238, 46), "vitesse": (-238, 18), "apprentissage": (-238, -10),
           GENE: (-238, -38), GENEB: (-238, -122), GENEC: (-238, -150),
           GENED: (-130, -178), GENEE: (-238, -178),
           "population": (-238, -66), "mutation": (-238, -94),
           "intervalle": (-238, -122)}
for vname in ["niveau", G, "record", "vivants", "vitesse", "apprentissage", "temps", GENE, GENEB, GENEC,
              GENED, GENEE, "population", "mutation", "intervalle"]:
    mx, my = MON_POS[vname]
    monitors.append({"id": vid(vname), "mode": "default", "opcode": "data_variable",
                     "params": {"VARIABLE": vname}, "sprite": None, "value": 0,
                     "width": 0, "height": 0, "x": mx, "y": my, "visible": False,
                     "sliderMin": 0, "sliderMax": 100, "isDiscrete": True})
monitors.append({"id": vid("compteurGen"), "mode": "large", "opcode": "data_variable",
                 "params": {"VARIABLE": G}, "sprite": None, "value": 0,
                 "width": 0, "height": 0, "x": 150, "y": 152, "visible": True,
                 "sliderMin": 0, "sliderMax": 100, "isDiscrete": True})
STATS_POS = [(G, -238, 118), ("record", -130, 118), (GENE, -5, 118), (GENEB, 110, 118),
             (GENEC, 210, 118), (GENED, 210, 92), (GENEE, 210, 66),
             ("population", -238, 92), ("mutation", -130, 92),
             ("vitesse", -5, 92), ("intervalle", 110, 92),
             (FORCE, -238, 66), (GRAV, -140, 66), (BONUS, -60, 66),
             (PENAL, 60, 66), (TOBS, 140, 66), ("survivants", -238, 40)]
for vname, mx, my in STATS_POS:
    monitors.append({"id": vid(vname), "mode": "default", "opcode": "data_variable",
                     "params": {"VARIABLE": vname}, "sprite": None, "value": 0,
                     "width": 0, "height": 0, "x": mx, "y": my, "visible": True,
                     "sliderMin": 0, "sliderMax": 100, "isDiscrete": True})

btn_play = {
    "isStage": False, "name": "BoutonJouer",
    "variables": {}, "lists": {}, "broadcasts": BROADCASTS,
    "blocks": BTN_PLAY.blocks, "comments": {}, "currentCostume": 0,
    "costumes": [costume("JOUER", f_play, 85, 25)], "sounds": [], "volume": 100,
    "layerOrder": 5, "visible": False, "x": 0, "y": 15, "size": 100,
    "direction": 90, "draggable": False, "rotationStyle": "don't rotate",
}

btn_stats = {
    "isStage": False, "name": "BoutonStats",
    "variables": {}, "lists": {}, "broadcasts": BROADCASTS,
    "blocks": BTN_STATS.blocks, "comments": {}, "currentCostume": 0,
    "costumes": [costume("STATS", f_statbtn, 85, 25)], "sounds": [], "volume": 100,
    "layerOrder": 6, "visible": False, "x": 0, "y": -55, "size": 100,
    "direction": 90, "draggable": False, "rotationStyle": "don't rotate",
}

btn_opt = {
    "isStage": False, "name": "BoutonOptions",
    "variables": {}, "lists": {}, "broadcasts": BROADCASTS,
    "blocks": BTN_OPT.blocks, "comments": {}, "currentCostume": 0,
    "costumes": [costume("OPTIONS", f_opt, 85, 25)], "sounds": [], "volume": 100,
    "layerOrder": 7, "visible": False, "x": -95, "y": -125, "size": 100,
    "direction": 90, "draggable": False, "rotationStyle": "don't rotate",
}

btn_mode = {
    "isStage": False, "name": "BoutonMode",
    "variables": {}, "lists": {}, "broadcasts": BROADCASTS,
    "blocks": BTN_MODE.blocks, "comments": {}, "currentCostume": 0,
    "costumes": [costume(name, fa[1], 85, 25)
                 for name, fa in zip(MODE_LABELS, MODE_ASSETS)],
    "sounds": [], "volume": 100,
    "layerOrder": 12, "visible": False, "x": 95, "y": -125, "size": 100,
    "direction": 90, "draggable": False, "rotationStyle": "don't rotate",
}

mode_btns = []
for k, (lbl, fa) in enumerate(zip(MODE_LABELS, MODE_PICK_ASSETS), 1):
    gx = -95 if k % 2 == 1 else 95
    gy = 60 - ((k - 1) // 2) * 70
    mode_btns.append({
        "isStage": False, "name": "Mode" + str(k),
        "variables": {}, "lists": {}, "broadcasts": BROADCASTS,
        "blocks": MODE_BTNS[k - 1].blocks, "comments": {}, "currentCostume": 0,
        "costumes": [costume(lbl, fa[1], 85, 25)], "sounds": [], "volume": 100,
        "layerOrder": 12 + k, "visible": False, "x": gx, "y": gy, "size": 100,
        "direction": 90, "draggable": False, "rotationStyle": "don't rotate",
    })

btn_back = {
    "isStage": False, "name": "BoutonRetour",
    "variables": {}, "lists": {}, "broadcasts": BROADCASTS,
    "blocks": BTN_BACK.blocks, "comments": {}, "currentCostume": 0,
    "costumes": [costume("MENU", f_back, 55, 19)], "sounds": [], "volume": 100,
    "layerOrder": 8, "visible": False, "x": -180, "y": 155, "size": 100,
    "direction": 90, "draggable": False, "rotationStyle": "don't rotate",
}

annonce = {
    "isStage": False, "name": "Annonce",
    "variables": {}, "lists": {}, "broadcasts": BROADCASTS,
    "blocks": ANNONCE.blocks, "comments": {}, "currentCostume": 0,
    "costumes": [costume("Banniere", f_band, 150, 35),
                 costume("record", f_band2, 150, 35)],
    "sounds": [sound_dict("niveau", (md_niv, f_niv, d_niv)),
               sound_dict("fanfare", (md_fanf, f_fanf, d_fanf))],
    "volume": 60,
    "layerOrder": 9, "visible": False, "x": 0, "y": 60, "size": 100,
    "direction": 90, "draggable": False, "rotationStyle": "don't rotate",
}

pop = {
    "isStage": False, "name": "Pop",
    "variables": vars_dict(POP), "lists": {}, "broadcasts": BROADCASTS,
    "blocks": POP.blocks, "comments": {}, "currentCostume": 0,
    "costumes": [costume("plus", f_pp, 23, 23),
                 costume("croix", f_pc, 18, 18),
                 costume("arrivee", f_pa, 90, 23),
                 costume("selection", f_ps, 100, 23),
                 costume("spark", f_spark, 7, 7)], "sounds": [], "volume": 100,
    "layerOrder": 10, "visible": False, "x": 0, "y": 40, "size": 100,
    "direction": 90, "draggable": False, "rotationStyle": "don't rotate",
}

piece = {
    "isStage": False, "name": "Piece",
    "variables": vars_dict(PIECE), "lists": {}, "broadcasts": BROADCASTS,
    "blocks": PIECE.blocks, "comments": {}, "currentCostume": 0,
    "costumes": [costume("Piece", f_piece, 9, 9)], "sounds": [], "volume": 100,
    "layerOrder": 6, "visible": False, "x": 300, "y": -40, "size": 100,
    "direction": 90, "draggable": False, "rotationStyle": "don't rotate",
}

point = {
    "isStage": False, "name": "Point",
    "variables": vars_dict(POINT), "lists": {}, "broadcasts": BROADCASTS,
    "blocks": POINT.blocks, "comments": {}, "currentCostume": 0,
    "costumes": [costume("Point", f_pt, 5, 5)], "sounds": [], "volume": 100,
    "layerOrder": 11, "visible": False, "x": 0, "y": 0, "size": 100,
    "direction": 90, "draggable": False, "rotationStyle": "don't rotate",
}

project = {
    "targets": [stage, nuage, plat, obs, piece, ia, btn_play, btn_stats, btn_opt,
                btn_mode, btn_back, annonce, pop, point,
                *mode_btns],
    "monitors": monitors,
    "extensions": [],
    "meta": {"semver": "3.0.0", "vm": "2.3.4", "agent": "Vibe Code"},
}

# ---------------------------------------------------------------- validation
def fix_stop_mutations(proj):
    # le bloc stop avec un bloc suivant doit porter la mutation hasNext
    for tgt in proj["targets"]:
        for b in tgt["blocks"].values():
            if b["opcode"] == "control_stop" and b["next"]:
                b["mutation"] = {"tagName": "mutation", "children": [],
                                 "hasNext": "true"}

def validate(proj):
    all_ids = set()
    for tgt in proj["targets"]:
        all_ids |= set(tgt["blocks"].keys())
    declared_vars, declared_lists, broadcasts = set(), set(), set()
    used_v, used_l, used_b = set(), set(), set()
    for tgt in proj["targets"]:
        declared_vars |= {name for name, _ in tgt["variables"].values()}
        declared_lists |= {name for name, _ in tgt["lists"].values()}
        broadcasts |= set(tgt["broadcasts"].values())
    for tgt in proj["targets"]:
        for bid, b in tgt["blocks"].items():
            f = b["fields"]
            if "VARIABLE" in f: used_v.add(f["VARIABLE"][0])
            if "LIST" in f: used_l.add(f["LIST"][0])
            if "BROADCAST_OPTION" in f: used_b.add(f["BROADCAST_OPTION"][0])
            for iname, val in b["inputs"].items():
                kind = val[0]
                if kind in (2, 3):
                    assert val[1] in all_ids, (tgt["name"], bid, iname, val)
                if kind == 3:
                    assert val[2] in all_ids, (tgt["name"], bid, iname, val)
            for stack in ("SUBSTACK", "SUBSTACK2"):
                if stack in b["inputs"]:
                    assert b["inputs"][stack][0] == 2
            if b["next"]:
                assert b["next"] in tgt["blocks"], (tgt["name"], bid)
                assert tgt["blocks"][b["next"]]["parent"] == bid
    assert not (used_v - declared_vars), used_v - declared_vars
    assert not (used_l - declared_lists), used_l - declared_lists
    assert not (used_b - broadcasts), used_b - broadcasts
    ids = [bid for t in proj["targets"] for bid in t["blocks"]]
    assert len(ids) == len(set(ids))
    print("validation OK \u2014 %d blocs" % len(ids))

fix_stop_mutations(project)
validate(project)

out = "ia_apprend_jouer_code_bh.sb3"
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    z.writestr("project.json", json.dumps(project, ensure_ascii=False))
    for fname, fdata in ALL_ASSETS:
        z.writestr(fname, fdata)
print("ecrit:", out, os.path.getsize(out), "octets")
