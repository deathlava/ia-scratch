#!/usr/bin/env python3
"""Genere un projet Scratch 3 (.sb3) : simulation d'IA genetique qui apprend a sauter
par-dessus des obstacles, dans le style des videos de Code BH.
Menu de reglages (population, mutation, vitesse, intervalle des vagues) + stats."""
import json, hashlib, zipfile, os

# ---------------------------------------------------------------- ids
def vid(name): return "v_" + name
def lid(name): return "l_" + name
BCAST = {"tue": "bc_tue", "passe": "bc_passe", "demarrer": "bc_demarrer",
         "lancerJeu": "bc_lancerjeu", "voirStats": "bc_voirstats",
         "retourMenu": "bc_retourmenu"}
BC_NAME = {"tue": "tue", "passe": "pass\u00e9", "demarrer": "d\u00e9marrer",
           "lancerJeu": "lancerJeu", "voirStats": "voirStats",
           "retourMenu": "retourMenu"}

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
    if tag == "and":
        bid = add_block(t, "operator_and", parent=owner)
        fill_input(t, bid, "OPERAND1", node[1])
        fill_input(t, bid, "OPERAND2", node[2])
        return (bid, True)
    if tag == "or":
        bid = add_block(t, "operator_or", parent=owner)
        fill_input(t, bid, "OPERAND1", node[1])
        fill_input(t, bid, "OPERAND2", node[2])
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
BTN_BACK = Target("BoutonRetour")

for n in ["g\u00e9n\u00e9ration", "record", "vitesse", "vivants", "indexClones",
          "obstaclePresent", "obstacleX", "obXtmp", "obPtmp", "geneTmp", "i", "bestI", "bestFit",
          "population", "mutation", "intervalle", "slotIdx", "d\u00e9marr\u00e9",
          "g\u00e8ne du meilleur"]:
    STAGE.addvar(n)
for n in ["genes", "fitness", "slotX", "slotVivant"]:
    STAGE.addlist(n)
for n in ["vy", "monGene", "monIndex", "mesPoints", "auSol"]:
    IA.addvar(n)
for n in ["compt\u00e9", "monSlot", "iLoc", "jLoc"]:
    OBS.addvar(n)

G = "g\u00e9n\u00e9ration"
GENE = "g\u00e8ne du meilleur"

def clamp(var, lo, hi):
    return (
        ("if", ("cmp", "<", V(var), lo), ("set", var, lo)),
        ("if", ("cmp", ">", V(var), hi), ("set", var, hi)))

# ---- Stage : initialisation puis menu principal (ecran Menu avec boutons)
flaghat(STAGE, 60, 20,
    ("backdrop", "Menu"),
    ("set", G, 0),
    ("set", "record", 0),
    ("set", "vitesse", 6),
    ("set", "population", 20),
    ("set", "mutation", 20),
    ("set", "intervalle", 1.5),
    ("set", GENE, 60),
    ("set", "obstaclePresent", 0),
    ("set", "d\u00e9marr\u00e9", 0))

# ---- Stage : bouton JOUER -> questions (contraintes) puis demarrage du jeu
bcasthat(STAGE, "lancerJeu", 60, 320,
    ("stopother",),
    ("broadcast", "tue"),
    ("set", G, 1),
    ("set", "record", 0),
    ("set", "vitesse", 6),
    ("set", GENE, 60),
    ("ask", "\U0001F916 Population d'IA ? (5 \u00e0 50, vide = 20)"),
    ("if", ("not", ("cmp", "=", ("answer",), "")),
        ("set", "population", ("answer",)),) + clamp("population", 5, 50),
    ("ask", "Mutation \u00b1 ? (2 \u00e0 40, vide = 20)"),
    ("if", ("not", ("cmp", "=", ("answer",), "")),
        ("set", "mutation", ("answer",)),) + clamp("mutation", 2, 40),
    ("ask", "Vitesse de d\u00e9part ? (4 \u00e0 10, vide = 6)"),
    ("if", ("not", ("cmp", "=", ("answer",), "")),
        ("set", "vitesse", ("answer",)),) + clamp("vitesse", 4, 10),
    ("ask", "Intervalle des vagues en secondes ? (1 \u00e0 3, point d\u00e9cimal ex : 1.5, vide = 1.5)"),
    ("if", ("not", ("cmp", "=", ("answer",), "")),
        ("set", "intervalle", ("answer",)),) + clamp("intervalle", 1, 3),
    ("set", "d\u00e9marr\u00e9", 1),
    ("backdrop", "Jeu"),
    ("broadcast", "demarrer"))

