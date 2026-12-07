#!/usr/bin/env python3
"""Genere un projet Scratch 3 (.sb3) : simulation d'IA genetique qui apprend a sauter
par-dessus des obstacles, dans le style des videos de Code BH.
Menu de reglages (population, mutation, vitesse, intervalle des vagues) + stats."""
import json, hashlib, zipfile, os

# ---------------------------------------------------------------- ids
def vid(name): return "v_" + name
def lid(name): return "l_" + name
BCAST = {"tue": "bc_tue", "demarrer": "bc_demarrer",
         "lancerJeu": "bc_lancerjeu", "voirStats": "bc_voirstats",
         "retourMenu": "bc_retourmenu", "options": "bc_options",
         "niveauUp": "bc_niveauup", "nouveauNiveau": "bc_nouveauniveau",
         "bravo": "bc_bravo", "oups": "bc_oups", "arrivee": "bc_arrivee",
         "selection": "bc_selection",
         "majGraph": "bc_majgraph", "effacePoints": "bc_effacepoints"}
BC_NAME = {"tue": "tue", "demarrer": "d\u00e9marrer",
           "lancerJeu": "lancerJeu", "voirStats": "voirStats",
           "retourMenu": "retourMenu", "options": "options",
           "niveauUp": "niveauSup\u00e9rieur", "nouveauNiveau": "nouveau niveau",
           "bravo": "bravo +1", "oups": "oups", "arrivee": "arriv\u00e9e +20",
           "selection": "s\u00e9lection",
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
                 "*": "operator_multiply", "/": "operator_divide"}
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
          "cameraX", "leaderX",
          "g\u00e8ne du meilleur", "g\u00e8ne recul"]:
    STAGE.addvar(n)
for n in ["genes", "genesB", "fitness", "slotX", "slotVivant", "platX", "platY",
          "lvlType", "lvlD", "lvlHaut", "lvlTaille", "histo",
          "survivants saut", "survivants recul"]:
    STAGE.addlist(n)
for n in ["platIdx", "hauteurPlat"]:
    STAGE.addvar(n)
for n in ["vy", "monGene", "monGene2", "monIndex", "mesPoints", "auSol", "maTaille",
          "ptsTmp", "obDist", "recul", "precPts", "surPlat", "monX"]:
    IA.addvar(n)
for n in ["monSlot", "monY", "monX"]:
    PLAT.addvar(n)
for n in ["estClone", "nuageV"]:
    NUAGE.addvar(n)
for n in ["monSlot", "iLoc", "jLoc", "maGen", "typeTmp",
          "tailleTmp", "nbEv", "monType", "monX"]:
    OBS.addvar(n)
for n in ["estClone"]:
    POINT.addvar(n)

G = "g\u00e9n\u00e9ration"
GENE = "g\u00e8ne du meilleur"
GENEB = "g\u00e8ne recul"
SURVG = "survivants saut"
SURVB = "survivants recul"
FORCE = "force saut"
GRAV = "gravit\u00e9"
BONUS = "bonus arriv\u00e9e"
PENAL = "p\u00e9nalit\u00e9"
TOBS = "taille obs"

def clamp(var, lo, hi):
    return (
        ("if", ("cmp", "<", V(var), lo), ("set", var, lo)),
        ("if", ("cmp", ">", V(var), hi), ("set", var, hi)))

MON_GAME = ["niveau", G, "record", "vivants", "vitesse", "apprentissage"]
MON_STATS = [G, "record", GENE, GENEB, "population", "mutation", "vitesse", "intervalle",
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
    ("set", "vitesse", 6),
    ("set", "population", 20),
    ("set", "mutation", 20),
    ("set", "intervalle", 1.5),
    ("set", GENE, 30),
    ("set", GENEB, 15),
    ("set", FORCE, 14),
    ("set", GRAV, 1),
    ("set", BONUS, 20),
    ("set", PENAL, 1),
    ("set", TOBS, 100),
    ("set", "d\u00e9marr\u00e9", 0),
    ("set", "tailleObstacle", 100),
    ("set", "ecranStats", 0),
    ("set", "cameraX", 0),
    ("set", "leaderX", -225),
    ("deleteall", "histo"),
    ("deleteall", SURVG),
    ("deleteall", SURVB),
    ("set", "survivants", 0),
    *hide_mons(MON_GAME + MON_STATS))

# ---- Plateforme : CAMERA qui suit le bot de tete (monde de 4600 px de large)
# (sur un sprite : le stopother de la scene ne doit pas la tuer)
flaghat(PLAT, 60, 900,
    ("forever",
        ("set", "cameraX", ("op", "-", V("leaderX"), 160)),
        ("if", ("cmp", "<", V("cameraX"), 0),
            ("set", "cameraX", 0)),
        ("if", ("cmp", ">", V("cameraX"), 4200),
            ("set", "cameraX", 4200))))

