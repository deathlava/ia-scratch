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
         "selection": "bc_selection", "piecesPretes": "bc_piecespretes",
         "majGraph": "bc_majgraph", "effacePoints": "bc_effacepoints"}
BC_NAME = {"tue": "tue", "demarrer": "d\u00e9marrer",
           "lancerJeu": "lancerJeu", "voirStats": "voirStats",
           "retourMenu": "retourMenu", "options": "options",
           "niveauUp": "niveauSup\u00e9rieur", "nouveauNiveau": "nouveau niveau",
           "bravo": "bravo +1", "oups": "oups", "arrivee": "arriv\u00e9e +20",
           "selection": "s\u00e9lection", "piecesPretes": "pi\u00e8ces pr\u00eates",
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
          "cameraX", "leaderX", "nbTotal", "yObstacle", "temps",
          "g\u00e8ne du meilleur", "g\u00e8ne recul", "g\u00e8ne marche"]:
    STAGE.addvar(n)
for n in ["genes", "genesB", "genesC", "fitness", "slotX", "slotVivant", "platX", "platY",
          "lvlType", "lvlD", "lvlHaut", "lvlTaille", "histo",
          "survivants saut", "survivants recul", "survivants marche",
          "piecesX", "piecesY"]:
    STAGE.addlist(n)
for n in ["platIdx", "hauteurPlat"]:
    STAGE.addvar(n)
for n in ["vy", "monGene", "monGene2", "monGeneC", "monIndex", "mesPoints", "auSol", "maTaille",
          "ptsTmp", "obDist", "recul", "precPts", "surPlat", "monX",
          "bonusPts", "pieceRecu", "platRecu"]:
    IA.addvar(n)
PIECE = Target("Piece")
for n in ["pX", "pY", "pLoc", "pClone"]:
    PIECE.addvar(n)
for n in ["monSlot", "monY", "monX"]:
    PLAT.addvar(n)
for n in ["estClone", "nuageV"]:
    NUAGE.addvar(n)
for n in ["monSlot", "iLoc", "jLoc", "maGen", "typeTmp",
          "tailleTmp", "nbEv", "monType", "monX", "xPrev", "pousse", "hautTmp"]:
    OBS.addvar(n)
for n in ["estClone"]:
    POINT.addvar(n)

G = "g\u00e9n\u00e9ration"
GENE = "g\u00e8ne du meilleur"
GENEB = "g\u00e8ne recul"
GENEC = "g\u00e8ne marche"
SURVG = "survivants saut"
SURVB = "survivants recul"
SURVC = "survivants marche"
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
MON_STATS = [G, "record", GENE, GENEB, GENEC, "population", "mutation", "vitesse", "intervalle",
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
    ("set", GENEC, 30),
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
        ("if", ("cmp", ">", V("cameraX"), 4200),
            ("set", "cameraX", 4200)),
        ("if", ("cmp", "=", V("d\u00e9marr\u00e9"), 1),
            ("set", "temps", ("op", "-", 60, ("timer",))),
            ("if", ("cmp", "<", V("temps"), 0),
                ("set", "temps", 0)))))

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
    ("set", GENEC, 30),
    ("deleteall", SURVG),
    ("deleteall", SURVB),
    ("deleteall", SURVC),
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
        ("if", ("cmp", "=", V("bestFit"), 0),
            ("deleteall", SURVC)),
        ("deleteall", "genes"),
        ("deleteall", "genesB"),
        ("deleteall", "genesC"),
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
                [("set", "geneTmp", ("rand", -100, 100))]),
            ("if", ("cmp", "<", V("geneTmp"), -100),
                ("set", "geneTmp", -100)),
            ("if", ("cmp", ">", V("geneTmp"), 100),
                ("set", "geneTmp", 100)),
            ("addlist", "genesC", V("geneTmp")),
            ("addlist", "fitness", 0),
            ("cloneof", "IA")),
        ("resettimer",),
        ("waituntil", ("or",
            ("cmp", "=", V("vivants"), 0),
            ("cmp", ">", ("timer",), 60))),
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
        ("set", "i", 1),
        ("repeat", V("population"),
            ("if", ("cmp", ">", ("item", "fitness", V("i")), -1),
                ("addlist", SURVG, ("item", "genes", V("i"))),
                ("addlist", SURVB, ("item", "genesB", V("i"))),
                ("addlist", SURVC, ("item", "genesC", V("i")))),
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
        ("set", GENEC, ("item", "genesC", V("bestI"))),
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
            ("cmp", "<", V("recul"), 40)),
            ("change", "monX", ("op", "*", ("op", "/", V("vitesse"), 3), -1)),
            ("change", "recul", 1)))