# ---- Stage : bouton STATS -> ecran de statistiques
bcasthat(STAGE, "voirStats", 60, 700,
    ("backdrop", "Stats"))

# ---- Stage : bouton MENU -> retour au menu principal (stoppe la partie en cours)
bcasthat(STAGE, "retourMenu", 60, 830,
    ("stopother",),
    ("broadcast", "tue"),
    ("set", "d\u00e9marr\u00e9", 0),
    ("backdrop", "Menu"))

# ---- Stage : boucle des generations (apres le menu)
bcasthat(STAGE, "demarrer", 60, 620,
    ("deleteall", "genes"),
    ("deleteall", "fitness"),
    ("forever",
        ("deleteall", "genes"),
        ("deleteall", "fitness"),
        ("set", "indexClones", 0),
        ("repeat", V("population"),
            ("change", "indexClones", 1),
            ("set", "geneTmp", ("op", "+", V(GENE),
                ("rand", ("op", "*", V("mutation"), -1), V("mutation")))),
            ("if", ("cmp", "<", V("geneTmp"), 15),
                ("set", "geneTmp", 15)),
            ("addlist", "genes", V("geneTmp")),
            ("addlist", "fitness", 0),
            ("cloneof", "IA")),
        ("set", "vivants", V("population")),
        ("resettimer",),
        ("waituntil", ("or",
            ("cmp", "=", V("vivants"), 0),
            ("cmp", ">", ("timer",), 30))),
        ("broadcast", "tue"),
        ("waituntil", ("cmp", "=", V("vivants"), 0)),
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
        ("set", GENE, ("item", "genes", V("bestI"))),
        ("change", G, 1),
        ("change", "vitesse", 0.2)))

# ---- IA : vie d'un clone
# le clone recopie lui-meme indexClones (global) : la boucle de la scene rend la
# main apres chaque iteration, donc la valeur lue est bien celle de sa creation
clonehat(IA, 60, 20,
    ("set", "monIndex", V("indexClones")),
    ("set", "monGene", ("item", "genes", V("monIndex"))),
    ("show",),
    ("goto", ("op", "+", -150, ("rand", 0, 40)), -65),
    ("set", "vy", 0),
    ("set", "mesPoints", 0),
    ("set", "auSol", 1),
    ("forever",
        ("if", ("cmp", "=", V("auSol"), 0),
            ("changey", V("vy")),
            ("change", "vy", -1),
            ("if", ("cmp", "<", ("ypos",), -65),
                ("sety", -65),
                ("set", "vy", 0),
                ("set", "auSol", 1))),
        ("if", ("cmp", "=", V("auSol"), 1),
            ("if", ("and",
                ("cmp", "=", V("obstaclePresent"), 1),
                ("and",
                    ("cmp", "<", ("op", "-", V("obstacleX"), ("xpos",)), V("monGene")),
                    ("cmp", ">", ("op", "-", V("obstacleX"), ("xpos",)), -20))),
                ("set", "vy", 14),
                ("set", "auSol", 0))),
        ("if", ("touching", "Obstacle"),
            ("replace", "fitness", V("monIndex"), V("mesPoints")),
            ("change", "vivants", -1),
            ("hide",),
            ("deleteclone",))))

# ---- IA : fin forcee (timeout de generation)
# garde-fou : les sprites originaux (monIndex = 0) ne touchent a rien
bcasthat(IA, "tue", 460, 20,
    ("if", ("cmp", ">", V("monIndex"), 0),
        ("replace", "fitness", V("monIndex"), V("mesPoints")),
        ("change", "vivants", -1),
        ("deleteclone",)))