# ---- Stage : bouton JOUER -> demarrage immediat avec les reglages actuels
bcasthat(STAGE, "lancerJeu", 60, 320,
    ("stopother",),
    ("broadcast", "tue"),
    ("set", G, 1),
    ("set", "record", 0),
    ("set", "niveau", 1),
    ("set", "vitesse", 6),
    ("set", GENE, 30),
    ("set", GENEB, 15),
    ("deleteall", SURVG),
    ("deleteall", SURVB),
    ("set", "survivants", 0),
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
        ("deleteall", "genes"),
        ("deleteall", "genesB"),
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
                [("set", "geneTmp", ("rand", 10, 80))]),
            ("if", ("cmp", "<", V("geneTmp"), 10),
                ("set", "geneTmp", 10)),
            ("if", ("cmp", ">", V("geneTmp"), 80),
                ("set", "geneTmp", 80)),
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
            ("addlist", "fitness", 0),
            ("cloneof", "IA")),
        ("resettimer",),
        ("waituntil", ("or",
            ("cmp", "=", V("vivants"), 0),
            ("cmp", ">", ("timer",), 90))),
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
        ("set", "i", 1),
        ("repeat", V("population"),
            ("if", ("cmp", ">", ("item", "fitness", V("i")), -1),
                ("addlist", SURVG, ("item", "genes", V("i"))),
                ("addlist", SURVB, ("item", "genesB", V("i")))),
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
            ("set", "record", V("bestFit"))),
        ("addlist", "histo", V("bestFit")),
        ("if", ("cmp", ">", ("length", "histo"), 30),
            ("delete", "histo", 1)),
        ("if", ("cmp", "=", V("ecranStats"), 1),
            ("broadcast", "majGraph")),
        ("set", GENE, ("item", "genes", V("bestI"))),
        ("set", GENEB, ("item", "genesB", V("bestI"))),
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
# 2 genes appris : gène du meilleur = distance de saut,
#                  gène recul = il recule a gauche pour prendre de l'elan
def decision_bot():
    return ("ifelse", ("cmp", "<", V("obDist"), V("monGene")),
        [("ifelse", ("and",
             ("cmp", "<", V("obDist"), V("monGene2")),
             ("cmp", "<", V("recul"), 40)),
            [("change", "monX", ("op", "*", ("op", "/", V("vitesse"), 3), -1)),
             ("change", "recul", 1)],
            [("set", "recul", 0),
             ("set", "vy", V(FORCE)),
             ("set", "auSol", 0)])],
        [("change", "monX", ("op", "/", V("vitesse"), 3))])

clonehat(IA, 60, 20,
    ("set", "monIndex", V("indexClones")),
    ("set", "monGene", ("item", "genes", V("monIndex"))),
    ("set", "monGene2", ("item", "genesB", V("monIndex"))),
    ("show",),
    ("set", "monX", ("op", "+", -225, ("rand", 0, 15))),
    ("goto", ("op", "-", V("monX"), V("cameraX")), -65),
    ("set", "vy", 0),
    ("set", "mesPoints", 0),
    ("set", "auSol", 1),
    ("set", "recul", 0),
    ("set", "precPts", 0),
    ("forever",
        ("if", ("cmp", "=", V("auSol"), 0),
            ("changey", V("vy")),
            ("change", "vy", ("op", "*", -1, V(GRAV))),
            ("if", ("cmp", "<", ("ypos",), -65),
                ("sety", -65),
                ("set", "vy", 0),
                ("set", "auSol", 1))),
        ("if", ("and",
            ("cmp", "=", V("auSol"), 0),
            ("cmp", "<", V("vy"), 0)),
            atterri_plat(1), atterri_plat(2), atterri_plat(3),
            atterri_plat(4), atterri_plat(5), atterri_plat(6)),
        ("set", "surPlat", 0),
        quitte_plat(1), quitte_plat(2), quitte_plat(3),
        quitte_plat(4), quitte_plat(5), quitte_plat(6),
        ("if", ("and",
            ("cmp", "=", V("auSol"), 1),
            ("cmp", ">", ("ypos",), -63),
            ("cmp", "=", V("surPlat"), 0)),
            ("set", "auSol", 0)),
        ("if", ("cmp", "=", V("auSol"), 1),
            ("set", "obDist", 9999),
            scan_devant(1), scan_devant(2), scan_devant(3),
            scan_devant(4), scan_devant(5), scan_devant(6),
            ("ifelse", ("cmp", ">", ("rand", 1, 100), V("apprentissage")),
                [("if", ("cmp", "=", ("rand", 1, 4), 1),
                    ("change", "monX", ("op", "*", ("op", "/", V("vitesse"), 9), -1))),
                 ("if", ("cmp", ">", ("rand", 1, 4), 2),
                    ("change", "monX", ("op", "/", V("vitesse"), 9))),
                 ("if", ("cmp", "<", ("rand", 1, 100), 8),
                    ("set", "vy", V(FORCE)),
                    ("set", "auSol", 0))],
                [decision_bot()])),
        ("if", ("cmp", "=", V("auSol"), 0),
            ("change", "monX", ("op", "/", V("vitesse"), 3))),
        ("if", ("cmp", "<", V("monX"), -235),
            ("set", "monX", -235)),
        ("if", ("cmp", ">", V("monX"), V("leaderX")),
            ("set", "leaderX", V("monX"))),
        ("setx", ("op", "-", V("monX"), V("cameraX"))),
        ("set", "ptsTmp", 0),
        compte_slot(1), compte_slot(2), compte_slot(3),
        compte_slot(4), compte_slot(5), compte_slot(6),
        ("set", "mesPoints", V("ptsTmp")),
        ("if", ("cmp", ">", V("mesPoints"), V("precPts")),
            ("broadcast", "bravo")),
        ("set", "precPts", V("mesPoints")),
        ("if", ("cmp", ">", V("monX"), 4400),
            ("replace", "fitness", V("monIndex"), ("op", "+", V("mesPoints"), V(BONUS))),
            ("change", "vivants", -1),
            ("hide",),
            ("broadcast", "arrivee"),
            ("deleteclone",)),
        ("if", ("touching", "Obstacle"),
            ("replace", "fitness", V("monIndex"), 0),
            ("if", ("cmp", ">", V("mesPoints"), V(PENAL)),
                ("replace", "fitness", V("monIndex"),
                    ("op", "-", V("mesPoints"), V(PENAL)))),
            ("change", "vivants", -1),
            ("hide",),
            ("broadcast", "oups"),
            ("deleteclone",))))