clonehat(IA, 60, 20,
    ("set", "monIndex", V("indexClones")),
    ("set", "monGene", ("item", "genes", V("monIndex"))),
    ("set", "monGene2", ("item", "genesB", V("monIndex"))),
    ("set", "monGeneC", ("item", "genesC", V("monIndex"))),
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
            atterri_plat(4), atterri_plat(5), atterri_plat(6),
            atterri_plat(7), atterri_plat(8), atterri_plat(9), atterri_plat(10)),
        ("set", "surPlat", 0),
        quitte_plat(1), quitte_plat(2), quitte_plat(3),
        quitte_plat(4), quitte_plat(5), quitte_plat(6),
        quitte_plat(7), quitte_plat(8), quitte_plat(9), quitte_plat(10),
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
            ("change", "bonusPts", 2)),
        ("if", ("cmp", "=", V("auSol"), 1),
            ("set", "obDist", 9999),
            scan_devant(1), scan_devant(2), scan_devant(3),
            scan_devant(4), scan_devant(5), scan_devant(6),
            scan_devant(7), scan_devant(8), scan_devant(9), scan_devant(10),
            scan_devant(11), scan_devant(12), scan_devant(13), scan_devant(14),
            ("ifelse", ("cmp", ">", ("rand", 1, 100), V("apprentissage")),
                [("if", ("cmp", "=", ("rand", 1, 4), 1),
                    ("change", "monX", ("op", "*", ("op", "/", V("vitesse"), 9), -1))),
                 ("if", ("cmp", ">", ("rand", 1, 4), 2),
                    ("change", "monX", ("op", "/", V("vitesse"), 9))),
                 ("if", ("cmp", "<", ("rand", 1, 100), 8),
                    ("set", "vy", V(FORCE)),
                    ("set", "auSol", 0))],
                [*decision_bot()])),
        ("if", ("cmp", "=", V("auSol"), 0),
            ("change", "monX", ("op", "/", V("vitesse"), 3))),
        ("if", ("cmp", "<", V("monX"), -235),
            ("set", "monX", -235)),
        ("if", ("cmp", ">", V("monX"), V("leaderX")),
            ("set", "leaderX", V("monX"))),
        ("setx", ("op", "-", V("monX"), V("cameraX"))),
        ("ifelse", ("cmp", ">", V("vy"), 0),
            [("setsize", 112)],
            [("ifelse", ("cmp", "<", V("vy"), 0),
                [("setsize", 90)],
                [("setsize", 100)])]),
        ("set", "ptsTmp", 0),
        compte_slot(1), compte_slot(2), compte_slot(3),
        compte_slot(4), compte_slot(5), compte_slot(6),
        compte_slot(7), compte_slot(8), compte_slot(9), compte_slot(10),
        compte_slot(11), compte_slot(12), compte_slot(13), compte_slot(14),
        ("set", "mesPoints", ("op", "+", V("ptsTmp"), V("bonusPts"))),
        ("if", ("cmp", ">", V("mesPoints"), V("precPts")),
            ("broadcast", "bravo")),
        ("set", "precPts", V("mesPoints")),
        ("if", ("cmp", ">", V("monX"), 4400),
            ("ifelse", ("cmp", ">", V("mesPoints"), 0),
                [("replace", "fitness", V("monIndex"),
                    ("op", "+", V("mesPoints"), V(BONUS))),
                 ("broadcast", "arrivee")],
                [("replace", "fitness", V("monIndex"), 0),
                 ("broadcast", "oups")]),
            ("change", "vivants", -1),
            ("hide",),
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
for BTN, action in ((BTN_PLAY, "lancerJeu"), (BTN_STATS, "voirStats"),
                    (BTN_OPT, "options")):
    flaghat(BTN, 60, 20,
        ("if", ("cmp", "=", V("d\u00e9marr\u00e9"), 0), ("show",)),
        ("if", ("cmp", "=", V("d\u00e9marr\u00e9"), 1), ("hide",)))
    backdrophat(BTN, "Menu", 60, 100, ("show",))
    backdrophat(BTN, "Jeu", 60, 180, ("hide",))
    backdrophat(BTN, "Stats", 60, 260, ("hide",))
    clickedhat(BTN, 60, 340, ("broadcast", action))
    flaghat(BTN, 60, 420,
        ("forever", ("ifelse", ("touching", "_mouse_"),
            [("setsize", 108)],
            [("setsize", 100)])))

flaghat(BTN_BACK, 60, 20,
    ("if", ("cmp", "=", V("d\u00e9marr\u00e9"), 0), ("hide",)),
    ("if", ("cmp", "=", V("d\u00e9marr\u00e9"), 1), ("show",)))
backdrophat(BTN_BACK, "Menu", 60, 100, ("hide",))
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
    ("repeat", 14,
        ("addlist", "slotX", 9999),
        ("addlist", "slotVivant", 0)))

def cherche_slot():
    return (
        ("set", "jLoc", 1),
        ("set", "slotIdx", 0),
        ("repeatuntil", ("or",
            ("cmp", ">", V("slotIdx"), 0),
            ("cmp", ">", V("jLoc"), 14)),
            ("ifelse", ("and",
                ("cmp", "<", V("jLoc"), 15),
                ("cmp", "=", ("item", "slotVivant", V("jLoc")), 0)),
                [("set", "slotIdx", V("jLoc"))],
                [("change", "jLoc", 1)])))