# ---- IA : un obstacle passe
bcasthat(IA, "passe", 460, 200,
    ("change", "mesPoints", 1))

# ---- Boutons : visibilite (init au drapeau, puis selon l'ecran) + clic
# les boutons n'apparaissent qu'apres le drapeau vert : ainsi les boucles du jeu
# (obstacles, positions) sont toujours initialisees avant de pouvoir cliquer
for BTN, action in ((BTN_PLAY, "lancerJeu"), (BTN_STATS, "voirStats")):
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

# ---- Obstacle : slots (6 places max) + spawner (vagues continues)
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
        ("addlist", "slotVivant", 0)),
    ("waituntil", ("cmp", "=", V("d\u00e9marr\u00e9"), 1)),
    ("forever",
        ("waituntil", ("cmp", "=", V("d\u00e9marr\u00e9"), 1)),
        ("set", "jLoc", 1),
        ("set", "slotIdx", 0),
        ("repeatuntil", ("or",
            ("cmp", ">", V("slotIdx"), 0),
            ("cmp", ">", V("jLoc"), 6)),
            ("ifelse", ("cmp", "=", ("item", "slotVivant", V("jLoc")), 0),
                [("set", "slotIdx", V("jLoc"))],
                [("change", "jLoc", 1)])),
        ("if", ("cmp", ">", V("slotIdx"), 0),
            ("replace", "slotVivant", V("slotIdx"), 1),
            ("cloneof", "_myself_")),
        ("wait", V("intervalle"))))

# ---- Obstacle : obstacle le plus proche devant les IA (positions reelles, chaque image)
# scan des 6 slots DEROULE (pas de boucle : chaque bloc d'une passe s'execute sans
# rendre la main) puis publication atomique de obstacleX/obstaclePresent : les IA
# lisent toujours un couple coherent et frais (1 image de fraicheur max)
def scan_slot(n):
    return ("if", ("cmp", "=", ("item", "slotVivant", n), 1),
            ("if", ("and",
                ("cmp", ">", ("item", "slotX", n), -200),
                ("cmp", "<", ("item", "slotX", n), V("obXtmp"))),
                ("set", "obXtmp", ("item", "slotX", n)),
                ("set", "obPtmp", 1)))
flaghat(OBS, 60, 480,
    ("forever",
        ("set", "obXtmp", 1000),
        ("set", "obPtmp", 0),
        scan_slot(1), scan_slot(2), scan_slot(3),
        scan_slot(4), scan_slot(5), scan_slot(6),
        ("set", "obstacleX", V("obXtmp")),
        ("set", "obstaclePresent", V("obPtmp"))))

# ---- Obstacle : vie d'un clone
clonehat(OBS, 60, 900,
    ("set", "compt\u00e9", 0),
    ("set", "monSlot", V("slotIdx")),
    ("if", ("cmp", ">", V("monSlot"), 0),
        ("goto", 260, -50),
        ("show",),
        ("repeatuntil", ("cmp", "<", ("xpos",), -260),
            ("changex", ("op", "*", V("vitesse"), -1)),
            ("replace", "slotX", V("monSlot"), ("xpos",)),
            ("if", ("and",
                ("cmp", "=", V("compt\u00e9"), 0),
                ("cmp", "<", ("xpos",), -175)),
                ("set", "compt\u00e9", 1),
                ("broadcast", "passe"))),
    ) + libere_slot(),
    ("deleteclone",))

# ---- Obstacle : fin forcee (timeout de generation)
# garde-fou : l'original (monSlot = 0) ne fait rien
bcasthat(OBS, "tue", 460, 20,
    ("if", ("cmp", ">", V("monSlot"), 0),) + libere_slot() + (("deleteclone",),))

# ---------------------------------------------------------------- assets
BACKDROP = ('<svg xmlns="http://www.w3.org/2000/svg" width="480" height="360" '
            'viewBox="0 0 480 360"><rect width="480" height="360" fill="#bfe8ff"/>'
            '<rect y="260" width="480" height="100" fill="#7ec850"/>'
            '<rect y="256" width="480" height="6" fill="#5ba832"/></svg>')