# ---- IA : fin forcee (timeout de generation)
# garde-fou : les sprites originaux (monIndex = 0) ne touchent a rien
bcasthat(IA, "tue", 460, 20,
    ("if", ("cmp", ">", V("monIndex"), 0),
        ("replace", "fitness", V("monIndex"), V("mesPoints")),
        ("change", "vivants", -1),
        ("deleteclone",)))


# ---- Boutons : visibilite (init au drapeau, puis selon l'ecran) + clic
# les boutons n'apparaissent qu'apres le drapeau vert : ainsi les boucles du jeu
# (obstacles, positions) sont toujours initialisees avant de pouvoir cliquer
for BTN, action in ((BTN_PLAY, "lancerJeu"), (BTN_STATS, "voirStats"),
                    (BTN_OPT, "options")):
    flaghat(BTN, 60, 20,
        ("if", ("cmp", "=", V("d\u00e9marr\u00e9"), 0), ("show",)),
        ("if", ("cmp", "=", V("d\u00e9marr\u00e9"), 1), ("hide",)))
    backdrophat(BTN, "Menu", 60, 100, ("show",))
    backdrophat(BTN, "Jeu", 60, 180, ("hide",))
    backdrophat(BTN, "Stats", 60, 260, ("hide",))
    clickedhat(BTN, 60, 340, ("broadcast", action))

flaghat(BTN_BACK, 60, 20,
    ("if", ("cmp", "=", V("d\u00e9marr\u00e9"), 0), ("hide",)),
    ("if", ("cmp", "=", V("d\u00e9marr\u00e9"), 1), ("show",)))
backdrophat(BTN_BACK, "Menu", 60, 100, ("hide",))
backdrophat(BTN_BACK, "Jeu", 60, 180, ("show",))
backdrophat(BTN_BACK, "Stats", 60, 260, ("show",))
clickedhat(BTN_BACK, 60, 340, ("broadcast", "retourMenu"))

# ---- Nuages : decore qui defile en parallaxe (vitesse liee au jeu)
flaghat(NUAGE, 60, 20, ("hide",), ("set", "estClone", 0))
backdrophat(NUAGE, "Menu", 60, 100, ("hide",))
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
    ("front",),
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
bcasthat(POP, "bravo", 60, 260,
    ("costume", "plus"),
    ("goto", ("rand", -80, 80), ("rand", 30, 70)),
    ("front",),
    ("show",),
    ("wait", 0.4),
    ("hide",))
bcasthat(POP, "oups", 60, 480,
    ("costume", "croix"),
    ("goto", ("rand", -80, 80), ("rand", -10, 30)),
    ("front",),
    ("show",),
    ("wait", 0.4),
    ("hide",))
bcasthat(POP, "arrivee", 60, 700,
    ("costume", "arrivee"),
    ("goto", 0, 40),
    ("front",),
    ("show",),
    ("wait", 1),
    ("hide",))
bcasthat(POP, "selection", 60, 940,
    ("costume", "selection"),
    ("goto", 0, 40),
    ("front",),
    ("show",),
    ("wait", 1),
    ("hide",))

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
    ("repeat", 6,
        ("addlist", "slotX", 9999),
        ("addlist", "slotVivant", 0)))

def cherche_slot():
    return (
        ("set", "jLoc", 1),
        ("set", "slotIdx", 0),
        ("repeatuntil", ("or",
            ("cmp", ">", V("slotIdx"), 0),
            ("cmp", ">", V("jLoc"), 6)),
            ("ifelse", ("and",
                ("cmp", "<", V("jLoc"), 7),
                ("cmp", "=", ("item", "slotVivant", V("jLoc")), 0)),
                [("set", "slotIdx", V("jLoc"))],
                [("change", "jLoc", 1)])))