def cherche_plat():
    return (
        ("set", "jLoc2", 1),
        ("set", "platIdx", 0),
        ("repeatuntil", ("or",
            ("cmp", ">", V("platIdx"), 0),
            ("cmp", ">", V("jLoc2"), 10)),
            ("ifelse", ("and",
                ("cmp", "<", V("jLoc2"), 11),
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
                ("rand", -130, 170)))),
        ("if", ("cmp", "<", V("xSpawn"), ("op", "+", V("xPrev"), 70)),
            ("set", "xSpawn", ("op", "+", V("xPrev"), 70))),
        ("if", ("cmp", ">", V("xSpawn"), 4350),
            ("set", "xSpawn", 4350)),
        ("set", "xPrev", V("xSpawn")),
        ("set", "typeTmp", ("rand", 1, 6)),
        ("set", "tailleTmp", ("op", "+", V(TOBS), ("rand", -20, 20))),
        ("if", ("cmp", ">", V("tailleTmp"), 135),
            ("set", "tailleTmp", 135)),
        ("if", ("cmp", "<", V("tailleTmp"), 70),
            ("set", "tailleTmp", 70)),
        ("if", ("cmp", "=", V("typeTmp"), 5),
            ("set", "tailleTmp", 240)),
        ("ifelse", ("cmp", "=", V("typeTmp"), 4),
            [("set", "hautTmp", ("rand", -52, 5))],
            [("set", "hautTmp", -1000)]),
        ("addlist", "lvlType", V("typeTmp")),
        ("addlist", "lvlD", V("xSpawn")),
        ("addlist", "lvlHaut", V("hautTmp")),
        ("addlist", "lvlTaille", V("tailleTmp")),
        ("if", ("cmp", "=", V("typeTmp"), 5),
            ("addlist", "lvlType", 4),
            ("addlist", "lvlD", ("op", "-", V("xSpawn"), 90)),
            ("addlist", "lvlHaut", 30),
            ("addlist", "lvlTaille", V(TOBS)),
            ("addlist", "lvlType", 4),
            ("addlist", "lvlD", ("op", "+", V("xSpawn"), 70)),
            ("addlist", "lvlHaut", 40),
            ("addlist", "lvlTaille", V(TOBS)),
            ("set", "xPrev", ("op", "+", V("xSpawn"), 70))),
        ("if", ("cmp", "=", V("typeTmp"), 4),
            ("ifelse", ("cmp", "<", ("rand", 1, 100), 40),
                [("addlist", "lvlType", 6),
                 ("addlist", "lvlD", V("xSpawn")),
                 ("addlist", "lvlHaut", ("op", "+", V("hautTmp"), 20)),
                 ("addlist", "lvlTaille", V(TOBS))],
                [("if", ("cmp", "<", ("rand", 1, 100), 40),
                    ("addlist", "piecesX", V("xSpawn")),
                    ("addlist", "piecesY", ("op", "+", V("hautTmp"), 20)))])),
        ("if", ("and",
            ("cmp", "<", V("typeTmp"), 4),
            ("cmp", "<", ("rand", 1, 100), 25)),
            ("addlist", "piecesX", ("op", "+", V("xSpawn"), 80)),
            ("addlist", "piecesY", -42)))