IA_SVG = ('<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" '
          'viewBox="0 0 24 24"><circle cx="12" cy="12" r="11" fill="#ff7a2f" '
          'stroke="#b34700" stroke-width="2"/><circle cx="8.5" cy="10" r="2" fill="#fff"/>'
          '<circle cx="15.5" cy="10" r="2" fill="#fff"/></svg>')

OBS_SVG = ('<svg xmlns="http://www.w3.org/2000/svg" width="24" height="60" '
           'viewBox="0 0 24 60"><rect x="2" y="1" width="20" height="58" rx="4" '
           'fill="#2fa84f" stroke="#1c6b33" stroke-width="2"/></svg>')

MENU_BG = ('<svg xmlns="http://www.w3.org/2000/svg" width="480" height="360" '
           'viewBox="0 0 480 360">'
           '<rect width="480" height="360" fill="#1d2b3a"/>'
           '<rect y="300" width="480" height="60" fill="#7ec850"/>'
           '<text x="240" y="95" font-family="sans-serif" font-size="30" '
           'font-weight="bold" fill="#ffffff" text-anchor="middle">L&apos;IA QUI APPREND</text>'
           '<text x="240" y="135" font-family="sans-serif" font-size="30" '
           'font-weight="bold" fill="#ff9a3d" text-anchor="middle">\u00c0 SAUTER</text>'
           '<text x="240" y="175" font-family="sans-serif" font-size="14" fill="#bcd2e8" '
           'text-anchor="middle">Des IA apprennent seules \u00e0 sauter, par g\u00e9n\u00e9rations</text>'
           '<text x="240" y="200" font-family="sans-serif" font-size="15" '
           'font-weight="bold" fill="#ffe08a" text-anchor="middle">\u25b6 Appuie sur le drapeau vert pour afficher les boutons</text>'
           '<text x="240" y="330" font-family="sans-serif" font-size="12" fill="#9fb8d0" '
           'text-anchor="middle">Astuce : Maj + drapeau vert = mode turbo</text>'
           '</svg>')

JEU_BG = ('<svg xmlns="http://www.w3.org/2000/svg" width="480" height="360" '
          'viewBox="0 0 480 360"><rect width="480" height="360" fill="#bfe8ff"/>'
          '<rect y="260" width="480" height="100" fill="#7ec850"/>'
          '<rect y="256" width="480" height="6" fill="#5ba832"/></svg>')

STATS_BG = ('<svg xmlns="http://www.w3.org/2000/svg" width="480" height="360" '
            'viewBox="0 0 480 360">'
            '<rect width="480" height="360" fill="#1d2b3a"/>'
            '<text x="240" y="45" font-family="sans-serif" font-size="26" '
            'font-weight="bold" fill="#ffffff" text-anchor="middle">\U0001F4CA STATISTIQUES</text>'
            '<text x="240" y="335" font-family="sans-serif" font-size="13" fill="#9fb8d0" '
            'text-anchor="middle">Clique sur \u25c0 MENU pour revenir</text>'
            '</svg>')

PLAY_SVG = ('<svg xmlns="http://www.w3.org/2000/svg" width="170" height="50" '
            'viewBox="0 0 170 50">'
            '<rect x="2" y="2" width="166" height="46" rx="12" fill="#2fa84f" '
            'stroke="#1c6b33" stroke-width="3"/>'
            '<text x="85" y="33" font-family="sans-serif" font-size="21" '
            'font-weight="bold" fill="#ffffff" text-anchor="middle">\u25b6 JOUER</text>'
            '</svg>')

STATS_BTN_SVG = ('<svg xmlns="http://www.w3.org/2000/svg" width="170" height="50" '
                 'viewBox="0 0 170 50">'
                 '<rect x="2" y="2" width="166" height="46" rx="12" fill="#3a7bd5" '
                 'stroke="#25518f" stroke-width="3"/>'
                 '<text x="85" y="33" font-family="sans-serif" font-size="19" '
                 'font-weight="bold" fill="#ffffff" text-anchor="middle">\U0001F4CA STATS</text>'
                 '</svg>')