def cherche_plat():
    return (
        ("set", "jLoc2", 1),
        ("set", "platIdx", 0),
        ("repeatuntil", ("or",
            ("cmp", ">", V("platIdx"), 0),
            ("cmp", ">", V("jLoc2"), 6)),
            ("ifelse", ("and",
                ("cmp", "<", V("jLoc2"), 7),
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
                ("op", "/", 4000, ("op", "+", V("nbEv"), 1)),
                ("op", "-", V("iLoc"), 1)),
                ("rand", -8, 8)))),
        ("set", "typeTmp", ("rand", 1, 4)),
        ("if", ("and", ("cmp", "<", V("typeTmp"), 4), ("cmp", "=", V("niveau"), 1)),
            ("set", "typeTmp", 1)),
        ("if", ("and", ("cmp", "=", V("typeTmp"), 3), ("cmp", "<", V("niveau"), 3)),
            ("set", "typeTmp", 1)),
        ("addlist", "lvlType", V("typeTmp")),
        ("addlist", "lvlD", V("xSpawn")),
        ("addlist", "lvlHaut", ("rand", -20, 10)),
        ("set", "tailleTmp", V(TOBS)),
        ("addlist", "lvlTaille", V("tailleTmp")))

bcasthat(OBS, "nouveauNiveau", 60, 20,
    ("set", "maGen", V(G)),
    ("deleteall", "lvlType"),
    ("deleteall", "lvlD"),
    ("deleteall", "lvlHaut"),
    ("deleteall", "lvlTaille"),
    ("set", "nbEv", 4),
    ("change", "nbEv", V("niveau")),
    ("if", ("cmp", ">", V("nbEv"), 6),
        ("set", "nbEv", 6)),
    ("set", "iLoc", 0),
    ("repeatuntil", ("cmp", ">", V("iLoc"), V("nbEv")),
        ("change", "iLoc", 1),
        ("if", ("not", ("cmp", ">", V("iLoc"), V("nbEv"))),
            *etape_niveau())),
    ("set", "iLoc", 0),
    ("repeatuntil", ("or",
        ("cmp", ">", V("iLoc"), V("nbEv")),
        ("or",
            ("cmp", "=", V("d\u00e9marr\u00e9"), 0),
            ("cmp", "<", V(G), V("maGen")))),
        ("change", "iLoc", 1),
        ("if", ("not", ("cmp", ">", V("iLoc"), V("nbEv"))),
            ("set", "xSpawn", ("item", "lvlD", V("iLoc"))),
            ("if", ("cmp", "=", ("item", "lvlType", V("iLoc")), 4),
                *cherche_plat(),
                ("if", ("cmp", ">", V("platIdx"), 0),
                    ("set", "hauteurPlat", ("item", "lvlHaut", V("iLoc"))),
                    ("cloneof", "Plateforme"))),
            ("if", ("cmp", "<", ("item", "lvlType", V("iLoc")), 4),
                *cherche_slot(),
                ("if", ("cmp", ">", V("slotIdx"), 0),
                    ("replace", "slotVivant", V("slotIdx"), 1),
                    ("set", "tailleObstacle", ("item", "lvlTaille", V("iLoc"))),
                    ("set", "typeObstacle", ("item", "lvlType", V("iLoc"))),
                    ("cloneof", "_myself_"))))),
    ("if", ("or",
        ("cmp", "=", V("d\u00e9marr\u00e9"), 0),
        ("cmp", "<", V(G), V("maGen"))),
        ("broadcast", "tue")),
    ("set", "niveauFini", 1))

# ---- Obstacle : vie d'un clone (IMMOBILE : pose une fois a sa place fixe)
# publie sa position dans slotX une seule fois ; libere son slot uniquement
# quand le broadcast tue arrête la generation
clonehat(OBS, 60, 900,
    ("set", "monSlot", V("slotIdx")),
    ("set", "maTaille", V("tailleObstacle")),
    ("set", "monType", V("typeObstacle")),
    ("set", "monX", V("xSpawn")),
    ("ifelse", ("cmp", ">", V("monSlot"), 0),
        [("goto", ("op", "-", V("monX"), V("cameraX")), ("op", "+", -80,
            ("op", "/", ("op", "*", 30, V("maTaille")), 100))),
         ("setsize", V("maTaille")),
         ("if", ("cmp", "=", V("monType"), 1), ("costume", "cactus")),
         ("if", ("cmp", "=", V("monType"), 2), ("costume", "rocher")),
         ("if", ("cmp", "=", V("monType"), 3), ("costume", "buisson")),
         ("show",),
         ("replace", "slotX", V("monSlot"), V("monX")),
         ("forever", ("setx", ("op", "-", V("monX"), V("cameraX"))))],
        [("deleteclone",)]))

# ---- Obstacle : fin forcee (timeout de generation)
# garde-fou : l'original (monSlot = 0) ne fait rien
bcasthat(OBS, "tue", 460, 20,
    ("if", ("cmp", ">", V("monSlot"), 0),) + libere_slot() + (("deleteclone",),))