bcasthat(OBS, "nouveauNiveau", 60, 20,
    ("set", "maGen", V(G)),
    ("deleteall", "lvlType"),
    ("deleteall", "lvlD"),
    ("deleteall", "lvlHaut"),
    ("deleteall", "lvlTaille"),
    ("deleteall", "piecesX"),
    ("deleteall", "piecesY"),
    ("set", "nbEv", 2),
    ("change", "nbEv", ("op", "*", V("niveau"), 2)),
    ("if", ("cmp", ">", V("nbEv"), 14),
        ("set", "nbEv", 14)),
    ("set", "xPrev", -1000),
    ("set", "iLoc", 0),
    ("repeatuntil", ("cmp", ">", V("iLoc"), V("nbEv")),
        ("change", "iLoc", 1),
        ("if", ("not", ("cmp", ">", V("iLoc"), V("nbEv"))),
            *etape_niveau())),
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
            ("if", ("or",
                ("cmp", "<", ("item", "lvlType", V("iLoc")), 4),
                ("cmp", "=", ("item", "lvlType", V("iLoc")), 6)),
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
         ("show",),
         ("replace", "slotX", V("monSlot"), V("monX")),
         ("forever",
             ("setx", ("op", "-", V("monX"), V("cameraX"))),
             ("ifelse", ("cmp", "<", ("op", "-", V("monX"), V("cameraX")), -280),
                 [("hide",)],
                 [("show",)]),
             ("if", ("cmp", "<", V("pousse"), 100),
                 ("change", "pousse", 25)),
             ("if", ("cmp", ">", V("pousse"), 100),
                 ("set", "pousse", 100)),
             ("setsize", ("op", "/",
                 ("op", "*", V("maTaille"), V("pousse")), 100)))],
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

# ---- Plateforme : iles flottantes (6 slots max)
# chaque plateforme publie sa position reelle dans platX/platY a chaque image :
# les IA y atterrissent dessus ; le parcours (sprite Obstacle) decide quand et
# a quelle hauteur les creer
flaghat(PLAT, 60, 20,
    ("hide",),
    ("deleteall", "platX"),
    ("deleteall", "platY"),
    ("repeat", 10,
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
    '<polygon points="6,5 8,0.5 10,4.5" fill="#e63946" stroke="#7a1020" stroke-width="1"/>'
    '<polygon points="16,4.5 18,0.5 20,5" fill="#e63946" stroke="#7a1020" stroke-width="1"/>'
    '<circle cx="13" cy="13.5" r="11" fill="#f5efe6" stroke="#1a070b" stroke-width="2"/>'
    '<circle cx="9" cy="11.5" r="3.2" fill="#ff2e2e"/><circle cx="17" cy="11.5" r="3.2" fill="#ff2e2e"/>'
    '<circle cx="9.5" cy="12" r="1.5" fill="#1a070b"/><circle cx="17.5" cy="12" r="1.5" fill="#1a070b"/>'
    '<path d="M 8 17 Q 13 22 18 17" stroke="#1a070b" stroke-width="1.8" fill="none" stroke-linecap="round"/>'
    '<line x1="10" y1="17.5" x2="10" y2="19.8" stroke="#1a070b" stroke-width="1.2"/>'
    '<line x1="13" y1="18.5" x2="13" y2="20.5" stroke="#1a070b" stroke-width="1.2"/>'
    '<line x1="16" y1="17.5" x2="16" y2="19.8" stroke="#1a070b" stroke-width="1.2"/>'
    '<ellipse cx="6.5" cy="7" rx="2.2" ry="1.2" fill="#ffffff" opacity="0.85"/>')

OBS_SVG = svg(24, 60,
    '<polygon points="4,58 7,4 12,1 17,5 20,58" fill="#3a1118" stroke="#1a070b" stroke-width="2"/>'
    '<polygon points="7,4 12,1 17,5 12,8" fill="#571b26" stroke="#1a070b" stroke-width="1"/>'
    '<polyline points="9,14 12,18 10,24 13,30" stroke="#ff4d4d" stroke-width="1.6" fill="none" stroke-linecap="round"/>'
    '<polyline points="15,20 13,26 16,34 14,42" stroke="#ff4d4d" stroke-width="1.4" fill="none" stroke-linecap="round"/>'
    '<polygon points="-5,26 4,22 4,30" fill="#3a1118" stroke="#1a070b" stroke-width="1.5"/>'
    '<polygon points="24,16 20,13 20,20" fill="#3a1118" stroke="#1a070b" stroke-width="1.5"/>'
    '<ellipse cx="12" cy="58" rx="11" ry="2.5" fill="#ff4d4d" opacity="0.3"/>')

MENU_BG = svg(480, 360,
    '<defs><linearGradient id="g1" x1="0" y1="0" x2="0" y2="1">'
    '<stop offset="0" stop-color="#1a0508"/><stop offset="0.55" stop-color="#4a0d18"/>'
    '<stop offset="1" stop-color="#7a1626"/></linearGradient></defs>'
    '<rect width="480" height="360" fill="url(#g1)"/>'
    '<circle cx="80" cy="70" r="34" fill="#ff3b3b" opacity="0.25"/>'
    '<circle cx="80" cy="70" r="24" fill="#ff5540"/>'
    '<circle cx="72" cy="62" r="20" fill="#7a1626"/>'
    '<polygon points="360,58 364.7,72 379,72 367.5,80.8 372,95 360,86.2 348,95 352.5,80.8 341,72 355.3,72" '
    'fill="#f4c430" stroke="#a8821a" stroke-width="1"/>'
    '<circle cx="60" cy="150" r="1.6" fill="#ffb3b3"/><circle cx="130" cy="120" r="1.2" fill="#ffb3b3"/>'
    '<circle cx="220" cy="95" r="1.8" fill="#ffb3b3"/><circle cx="320" cy="140" r="1.2" fill="#ffb3b3"/>'
    '<circle cx="150" cy="200" r="1.4" fill="#ffb3b3"/><circle cx="420" cy="180" r="1.6" fill="#ffb3b3"/>'
    '<rect x="20" y="200" width="40" height="100" fill="#120309"/>'
    '<rect x="380" y="190" width="55" height="110" fill="#120309"/>'
    '<rect x="440" y="215" width="40" height="85" fill="#16040a"/>'
    '<rect x="150" y="130" width="180" height="170" fill="#1d060c" stroke="#0d0205" stroke-width="2"/>'
    '<polygon points="150,130 240,70 330,130" fill="#240811" stroke="#0d0205" stroke-width="2"/>'
    '<rect x="228" y="86" width="24" height="50" fill="#240811" stroke="#0d0205" stroke-width="2"/>'
    '<rect x="165" y="150" width="14" height="18" fill="#f4c430" opacity="0.9"/>'
    '<rect x="200" y="150" width="14" height="18" fill="#f4c430" opacity="0.75"/>'
    '<rect x="266" y="150" width="14" height="18" fill="#f4c430" opacity="0.85"/>'
    '<rect x="300" y="150" width="14" height="18" fill="#f4c430" opacity="0.6"/>'
    '<rect x="165" y="195" width="14" height="18" fill="#f4c430" opacity="0.7"/>'
    '<rect x="300" y="195" width="14" height="18" fill="#f4c430" opacity="0.8"/>'
    '<rect x="232" y="255" width="18" height="45" fill="#0d0205"/>'
    '<text x="240" y="118" font-family="sans-serif" font-size="24" font-weight="bold" fill="#ff4fa3" '
    'opacity="0.55" text-anchor="middle">IA HOTEL</text>'
    '<text x="240" y="116" font-family="sans-serif" font-size="24" font-weight="bold" fill="#ff8fc0" '
    'text-anchor="middle">IA HOTEL</text>'
    '<rect y="296" width="480" height="64" fill="#120309"/>'
    '<text x="243" y="263" font-family="sans-serif" font-size="36" font-weight="bold" '
    'fill="#000000" opacity="0.5" text-anchor="middle">IA APPREND</text>'
    '<text x="240" y="260" font-family="sans-serif" font-size="36" font-weight="bold" '
    'fill="#f5efe6" text-anchor="middle">IA APPREND</text>'
    '<text x="240" y="292" font-family="sans-serif" font-size="26" font-weight="bold" '
    'fill="#f4c430" text-anchor="middle">\u00c0 JOUER \U0001F916</text>'
    '<text x="240" y="326" font-family="sans-serif" font-size="12" fill="#d98a9d" '
    'text-anchor="middle">Des d\u00e9mons tr\u00e8s cons au d\u00e9part qui deviennent des champions</text>'
    '<text x="240" y="346" font-family="sans-serif" font-size="12" fill="#f4c430" '
    'text-anchor="middle">\u25b6 Appuie d&apos;abord sur le drapeau vert \u2022 Maj + drapeau = mode turbo</text>')

JEU_BG = svg(480, 360,
    '<defs><linearGradient id="g2" x1="0" y1="0" x2="0" y2="1">'
    '<stop offset="0" stop-color="#2b0a14"/><stop offset="0.7" stop-color="#5c1220"/>'
    '<stop offset="1" stop-color="#7a1f2b"/></linearGradient>'
    '<linearGradient id="g3" x1="0" y1="0" x2="0" y2="1">'
    '<stop offset="0" stop-color="#33121a"/><stop offset="1" stop-color="#150409"/></linearGradient></defs>'
    '<rect width="480" height="360" fill="url(#g2)"/>'
    '<circle cx="420" cy="52" r="30" fill="#ff5540" opacity="0.3"/>'
    '<circle cx="420" cy="52" r="22" fill="#ff3b3b"/>'
    '<circle cx="413" cy="46" r="18" fill="#5c1220"/>'
    '<polygon points="-30,262 60,185 130,225 190,175 260,262" fill="#1d0810"/>'
    '<polygon points="170,262 260,180 330,230 400,190 500,262" fill="#2b0f18"/>'
    '<rect y="258" width="480" height="102" fill="url(#g3)"/>'
    '<rect y="258" width="480" height="6" fill="#7a1f2b"/>'
    '<line x1="40" y1="300" x2="70" y2="300" stroke="#ff4d4d" stroke-width="2.5" stroke-linecap="round" opacity="0.7"/>'
    '<line x1="180" y1="330" x2="215" y2="330" stroke="#ff4d4d" stroke-width="2.5" stroke-linecap="round" opacity="0.7"/>'
    '<line x1="330" y1="295" x2="365" y2="295" stroke="#ff4d4d" stroke-width="2.5" stroke-linecap="round" opacity="0.7"/>'
    '<line x1="420" y1="340" x2="450" y2="340" stroke="#ff4d4d" stroke-width="2.5" stroke-linecap="round" opacity="0.7"/>'
    '<line x1="100" y1="315" x2="120" y2="315" stroke="#ff2e2e" stroke-width="2" stroke-linecap="round" opacity="0.5"/>'
    '<line x1="260" y1="350" x2="285" y2="350" stroke="#ff2e2e" stroke-width="2" stroke-linecap="round" opacity="0.5"/>')

STATS_BG = svg(480, 360,
    '<defs><linearGradient id="g4" x1="0" y1="0" x2="0" y2="1">'
    '<stop offset="0" stop-color="#180409"/><stop offset="1" stop-color="#33121a"/></linearGradient></defs>'
    '<rect width="480" height="360" fill="url(#g4)"/>'
    '<line x1="30" y1="105" x2="420" y2="105" stroke="#3d1a26" stroke-width="1"/>'
    '<line x1="30" y1="145" x2="420" y2="145" stroke="#3d1a26" stroke-width="1"/>'
    '<line x1="30" y1="185" x2="420" y2="185" stroke="#3d1a26" stroke-width="1"/>'
    '<line x1="30" y1="225" x2="420" y2="225" stroke="#3d1a26" stroke-width="1"/>'
    '<line x1="30" y1="265" x2="420" y2="265" stroke="#3d1a26" stroke-width="1"/>'
    '<line x1="22" y1="100" x2="22" y2="310" stroke="#8a3a4a" stroke-width="2"/>'
    '<line x1="22" y1="310" x2="425" y2="310" stroke="#8a3a4a" stroke-width="2"/>'
    '<text x="240" y="30" font-family="sans-serif" font-size="24" font-weight="bold" '
    'fill="#f5efe6" text-anchor="middle">\U0001F4CA COURBE DE R\u00c9COMPENSE</text>'
    '<text x="240" y="54" font-family="sans-serif" font-size="12" fill="#d98a9d" '
    'text-anchor="middle">r\u00e9compense de la meilleure IA \u00e0 chaque g\u00e9n\u00e9ration (+1 obstacle, bonus arriv\u00e9e, -p\u00e9nalit\u00e9 si mort)</text>'
    '<text x="30" y="98" font-family="sans-serif" font-size="11" fill="#d98a9d">r\u00e9compense</text>'
    '<text x="425" y="325" font-family="sans-serif" font-size="11" fill="#d98a9d" '
    'text-anchor="end">g\u00e9n\u00e9rations \u2192</text>'
    '<text x="240" y="350" font-family="sans-serif" font-size="14" font-weight="bold" fill="#f4c430" '
    'text-anchor="middle">\u25c0 Clique sur MENU pour revenir</text>')

PLAY_SVG = svg(170, 50,
    '<rect x="4" y="6" width="166" height="46" rx="12" fill="#000000" opacity="0.4"/>'
    '<rect x="2" y="2" width="166" height="46" rx="12" fill="#e63946" stroke="#7a1020" stroke-width="3"/>'
    '<rect x="2" y="2" width="166" height="23" rx="12" fill="#ffffff" opacity="0.16"/>'
    '<text x="85" y="34" font-family="sans-serif" font-size="22" font-weight="bold" '
    'fill="#f5efe6" text-anchor="middle">\u25b6 JOUER</text>')

STATS_BTN_SVG = svg(170, 50,
    '<rect x="4" y="6" width="166" height="46" rx="12" fill="#000000" opacity="0.4"/>'
    '<rect x="2" y="2" width="166" height="46" rx="12" fill="#8a4fd8" stroke="#4a1f80" stroke-width="3"/>'
    '<rect x="2" y="2" width="166" height="23" rx="12" fill="#ffffff" opacity="0.16"/>'
    '<text x="85" y="34" font-family="sans-serif" font-size="20" font-weight="bold" '
    'fill="#f5efe6" text-anchor="middle">\U0001F4CA STATS</text>')

OPT_SVG = svg(170, 50,
    '<rect x="4" y="6" width="166" height="46" rx="12" fill="#000000" opacity="0.4"/>'
    '<rect x="2" y="2" width="166" height="46" rx="12" fill="#f4c430" stroke="#a8821a" stroke-width="3"/>'
    '<rect x="2" y="2" width="166" height="23" rx="12" fill="#ffffff" opacity="0.25"/>'
    '<text x="85" y="34" font-family="sans-serif" font-size="19" font-weight="bold" '
    'fill="#4a3608" text-anchor="middle">\u2699 OPTIONS</text>')

BACK_SVG = svg(110, 38,
    '<rect x="3" y="5" width="106" height="34" rx="9" fill="#000000" opacity="0.4"/>'
    '<rect x="2" y="2" width="106" height="34" rx="9" fill="#3a2a30" stroke="#1a070b" stroke-width="3"/>'
    '<text x="55" y="26" font-family="sans-serif" font-size="16" font-weight="bold" '
    'fill="#f5efe6" text-anchor="middle">\u25c0 MENU</text>')

CLOUD_SVG = svg(90, 40,
    '<ellipse cx="30" cy="26" rx="22" ry="12" fill="#4a1420" opacity="0.85"/>'
    '<ellipse cx="55" cy="20" rx="26" ry="14" fill="#57121f" opacity="0.85"/>'
    '<ellipse cx="70" cy="28" rx="18" ry="10" fill="#4a1420" opacity="0.85"/>')

PLAT_SVG = svg(100, 18,
    '<rect x="1" y="5" width="98" height="12" rx="4" fill="#1d0810" stroke="#0d0205" stroke-width="2"/>'
    '<rect x="1" y="1" width="98" height="9" rx="4" fill="#7a1f2b" stroke="#4a0d18" stroke-width="2"/>'
    '<line x1="28" y1="16" x2="28" y2="12" stroke="#ff4d4d" stroke-width="2" opacity="0.6"/>'
    '<line x1="52" y1="17" x2="52" y2="12" stroke="#ff4d4d" stroke-width="2" opacity="0.6"/>'
    '<line x1="74" y1="16" x2="74" y2="12" stroke="#ff4d4d" stroke-width="2" opacity="0.6"/>'
    '<circle cx="20" cy="5.5" r="1.2" fill="#f4c430" opacity="0.8"/>'
    '<circle cx="62" cy="5" r="1.2" fill="#f4c430" opacity="0.8"/>'
    '<circle cx="88" cy="6" r="1.2" fill="#f4c430" opacity="0.8"/>')

BAND_SVG = svg(300, 70,
    '<rect x="6" y="10" width="300" height="64" rx="16" fill="#000000" opacity="0.45"/>'
    '<rect x="3" y="3" width="300" height="64" rx="16" fill="#a4133c" stroke="#5c0714" stroke-width="4"/>'
    '<text x="153" y="46" font-family="sans-serif" font-size="26" font-weight="bold" '
    'fill="#f4c430" text-anchor="middle">\u2b50 NIVEAU SUP\u00c9RIEUR !</text>')

POP_PLUS_SVG = svg(46, 46,
    '<text x="23" y="30" font-family="sans-serif" font-size="30" font-weight="bold" '
    'fill="#f4c430" stroke="#4a3608" stroke-width="1" text-anchor="middle">+1</text>'
    '<text x="37" y="15" font-family="sans-serif" font-size="15" text-anchor="middle">\u2b50</text>')

POP_CROIX_SVG = svg(36, 36,
    '<circle cx="18" cy="18" r="15" fill="#1a070b" opacity="0.5"/>'
    '<line x1="10" y1="10" x2="26" y2="26" stroke="#ff2e2e" stroke-width="6" stroke-linecap="round"/>'
    '<line x1="26" y1="10" x2="10" y2="26" stroke="#ff2e2e" stroke-width="6" stroke-linecap="round"/>')

POP_ARR_SVG = svg(180, 46,
    '<rect x="3" y="5" width="174" height="38" rx="12" fill="#000000" opacity="0.45"/>'
    '<rect x="1" y="1" width="174" height="38" rx="12" fill="#e63946" stroke="#7a1020" stroke-width="3"/>'
    '<text x="88" y="28" font-family="sans-serif" font-size="19" font-weight="bold" '
    'fill="#f5efe6" text-anchor="middle">\U0001f3c1 ARRIV\u00c9E !</text>')

POP_SEL_SVG = svg(200, 46,
    '<rect x="3" y="5" width="194" height="38" rx="12" fill="#000000" opacity="0.35"/>'
    '<rect x="1" y="1" width="194" height="38" rx="12" fill="#8a4fd8" stroke="#5b2f9e" stroke-width="3"/>'
    '<text x="97" y="28" font-family="sans-serif" font-size="18" font-weight="bold" '
    'fill="#ffffff" text-anchor="middle">\U0001f9ec S\u00c9LECTION -50%</text>')

ROCHER_SVG = svg(24, 60,
    '<path d="M 3 58 L 3 14 Q 3 2 12 2 Q 21 2 21 14 L 21 58 Z" fill="#8d8d96" stroke="#4a4a52" stroke-width="2"/>'
    '<path d="M 6 12 Q 6 5 12 5" stroke="#c3c3cc" stroke-width="1.5" fill="none"/>'
    '<polygon points="12,22 13.2,25.5 17,25.5 14,27.8 15.1,31.5 12,29.3 8.9,31.5 10,27.8 7,25.5 10.8,25.5" '
    'fill="#5c0f1e" stroke="#2b060e" stroke-width="0.8"/>'
    '<line x1="8" y1="40" x2="16" y2="40" stroke="#6b6b74" stroke-width="1.5"/>'
    '<line x1="9" y1="46" x2="15" y2="46" stroke="#6b6b74" stroke-width="1.5"/>'
    '<ellipse cx="12" cy="58" rx="10" ry="3" fill="#57121f"/>')

BUISSON_SVG = svg(24, 60,
    '<path d="M 12 58 L 11 30 M 12 40 L 5 33 M 12 36 L 19 29 M 11 48 L 4 44 M 13 46 L 20 41" '
    'stroke="#3d2b33" stroke-width="2.5" fill="none" stroke-linecap="round"/>'
    '<ellipse cx="12" cy="50" rx="11" ry="9" fill="#3d2b33" stroke="#241a1f" stroke-width="2"/>'
    '<ellipse cx="5" cy="53" rx="6" ry="6.5" fill="#4a3540" stroke="#241a1f" stroke-width="2"/>'
    '<ellipse cx="19" cy="53" rx="6" ry="6.5" fill="#4a3540" stroke="#241a1f" stroke-width="2"/>'
    '<circle cx="9" cy="48" r="1.8" fill="#e63946"/><circle cx="15" cy="54" r="1.8" fill="#e63946"/>'
    '<circle cx="12" cy="44" r="1.8" fill="#ff2e2e"/><circle cx="19" cy="50" r="1.5" fill="#ff2e2e"/>'
    '<ellipse cx="12" cy="59" rx="10" ry="2.5" fill="#241a1f" opacity="0.6"/>')

MUR_SVG = svg(24, 60,
    '<rect x="1" y="1" width="22" height="58" fill="#3a2f33" stroke="#150c10" stroke-width="2"/>'
    '<line x1="1" y1="12" x2="23" y2="12" stroke="#150c10" stroke-width="1.5"/>'
    '<line x1="1" y1="23" x2="23" y2="23" stroke="#150c10" stroke-width="1.5"/>'
    '<line x1="1" y1="34" x2="23" y2="34" stroke="#150c10" stroke-width="1.5"/>'
    '<line x1="1" y1="45" x2="23" y2="45" stroke="#150c10" stroke-width="1.5"/>'
    '<line x1="12" y1="1" x2="12" y2="12" stroke="#150c10" stroke-width="1.5"/>'
    '<line x1="6" y1="12" x2="6" y2="23" stroke="#150c10" stroke-width="1.5"/>'
    '<line x1="18" y1="12" x2="18" y2="23" stroke="#150c10" stroke-width="1.5"/>'
    '<line x1="12" y1="23" x2="12" y2="34" stroke="#150c10" stroke-width="1.5"/>'
    '<line x1="6" y1="34" x2="6" y2="45" stroke="#150c10" stroke-width="1.5"/>'
    '<line x1="18" y1="34" x2="18" y2="45" stroke="#150c10" stroke-width="1.5"/>'
    '<line x1="12" y1="45" x2="12" y2="58" stroke="#150c10" stroke-width="1.5"/>'
    '<rect x="7" y="25" width="5" height="8" fill="#ff4d4d" opacity="0.55"/>'
    '<rect x="14" y="47" width="5" height="8" fill="#ff4d4d" opacity="0.4"/>'
    '<rect x="3" y="3" width="4" height="7" fill="#571b26" opacity="0.8"/>')

PIQUE_SVG = svg(24, 60,
    '<polygon points="1,58 4.5,36 8,58" fill="#b8b8c4" stroke="#4a4a55" stroke-width="1.5"/>'
    '<polygon points="7,58 12,30 17,58" fill="#d0d0da" stroke="#4a4a55" stroke-width="1.5"/>'
    '<polygon points="16,58 19.5,36 23,58" fill="#b8b8c4" stroke="#4a4a55" stroke-width="1.5"/>'
    '<rect x="1" y="54" width="22" height="5" fill="#3a2f33" stroke="#150c10" stroke-width="1.5"/>'
    '<polygon points="4.5,36 6,42 3,42" fill="#ff4d4d" opacity="0.7"/>'
    '<polygon points="12,30 13.5,38 10.5,38" fill="#ff2e2e" opacity="0.8"/>')

PIECE_SVG = svg(18, 18,
    '<circle cx="9" cy="9" r="8" fill="#f4c430" stroke="#a8821a" stroke-width="2"/>'
    '<circle cx="9" cy="9" r="4.6" fill="#ffe066" stroke="#c9971c" stroke-width="1"/>'
    '<path d="M 6.5 6 Q 9 3.5 11.5 6" stroke="#fff3b0" stroke-width="1.4" fill="none" stroke-linecap="round"/>'
    '<text x="9" y="12.4" font-size="7.5" font-family="Arial" font-weight="bold" '
    'fill="#7a5a00" text-anchor="middle">+</text>')

POINT_SVG = svg(10, 10,
    '<circle cx="5" cy="5" r="3.6" fill="#f4c430" stroke="#a8821a" stroke-width="1.6"/>')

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
md_mu, f_mu, d_mu = asset(MUR_SVG)
md_pi, f_pi, d_pi = asset(PIQUE_SVG)
md_piece, f_piece, d_piece = asset(PIECE_SVG)

ALL_ASSETS = [(f_bg, d_bg), (f_jeu, d_jeu), (f_stats, d_stats), (f_ia, d_ia),
              (f_ob, d_ob), (f_play, d_play), (f_statbtn, d_statbtn),
              (f_back, d_back), (f_opt, d_opt), (f_cloud, d_cloud),
              (f_band, d_band), (f_plat, d_plat), (f_pp, d_pp), (f_pc, d_pc),
              (f_pa, d_pa), (f_ps, d_ps), (f_ro, d_ro), (f_bu, d_bu),
              (f_pt, d_pt), (f_mu, d_mu), (f_pi, d_pi), (f_piece, d_piece)]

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
                 costume("buisson", f_bu, 12, 30),
                 costume("mur", f_mu, 12, 30),
                 costume("pique", f_pi, 12, 30)], "sounds": [], "volume": 100,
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
MON_POS = {"temps": (-238, 158), "niveau": (-238, 130), G: (-238, 102), "record": (-238, 74),
           "vivants": (-238, 46), "vitesse": (-238, 18), "apprentissage": (-238, -10),
           GENE: (-238, -38), GENEB: (-238, -122), GENEC: (-238, -150),
           "population": (-238, -66), "mutation": (-238, -94),
           "intervalle": (-238, -122)}
for vname in ["niveau", G, "record", "vivants", "vitesse", "apprentissage", "temps", GENE, GENEB, GENEC,
              "population", "mutation", "intervalle"]:
    mx, my = MON_POS[vname]
    monitors.append({"id": vid(vname), "mode": "default", "opcode": "data_variable",
                     "params": {"VARIABLE": vname}, "sprite": None, "value": 0,
                     "width": 0, "height": 0, "x": mx, "y": my, "visible": False,
                     "sliderMin": 0, "sliderMax": 100, "isDiscrete": True})
STATS_POS = [(G, -238, 118), ("record", -130, 118), (GENE, -5, 118), (GENEB, 110, 118),
             (GENEC, 210, 118),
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