BACK_SVG = ('<svg xmlns="http://www.w3.org/2000/svg" width="110" height="38" '
            'viewBox="0 0 110 38">'
            '<rect x="2" y="2" width="106" height="34" rx="9" fill="#57657a" '
            'stroke="#39465a" stroke-width="3"/>'
            '<text x="55" y="26" font-family="sans-serif" font-size="16" '
            'font-weight="bold" fill="#ffffff" text-anchor="middle">\u25c0 MENU</text>'
            '</svg>')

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
    "costumes": [costume("IA", f_ia, 12, 12)], "sounds": [], "volume": 100,
    "layerOrder": 1, "visible": False, "x": -300, "y": 200, "size": 100,
    "direction": 90, "draggable": False, "rotationStyle": "don't rotate",
}

obs = {
    "isStage": False, "name": "Obstacle",
    "variables": vars_dict(OBS), "lists": {}, "broadcasts": BROADCASTS,
    "blocks": OBS.blocks, "comments": {}, "currentCostume": 0,
    "costumes": [costume("Obstacle", f_ob, 12, 30)], "sounds": [], "volume": 100,
    "layerOrder": 2, "visible": False, "x": 300, "y": -50, "size": 100,
    "direction": 90, "draggable": False, "rotationStyle": "don't rotate",
}

monitors = []
STATS_COL1 = [G, "record", GENE, "vivants"]
STATS_COL2 = ["vitesse", "population", "mutation", "intervalle"]
y = 130
for vname in STATS_COL1:
    monitors.append({"id": vid(vname), "mode": "default", "opcode": "data_variable",
                     "params": {"VARIABLE": vname}, "sprite": None, "value": 0,
                     "width": 0, "height": 0, "x": -238, "y": y, "visible": True,
                     "sliderMin": 0, "sliderMax": 100, "isDiscrete": True})
    y -= 28
y = 130
for vname in STATS_COL2:
    monitors.append({"id": vid(vname), "mode": "default", "opcode": "data_variable",
                     "params": {"VARIABLE": vname}, "sprite": None, "value": 0,
                     "width": 0, "height": 0, "x": 130, "y": y, "visible": True,
                     "sliderMin": 0, "sliderMax": 100, "isDiscrete": True})
    y -= 28

btn_play = {
    "isStage": False, "name": "BoutonJouer",
    "variables": {}, "lists": {}, "broadcasts": BROADCASTS,
    "blocks": BTN_PLAY.blocks, "comments": {}, "currentCostume": 0,
    "costumes": [costume("JOUER", f_play, 85, 25)], "sounds": [], "volume": 100,
    "layerOrder": 3, "visible": False, "x": 0, "y": 15, "size": 100,
    "direction": 90, "draggable": False, "rotationStyle": "don't rotate",
}

btn_stats = {
    "isStage": False, "name": "BoutonStats",
    "variables": {}, "lists": {}, "broadcasts": BROADCASTS,
    "blocks": BTN_STATS.blocks, "comments": {}, "currentCostume": 0,
    "costumes": [costume("STATS", f_statbtn, 85, 25)], "sounds": [], "volume": 100,
    "layerOrder": 4, "visible": False, "x": 0, "y": -55, "size": 100,
    "direction": 90, "draggable": False, "rotationStyle": "don't rotate",
}

btn_back = {
    "isStage": False, "name": "BoutonRetour",
    "variables": {}, "lists": {}, "broadcasts": BROADCASTS,
    "blocks": BTN_BACK.blocks, "comments": {}, "currentCostume": 0,
    "costumes": [costume("MENU", f_back, 55, 19)], "sounds": [], "volume": 100,
    "layerOrder": 5, "visible": False, "x": -180, "y": 155, "size": 100,
    "direction": 90, "draggable": False, "rotationStyle": "don't rotate",
}

project = {
    "targets": [stage, ia, obs, btn_play, btn_stats, btn_back],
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
    z.writestr(f_bg, d_bg)
    z.writestr(f_ia, d_ia)
    z.writestr(f_ob, d_ob)
print("ecrit:", out, os.path.getsize(out), "octets")