# ---- Plateforme : iles flottantes (6 slots max)
# chaque plateforme publie sa position reelle dans platX/platY a chaque image :
# les IA y atterrissent dessus ; le parcours (sprite Obstacle) decide quand et
# a quelle hauteur les creer
flaghat(PLAT, 60, 20,
    ("hide",),
    ("deleteall", "platX"),
    ("deleteall", "platY"),
    ("repeat", 6,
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
def svg(w, h, body):
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" '
            'viewBox="0 0 %d %d">%s</svg>' % (w, h, w, h, body))

IA_SVG = svg(26, 26,
    '<circle cx="13" cy="13" r="11.5" fill="#ffb03a" stroke="#a85e00" stroke-width="2"/>'
    '<circle cx="13" cy="13" r="11.5" fill="none" stroke="#a85e00" stroke-width="2"/>'
    '<circle cx="9" cy="11" r="3" fill="#ffffff"/><circle cx="17" cy="11" r="3" fill="#ffffff"/>'
    '<circle cx="9.8" cy="11.5" r="1.4" fill="#222222"/><circle cx="17.8" cy="11.5" r="1.4" fill="#222222"/>'
    '<path d="M 9 17 Q 13 20 17 17" stroke="#a85e00" stroke-width="1.6" fill="none" stroke-linecap="round"/>'
    '<ellipse cx="6" cy="6" rx="2.5" ry="1.4" fill="#ffe08a" opacity="0.8"/>')

OBS_SVG = svg(24, 60,
    '<rect x="2" y="1" width="20" height="58" rx="6" fill="#2fa84f" stroke="#1c6b33" stroke-width="2"/>'
    '<rect x="-6" y="22" width="10" height="5" rx="2.5" fill="#2fa84f" stroke="#1c6b33" stroke-width="1.5"/>'
    '<rect x="-6" y="18" width="5" height="9" rx="2.5" fill="#2fa84f" stroke="#1c6b33" stroke-width="1.5"/>'
    '<rect x="20" y="14" width="10" height="5" rx="2.5" fill="#2fa84f" stroke="#1c6b33" stroke-width="1.5"/>'
    '<rect x="25" y="10" width="5" height="9" rx="2.5" fill="#2fa84f" stroke="#1c6b33" stroke-width="1.5"/>'
    '<line x1="7" y1="8" x2="7" y2="14" stroke="#1c6b33" stroke-width="1"/>'
    '<line x1="14" y1="20" x2="14" y2="26" stroke="#1c6b33" stroke-width="1"/>'
    '<line x1="8" y1="34" x2="8" y2="40" stroke="#1c6b33" stroke-width="1"/>'
    '<line x1="15" y1="46" x2="15" y2="52" stroke="#1c6b33" stroke-width="1"/>'
    '<ellipse cx="12" cy="58" rx="11" ry="2.5" fill="#1c6b33" opacity="0.35"/>')

MENU_BG = svg(480, 360,
    '<defs><linearGradient id="g1" x1="0" y1="0" x2="0" y2="1">'
    '<stop offset="0" stop-color="#141b33"/><stop offset="0.6" stop-color="#2b2d5e"/>'
    '<stop offset="1" stop-color="#6b3fa0"/></linearGradient></defs>'
    '<rect width="480" height="360" fill="url(#g1)"/>'
    '<circle cx="410" cy="60" r="26" fill="#fff3c4" opacity="0.9"/>'
    '<circle cx="400" cy="54" r="26" fill="#2b2d5e"/>'
    '<circle cx="60" cy="50" r="1.6" fill="#ffffff"/><circle cx="130" cy="90" r="1.2" fill="#ffffff"/>'
    '<circle cx="220" cy="40" r="1.8" fill="#ffffff"/><circle cx="320" cy="120" r="1.2" fill="#ffffff"/>'
    '<circle cx="90" cy="150" r="1.4" fill="#ffffff"/><circle cx="380" cy="170" r="1.6" fill="#ffffff"/>'
    '<circle cx="180" cy="190" r="1.2" fill="#ffffff"/>'
    '<polygon points="-20,300 90,210 200,300" fill="#1f2347"/>'
    '<polygon points="150,300 280,190 420,300" fill="#262a52"/>'
    '<rect y="296" width="480" height="64" fill="#141828"/>'
    '<text x="243" y="88" font-family="sans-serif" font-size="36" font-weight="bold" '
    'fill="#000000" opacity="0.4" text-anchor="middle">IA APPREND</text>'
    '<text x="240" y="85" font-family="sans-serif" font-size="36" font-weight="bold" '
    'fill="#ffffff" text-anchor="middle">IA APPREND</text>'
    '<text x="240" y="122" font-family="sans-serif" font-size="30" font-weight="bold" '
    'fill="#ffb03a" text-anchor="middle">\u00c0 JOUER \U0001F916</text>'
    '<text x="240" y="158" font-family="sans-serif" font-size="14" fill="#c9d4ff" '
    'text-anchor="middle">Des robots tr\u00e8s cons au d\u00e9part qui deviennent des champions</text>'
    '<text x="240" y="178" font-family="sans-serif" font-size="13" fill="#8f9bd0" '
    'text-anchor="middle">obstacles immobiles \u2022 les robots courent, reculent et sautent tout seuls</text>'
    '<text x="240" y="330" font-family="sans-serif" font-size="13" fill="#8f9bd0" '
    'text-anchor="middle">Astuce : Maj + drapeau vert = mode turbo (\u00e9volution 5\u00d7 plus rapide)</text>'
    '<text x="240" y="255" font-family="sans-serif" font-size="13" font-weight="bold" '
    'fill="#ffe08a" text-anchor="middle">\u25b6 Appuie d&apos;abord sur le drapeau vert !</text>')

JEU_BG = svg(480, 360,
    '<defs><linearGradient id="g2" x1="0" y1="0" x2="0" y2="1">'
    '<stop offset="0" stop-color="#7ec8ff"/><stop offset="1" stop-color="#d9f2ff"/></linearGradient>'
    '<linearGradient id="g3" x1="0" y1="0" x2="0" y2="1">'
    '<stop offset="0" stop-color="#8ede6a"/><stop offset="1" stop-color="#5aa832"/></linearGradient></defs>'
    '<rect width="480" height="360" fill="url(#g2)"/>'
    '<circle cx="420" cy="52" r="24" fill="#ffe27a"/>'
    '<circle cx="420" cy="52" r="31" fill="#ffe27a" opacity="0.35"/>'
    '<polygon points="-30,262 70,190 170,262" fill="#b7d9a8"/>'
    '<polygon points="110,262 230,170 360,262" fill="#a4cc93"/>'
    '<polygon points="300,262 400,196 500,262" fill="#b7d9a8"/>'
    '<ellipse cx="110" cy="70" rx="34" ry="12" fill="#ffffff" opacity="0.85"/>'
    '<ellipse cx="140" cy="62" rx="24" ry="10" fill="#ffffff" opacity="0.85"/>'
    '<ellipse cx="330" cy="110" rx="28" ry="10" fill="#ffffff" opacity="0.7"/>'
    '<rect y="258" width="480" height="102" fill="url(#g3)"/>'
    '<rect y="258" width="480" height="6" fill="#3f7d22"/>'
    '<line x1="40" y1="300" x2="70" y2="300" stroke="#4f9630" stroke-width="3" stroke-linecap="round"/>'
    '<line x1="180" y1="330" x2="215" y2="330" stroke="#4f9630" stroke-width="3" stroke-linecap="round"/>'
    '<line x1="330" y1="295" x2="365" y2="295" stroke="#4f9630" stroke-width="3" stroke-linecap="round"/>'
    '<line x1="420" y1="340" x2="450" y2="340" stroke="#4f9630" stroke-width="3" stroke-linecap="round"/>')

STATS_BG = svg(480, 360,
    '<defs><linearGradient id="g4" x1="0" y1="0" x2="0" y2="1">'
    '<stop offset="0" stop-color="#182035"/><stop offset="1" stop-color="#232f52"/></linearGradient></defs>'
    '<rect width="480" height="360" fill="url(#g4)"/>'
    '<line x1="30" y1="105" x2="420" y2="105" stroke="#2a3557" stroke-width="1"/>'
    '<line x1="30" y1="145" x2="420" y2="145" stroke="#2a3557" stroke-width="1"/>'
    '<line x1="30" y1="185" x2="420" y2="185" stroke="#2a3557" stroke-width="1"/>'
    '<line x1="30" y1="225" x2="420" y2="225" stroke="#2a3557" stroke-width="1"/>'
    '<line x1="30" y1="265" x2="420" y2="265" stroke="#2a3557" stroke-width="1"/>'
    '<line x1="22" y1="100" x2="22" y2="310" stroke="#55659a" stroke-width="2"/>'
    '<line x1="22" y1="310" x2="425" y2="310" stroke="#55659a" stroke-width="2"/>'
    '<text x="240" y="30" font-family="sans-serif" font-size="24" font-weight="bold" '
    'fill="#ffffff" text-anchor="middle">\U0001F4CA COURBE DE R\u00c9COMPENSE</text>'
    '<text x="240" y="54" font-family="sans-serif" font-size="12" fill="#8f9bd0" '
    'text-anchor="middle">r\u00e9compense de la meilleure IA \u00e0 chaque g\u00e9n\u00e9ration (+1 obstacle, bonus arriv\u00e9e, -p\u00e9nalit\u00e9 si mort)</text>'
    '<text x="30" y="98" font-family="sans-serif" font-size="11" fill="#8f9bd0">r\u00e9compense</text>'
    '<text x="425" y="325" font-family="sans-serif" font-size="11" fill="#8f9bd0" '
    'text-anchor="end">g\u00e9n\u00e9rations \u2192</text>'
    '<text x="240" y="350" font-family="sans-serif" font-size="14" font-weight="bold" fill="#ffe08a" '
    'text-anchor="middle">\u25c0 Clique sur MENU pour revenir</text>')

PLAY_SVG = svg(170, 50,
    '<rect x="4" y="6" width="166" height="46" rx="12" fill="#000000" opacity="0.3"/>'
    '<rect x="2" y="2" width="166" height="46" rx="12" fill="#37c24f" stroke="#1f7d31" stroke-width="3"/>'
    '<rect x="2" y="2" width="166" height="23" rx="12" fill="#ffffff" opacity="0.18"/>'
    '<text x="85" y="34" font-family="sans-serif" font-size="22" font-weight="bold" '
    'fill="#ffffff" text-anchor="middle">\u25b6 JOUER</text>')

STATS_BTN_SVG = svg(170, 50,
    '<rect x="4" y="6" width="166" height="46" rx="12" fill="#000000" opacity="0.3"/>'
    '<rect x="2" y="2" width="166" height="46" rx="12" fill="#3a7bd5" stroke="#25518f" stroke-width="3"/>'
    '<rect x="2" y="2" width="166" height="23" rx="12" fill="#ffffff" opacity="0.18"/>'
    '<text x="85" y="34" font-family="sans-serif" font-size="20" font-weight="bold" '
    'fill="#ffffff" text-anchor="middle">\U0001F4CA STATS</text>')

OPT_SVG = svg(170, 50,
    '<rect x="4" y="6" width="166" height="46" rx="12" fill="#000000" opacity="0.3"/>'
    '<rect x="2" y="2" width="166" height="46" rx="12" fill="#f5a623" stroke="#a86a00" stroke-width="3"/>'
    '<rect x="2" y="2" width="166" height="23" rx="12" fill="#ffffff" opacity="0.18"/>'
    '<text x="85" y="34" font-family="sans-serif" font-size="19" font-weight="bold" '
    'fill="#ffffff" text-anchor="middle">\u2699 OPTIONS</text>')

BACK_SVG = svg(110, 38,
    '<rect x="3" y="5" width="106" height="34" rx="9" fill="#000000" opacity="0.3"/>'
    '<rect x="2" y="2" width="106" height="34" rx="9" fill="#57657a" stroke="#39465a" stroke-width="3"/>'
    '<text x="55" y="26" font-family="sans-serif" font-size="16" font-weight="bold" '
    'fill="#ffffff" text-anchor="middle">\u25c0 MENU</text>')

CLOUD_SVG = svg(90, 40,
    '<ellipse cx="30" cy="26" rx="22" ry="12" fill="#ffffff" opacity="0.9"/>'
    '<ellipse cx="55" cy="20" rx="26" ry="14" fill="#ffffff" opacity="0.9"/>'
    '<ellipse cx="70" cy="28" rx="18" ry="10" fill="#ffffff" opacity="0.9"/>')

PLAT_SVG = svg(100, 18,
    '<rect x="1" y="5" width="98" height="12" rx="4" fill="#8a5a2b" stroke="#5c3a17" stroke-width="2"/>'
    '<rect x="1" y="1" width="98" height="9" rx="4" fill="#6fcf4f" stroke="#3f8d26" stroke-width="2"/>'
    '<line x1="28" y1="16" x2="28" y2="12" stroke="#5c3a17" stroke-width="2"/>'
    '<line x1="52" y1="17" x2="52" y2="12" stroke="#5c3a17" stroke-width="2"/>'
    '<line x1="74" y1="16" x2="74" y2="12" stroke="#5c3a17" stroke-width="2"/>')

BAND_SVG = svg(300, 70,
    '<rect x="6" y="10" width="300" height="64" rx="16" fill="#000000" opacity="0.35"/>'
    '<rect x="3" y="3" width="300" height="64" rx="16" fill="#ffcf3d" stroke="#b8860b" stroke-width="4"/>'
    '<text x="153" y="46" font-family="sans-serif" font-size="26" font-weight="bold" '
    'fill="#7a4d00" text-anchor="middle">\u2b50 NIVEAU SUP\u00c9RIEUR !</text>')

POP_PLUS_SVG = svg(46, 46,
    '<text x="23" y="30" font-family="sans-serif" font-size="30" font-weight="bold" '
    'fill="#7a4d00" stroke="#ffffff" stroke-width="1" text-anchor="middle">+1</text>'
    '<text x="37" y="15" font-family="sans-serif" font-size="15" text-anchor="middle">\u2b50</text>')

POP_CROIX_SVG = svg(36, 36,
    '<circle cx="18" cy="18" r="15" fill="#000000" opacity="0.25"/>'
    '<line x1="10" y1="10" x2="26" y2="26" stroke="#e23b3b" stroke-width="6" stroke-linecap="round"/>'
    '<line x1="26" y1="10" x2="10" y2="26" stroke="#e23b3b" stroke-width="6" stroke-linecap="round"/>')

POP_ARR_SVG = svg(180, 46,
    '<rect x="3" y="5" width="174" height="38" rx="12" fill="#000000" opacity="0.35"/>'
    '<rect x="1" y="1" width="174" height="38" rx="12" fill="#37c24f" stroke="#1f7d31" stroke-width="3"/>'
    '<text x="88" y="28" font-family="sans-serif" font-size="19" font-weight="bold" '
    'fill="#ffffff" text-anchor="middle">\U0001f3c1 ARRIV\u00c9E !</text>')

POP_SEL_SVG = svg(200, 46,
    '<rect x="3" y="5" width="194" height="38" rx="12" fill="#000000" opacity="0.35"/>'
    '<rect x="1" y="1" width="194" height="38" rx="12" fill="#8a4fd8" stroke="#5b2f9e" stroke-width="3"/>'
    '<text x="97" y="28" font-family="sans-serif" font-size="18" font-weight="bold" '
    'fill="#ffffff" text-anchor="middle">\U0001f9ec S\u00c9LECTION -50%</text>')

ROCHER_SVG = svg(24, 60,
    '<ellipse cx="12" cy="40" rx="10" ry="17" fill="#9aa3ad" stroke="#5b6470" stroke-width="2"/>'
    '<ellipse cx="8" cy="33" rx="3.5" ry="4" fill="#c3cbd4" opacity="0.8"/>'
    '<ellipse cx="15" cy="46" rx="4" ry="3" fill="#7d8791" opacity="0.7"/>'
    '<ellipse cx="12" cy="55" rx="10" ry="4" fill="#6b7480"/>')

BUISSON_SVG = svg(24, 60,
    '<ellipse cx="12" cy="48" rx="11" ry="11" fill="#3f9d3a" stroke="#256b22" stroke-width="2"/>'
    '<ellipse cx="5" cy="51" rx="6" ry="7" fill="#4fb348" stroke="#256b22" stroke-width="2"/>'
    '<ellipse cx="19" cy="51" rx="6" ry="7" fill="#4fb348" stroke="#256b22" stroke-width="2"/>'
    '<circle cx="9" cy="46" r="1.8" fill="#e34b4b"/>'
    '<circle cx="15" cy="52" r="1.8" fill="#e34b4b"/>'
    '<circle cx="12" cy="42" r="1.8" fill="#e34b4b"/>')

POINT_SVG = svg(10, 10,
    '<circle cx="5" cy="5" r="3.6" fill="#ffb03a" stroke="#a85e00" stroke-width="1.6"/>')

def asset(svg):
    data = svg.encode("utf-8")
    md5 = hashlib.md5(data).hexdigest()
    return md5, md5 + ".svg", data

md_bg, f_bg, d_bg = asset(MENU_BG)
md_jeu, f_jeu, d_jeu = asset(JEU_BG)
md_stats, f_stats, d_stats = asset(STATS_BG)
md_ia, f_ia, d_ia = asset(IA_SVG)
md_ob, f_ob, d_ob = asset(OBS_SVG)
md_play, f_play, d_play = asset(PLAY_SVG)
md_statbtn, f_statbtn, d_statbtn = asset(STATS_BTN_SVG)
md_back, f_back, d_back = asset(BACK_SVG)
md_opt, f_opt, d_opt = asset(OPT_SVG)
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

ALL_ASSETS = [(f_bg, d_bg), (f_jeu, d_jeu), (f_stats, d_stats), (f_ia, d_ia),
              (f_ob, d_ob), (f_play, d_play), (f_statbtn, d_statbtn),
              (f_back, d_back), (f_opt, d_opt), (f_cloud, d_cloud),
              (f_band, d_band), (f_plat, d_plat), (f_pp, d_pp), (f_pc, d_pc),
              (f_pa, d_pa), (f_ps, d_ps), (f_ro, d_ro), (f_bu, d_bu),
              (f_pt, d_pt)]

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
    "costumes": [costume("IA", f_ia, 13, 13)], "sounds": [], "volume": 100,
    "layerOrder": 4, "visible": False, "x": -300, "y": 200, "size": 100,
    "direction": 90, "draggable": False, "rotationStyle": "don't rotate",
}

obs = {
    "isStage": False, "name": "Obstacle",
    "variables": vars_dict(OBS), "lists": {}, "broadcasts": BROADCASTS,
    "blocks": OBS.blocks, "comments": {}, "currentCostume": 0,
    "costumes": [costume("cactus", f_ob, 12, 30),
                 costume("rocher", f_ro, 12, 30),
                 costume("buisson", f_bu, 12, 30)], "sounds": [], "volume": 100,
    "layerOrder": 3, "visible": False, "x": 300, "y": -50, "size": 100,
    "direction": 90, "draggable": False, "rotationStyle": "don't rotate",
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
MON_POS = {"niveau": (-238, 130), G: (-238, 102), "record": (-238, 74),
           "vivants": (-238, 46), "vitesse": (-238, 18), "apprentissage": (-238, -10),
           GENE: (-238, -38), GENEB: (-238, -122),
           "population": (-238, -66), "mutation": (-238, -94),
           "intervalle": (-238, -122)}
for vname in ["niveau", G, "record", "vivants", "vitesse", "apprentissage", GENE, GENEB,
              "population", "mutation", "intervalle"]:
    mx, my = MON_POS[vname]
    monitors.append({"id": vid(vname), "mode": "default", "opcode": "data_variable",
                     "params": {"VARIABLE": vname}, "sprite": None, "value": 0,
                     "width": 0, "height": 0, "x": mx, "y": my, "visible": False,
                     "sliderMin": 0, "sliderMax": 100, "isDiscrete": True})
STATS_POS = [(G, -238, 118), ("record", -130, 118), (GENE, -5, 118), (GENEB, 110, 118),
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
    "layerOrder": 7, "visible": False, "x": 0, "y": -125, "size": 100,
    "direction": 90, "draggable": False, "rotationStyle": "don't rotate",
}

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
    "costumes": [costume("Banniere", f_band, 150, 35)], "sounds": [], "volume": 100,
    "layerOrder": 9, "visible": False, "x": 0, "y": 60, "size": 100,
    "direction": 90, "draggable": False, "rotationStyle": "don't rotate",
}

pop = {
    "isStage": False, "name": "Pop",
    "variables": {}, "lists": {}, "broadcasts": BROADCASTS,
    "blocks": POP.blocks, "comments": {}, "currentCostume": 0,
    "costumes": [costume("plus", f_pp, 23, 23),
                 costume("croix", f_pc, 18, 18),
                 costume("arrivee", f_pa, 90, 23),
                 costume("selection", f_ps, 100, 23)], "sounds": [], "volume": 100,
    "layerOrder": 10, "visible": False, "x": 0, "y": 40, "size": 100,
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
    "targets": [stage, nuage, plat, obs, ia, btn_play, btn_stats, btn_opt,
                btn_back, annonce, pop, point],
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
