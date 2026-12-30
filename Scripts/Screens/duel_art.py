"""Pixel art for duels: fighters, weapons, props and arena backdrops.

Two square pixels share a terminal cell. Opponents face left, the hero faces right.
"""
from functools import lru_cache
import math
import random

from Scripts.Classes.roster import CLASSES, class_of
from Scripts.Screens.canvas import Pixels, bake, clamp, dim, flare, mix

STEEL, STEEL_DARK = (226, 234, 244), (142, 156, 178)
WOOD, BRASS = (134, 96, 66), (232, 186, 96)

_COMMON = {"k": (22, 20, 28), "t": (240, 236, 222), "y": (240, 232, 206), "h": WOOD}

GOBLIN = (
    "g..............g",
    "gg...gggggg...gg",
    ".ggGgGGGGGGgGgg.",
    "..ggGGGGGGGGgg..",
    "....GkYGGkYG....",
    "....GGGGGGGG....",
    "....GktktkGg....",
    ".....gggggg.....",
    ".....bbBBbb.....",
    "...GbBBBBBbG....",
    "..GGbBBBBbbGG...",
    ".GG.gbbbbbb.gG..",
    "....bbb.bbb.....",
    "....GG...GG.....",
    "...GGg..GGg.....",
)
ORC = (
    "s.....................",
    "ss......GGGGGG........",
    "sss....GGGGGGGg.......",
    "ssh...GGGGGGGGgg......",
    "sshs..GrkGGGGGgg......",
    ".sh...GGGGGGGggg......",
    "..h...yGGGGyGggg......",
    "..h...yddddyggg.......",
    "..h....gggggg.........",
    "..h..aaAAAAAAaaa......",
    "..h.aAAAAAAAAAaGGg....",
    ".GGGGAAAAAAAAaaGGGg...",
    ".GGGG.AAAAAAAa.gGGg...",
    "..h...AAAAAAAa..GGg...",
    "..h...bbbYYbbb..GGg...",
    "..h...pppppppp..gg....",
    "......pppp.pppp.......",
    "......ppp...ppp.......",
    "......Ggg...Ggg.......",
    ".....GGgg..GGgg.......",
)
TROLL = (
    "..........mmMMmm..........",
    "........MMMMMMMMMm........",
    "......gGGGGMMMMMMMm.......",
    ".....GGGGGGGGMMMMMMm......",
    "....GrkGGGGGGGGMMGGGg.....",
    "....GGGGGGGGGGGGGGGGGg....",
    "..nnGGGGGGGGGGGGGGGGGgg...",
    "..nnGGtddddtGGGGGGGGGgg...",
    "....gGGGGGGGGGGGGGGGGGgg..",
    ".....gggGGGGGGGGGGGGGGgg..",
    "....GGGGGgGGGGGGGGGgGGGg..",
    "...GGGGg.gGLLLLGGGg.GGGGg.",
    "..GGGGg..GLLLLLLGGg..GGGg.",
    "..GGGg...GLLLLLLGGg..gGGG.",
    ".hGGG....GLLLLLGGGg...GGG.",
    "hHGGG....ppppppppp...GGGg.",
    "HHhg.....pppppppppp..GGg..",
    "HHH......GGGg..GGGg.......",
    "HHHH.....GGGg..GGGg.......",
    ".HHHH....GGGg..GGGg.......",
    "..HH....GGGGg.GGGGg.......",
)
DRAGON = (
    "..........................ww............",
    "........................wWWw............",
    "......................wWWWw....w........",
    "....................wWWWWw...wWw........",
    "..yy..y............wWWWWWw.wWWw.........",
    "...yyyy...........wWWWWWWwWWWw..........",
    "...OOOOOo........wWWWWWWWWWWw...........",
    "..OOYkOOOo......wWWWWWWWWWWw............",
    ".OOOOOOOOOo.....wWWWWWWWWWw.............",
    "OOOOOOOOOOoo...ooWWWWWWWWw..............",
    "OkOOOOOOOOOoo.oOOOWWWWWWw...............",
    ".tttdOOOOOOOooOOOOOOWWWOOo..............",
    "..ddddOOOOOOOOOOOOOOOOOOOOo.............",
    "........oOOOOOOOOOOOOOOOOOOo............",
    ".........LLOOOOOOOOOOOOOOOOOo...........",
    ".........LLLOOOOOOOOOOOOOOOOOo........o.",
    "..........LLLLOOOOOOOOOOOOOOOOo......oO.",
    "...........LLLLLLOOOOOOOOOOOOOOo....oOo.",
    "............oLLLLLLOOOOOOOOOOOOOOooOOo..",
    "...........oOOo.LLLLoOOOOo.oOOOOOOOOo...",
    "..........oOOo......oOOOo....ooOOoo.....",
    ".........oOOo......oOOOo................",
    "........yyOOo.....yyOOOo................",
)
KNIGHT = (
    "..........PPP...........",
    ".........PPpPP..........",
    ".......KKKKKpPP.........",
    "......KSSSSKKpp.........",
    "......SSSSSSKK..........",
    "......rrrkSSKK..........",
    "......kkkkSSKK..........",
    "......SkSkSKK...........",
    ".......SSSKK.vv.........",
    "....SSSKKKKKSSvv........",
    "...SSSSSKKKSSSSvv.......",
    "...SSK.SSSSKKSSSvv......",
    "...KK.SSSSSSKK.SKvv.....",
    "..SK..KSSSSSKK.KKvv.....",
    "..SK..KKSSSKKK.SKvvv....",
    ".SSS...KgggKK..KKvvv....",
    ".......SSKKSSK..vvvv....",
    ".......SSK.SSK..vvv.....",
    ".......SSK.SSK.vvvv.....",
    ".......KKK.KKK..vv......",
    ".......SSK.SSK..........",
    "......SSSKSSSK..........",
)
NECROMANCER = (
    "..ee..................",
    ".eEEe....VVVV.........",
    ".eEEe...VVVVVV........",
    "..ee...VVVVVVVV.......",
    "..h...VVkkkkVVV.......",
    "..h...VkekekkVVV......",
    "..h...VkkkkkkVVV......",
    "..h...VVkttkVVVv......",
    "..h....VVttVVVv.......",
    "..h...VVVVVVVVvv......",
    ".thtVVVVVVVVVVVvv.....",
    ".thtVVVVVgVVVVVVvv....",
    "..h.vvVVVgVVVVvVVv....",
    "..h...VVVVVVVVvVVv....",
    "..h...VVVVVVVvv.tt....",
    "..h...VVVVVVVVvv......",
    "..h..VVVVVVVVVvv......",
    "..h..VVVvVVVvVVvv.....",
    "..h..VVVvVVVvVVvv.....",
    "..h.VVVVvVVVvVVVvv....",
    "..h.VVVvvVVVvvVVvv....",
    "....VV.vv.VV.vv.Vv....",
)
ELDER = (
    "...............................ww.............",
    "....................w.........wWWw............",
    "...y..y............wWw......wWWWw.............",
    "...yy.yy..........wWWWw....wWWWw......w.......",
    "....yyyyy........wWWWWw...wWWWWw....wWw.......",
    "...AAAAAAa......wWWWWWWw.wWWWWWw..wWWw........",
    "..AArkAAAAa.....wWWWWWWWwWWWWWWwwWWWw.........",
    ".AAAAAAAAAAa....wWWWWWWWWWWWWWWWWWWw..........",
    "AAAAAAAAAAAa...wWWWWWWWWWWWWWWWWWWw...........",
    "AkAAAAAAAAAAa..wWWWWWWWWWWWWWWWWWw............",
    ".ttttdAAAAAAa...wWWWWWWWWWWWWWWWw.............",
    "..yyyddAAAAAAa..aAAWWWWWWWWWWWWw..............",
    "..y.y..aAAAAAAaaAAAAAWWWWWWWWAAa..............",
    "........aAAAAAAAAAAAAAAAWWAAAAAAa.............",
    ".........LAAAAAAAAAAAAAAAAAAAAAAAa............",
    ".........LLAAAAAAAAAAAAAAAAAAAAAAAa...........",
    "..........LLLAAAAAAAAAAAAAAAAAAAAAAa.......aa.",
    "...........LLLLAAAAAAAAAAAAAAAAAAAAAa....aAAa.",
    "............LLLLLAAAAAAAAAAAAAAAAAAAAa..aAAa..",
    ".............LLLLLLLAAAAAAAAAAAAAAAAAAaaAAa...",
    "............aAAAaLLLLLLaAAAAAa.aAAAAAAAAAa....",
    "...........aAAAa.......aAAAAa....aaAAAAaa.....",
    "..........aAAAa.......aAAAAa..................",
    ".........aAAAa.......aAAAAa...................",
    "........yyAAAa......yyAAAAa...................",
)

SKELETON = (
    "....wwwwww....",
    "...wwwwwwww...",
    "...wkkwkkww...",
    "...wrkwrkww...",
    "....wwkwww....",
    "....wtktkw....",
    ".....wwww.....",
    "s.....ww......",
    "ss..wwwwwww...",
    ".ss.w.www.ww..",
    "..swwwwwww.w..",
    "...s..www..w..",
    "..h.wwwwww.w..",
    "......ww...w..",
    "....wwwww.....",
    "....ww.ww.....",
    "....w...w.....",
    "....w...w.....",
    "...ww..ww.....",
)

# The bosses of the Troll Caves.
MOSSY = tuple(TROLL[:9]) + (
    "...GGGGg.qqGLLqqGGg.GGGGg.",
    "..GGGGg..GqqkqqLGGg..GGGg.",
    "..GGGg...qqGLLqqGGg..gGGG.",
) + tuple(TROLL[12:])
KING = (
    "........y...y...y........",
    "........yy.yyy.yy........",
    "........yyyrywyyy........",
    "g......gyyyyyyyyyg......g",
    "gg....gGGGGGGGGGGGg....gg",
    ".gGg.gGGGGGGGGGGGGGg.gGg.",
    "..gGGGGYkGGGGYkGGGGGGGg..",
    "...gGGGYYGGGGYYGGGGGGg...",
    ".....GGGGnnGGGGGGGGG.....",
    ".....GkttkttkttkGGGg.....",
    "......GGGGGGGGGGGGg......",
    "....rrwwwwwwwwwwwwwRR....",
    "...rrrrwbwwbwwbwwRRRRR...",
    "..GrrrrryyyyyyyyRRRRRRG..",
    ".GGGrrrGGGGGGGGGRRRRgGGG.",
    ".GG.rrGGGLLLLLGGGRRR.gGG.",
    "....rrGGLLLLLLLGGRRR.....",
    "....rrGGLLLLLLLGGRRR.....",
    "....rrbbbbbbbbbbbRRR.....",
    "....rr.bbbb.bbbb.RRR.....",
    ".......GGG...GGG.........",
    "......GGGg..GGGg.........",
)
WARCHIEF = (
    ".........w......w.....",
    "........ww......ww....",
    "s.......wSSSSSSSww....",
    "ss......SSSSSSSSS.....",
    "sss....SSrSSSSSSSg....",
) + tuple(line[:7] + line[7:].replace("a", "x").replace("A", "X") if 9 < index < 16 else line for index, line in enumerate(ORC[3:], 3))



def _dressed(art, top, *things):
    """An orc without the club, with things laid over him. A thing is (column, row, rows)."""
    rows = [list("." * 26) for _ in range(top)] + [list(("...." + line[4:]).ljust(26, ".")) for line in art]
    for left, row, lines in things:
        for y, line in enumerate(lines, row):
            for x, mark in enumerate(line, left):
                if mark != ".":
                    rows[y][x] = mark
    return tuple("".join(line) for line in rows)


# The orcs of the camp in the Steppe: one with a drum, one behind a door, one with a pot, one with a hat.
DRUM = ("........hh", ".......hh.", ".ttttttt..", "twwwwwwwt.", "rttttttt..", "rRyRyRyRr.", "rRRyRyRRr.", "rRyRyRyRr.", ".rrrrrrr..")
DOOR = (".ddddddd.", "dDDdDDdDD", "dDDdDDdDD", "sssssssss", "dDDdDDdDD", "dDDdDDdDD", "dDDdDDdYY", "dDDdDDdYY", "dDDdDDdDD", "dDDdDDdDD", "sssssssss", "dDDdDDdDD", "dDDdDDdDD", ".ddddddd.")
LADLE = ("ss......", "sss.....", ".hh.....", "..hh....", "...hh...")
POT = (".eEeeEe..", "ssssssss.", "sSSSSSSs.", "sSSSSSSs.", ".ssssss..")
SHAKO = ("...yyyy...", "...wwww...", "..rRRRRr..", "..rRRRRr..", "..rRyyRr..", "..rRRRRr..", ".yyyyyyyy.")
LIZARD = (
    "...........Y..Y..Y..........",
    "....OOOO..YrYYrYYrY.........",
    "..OOOOOOOOOOOOOOOOOOo.......",
    ".OOkOOOOOOoOOoOOoOOOOo......",
    "OOOOOOOOOOOOOOOOOOOOOOo...oo",
    "tOtOtOOLLLLLLLLLLOOOOOoo.oo.",
    "R.dddLLLLLLLLLLLLLOOOOOooo..",
    ".R....oOo.......oOo.oooo....",
    "......OOo........OOo........",
    ".....OOo........OOo.........",
)
GOAT = (
    "....yy...yy...........",
    "...yy...yy............",
    "...y...yy.............",
    "...yy.yy..............",
    "..wwwwww..............",
    ".wwkwwwww.............",
    "wwwwwwwwwW............",
    "nwwwwwwwwWwwwwwwwww...",
    ".dwwwwwWwwwwwwwwwwwww.",
    "..bbwwwwwwwwwwwwwwwwWw",
    "..bb.wwwwwwwwwwwwwwwW.",
    "...b.WwwwwwwwwwwwwwWW.",
    ".....WWwwWwwwWwwwwWW..",
    "......WWWWWWWWWWWWW...",
    "......wW.wW...wW.wW...",
    "......wW.wW...wW.wW...",
    "......wW.wW...wW.wW...",
    "......kk.kk...kk.kk...",
)
GUARDIAN = (
    ".....sssssssssss......",
    "....sSSSSSSSSSSSs.....",
    "....sSgSSSSSgSSSs.....",
    "....sSSSSSSSSSSss.....",
    "....sSeeSSSeeSSsm.....",
    "....sSSSSSSSSSssmm....",
    "....sSSkkkkkSSsss.....",
    ".ssssssssssssssssssss.",
    "sSSSSsSSSSSSSSSsSSSSSs",
    "sSSSSsSSgggggSSsSSSSSs",
    "sSSSssSgSSSSSgSssSSSSs",
    "sSSSs.SgSSeSSgS.sSSSSs",
    "sSSSs.SgSSSSSgS.sSSSs.",
    "sSSSs.SSgggggSS.sSSSs.",
    "sSSSs.sSSSSSSSs.sSSSs.",
    "ssmss.sssssssss.sssms.",
    "mSSSm.sSSs.sSSs.sSSSs.",
    "sSSSs.sSSs.sSSs.sSSSm.",
    ".sss..sSSs.sSSs..sss..",
    "......mSSs.sSSm.......",
    ".....ssSSs.sSSss......",
)
PUFFBALL = (
    "......PPPPPP......",
    "....PPwPPPPwPP....",
    "...PPPPPPPPPPPp...",
    "..PwPPPPPPPPwPPp..",
    ".PPPPPPPPPPPPPPPp.",
    ".PPkkPPkkPPPPwPPp.",
    "PPPkrPPkrPPPPPPPpp",
    "PPPPPPPPPPPPPPPPpp",
    "PwPPddddPPPPPPPPpp",
    "PPPPdttdPPPwPPPPpp",
    ".PPPPPPPPPPPPPPpp.",
    ".pPPPPPwPPPPPPppp.",
    "..ppPPPPPPPPpppp..",
    "....pppppppppp....",
    ".....ss....ss.....",
    "....sss...sss.....",
)
TOADSTOOL = (
    "........RRRRRR........",
    ".....RRRRwRRRRRR......",
    "...RRwRRRRRRRwRRRr....",
    "..RRRRRRRRwRRRRRRRr...",
    ".RRRwRRRRRRRRRRRwRrr..",
    ".rrrrrrrrrrrrrrrrrrr..",
    "s....cCCCCCCCCc.......",
    "s....CkkCCkkCCc.......",
    "s....CCCCCCCCCc.......",
    "s....CCdddCCCcc.......",
    "ss..aaAAAAAAAaa.......",
    ".hCCaAAAAyAAAAaaC.....",
    ".hCCAAAAyyyAAAaCCC....",
    ".h..AAAAAyAAAAa.CC....",
    ".h..aAAAAAAAAaa.cc....",
    ".h...aaaaaaaaa........",
    ".h...CCCc.CCCc........",
    ".....CCc...CCc........",
    "....SSSc..SSSc........",
)
PIKE = (
    "......oooo............",
    "...ooOOOOOOoo.........",
    ".ooOOOOOOOOOOOo.......",
    "OOOOkkOOOOOOOOOoo.....",
    "OOOOkwOOOOssssssOo....",
    "tOtOtOOOOsSSSSSSsoo...",
    ".ddddOOOsSSSSSSSSso.f.",
    "tOtOtOOOsSSyySSSSsoFFf",
    ".LLLLLLLsSSyySSSSsoFFF",
    "..LLLLLLsSSSSSSSSsoFFf",
    "....LLLL.sSSSSSSs.oFf.",
    "hh...LLLLssssssso.....",
    ".hhh.OOLLLLOOOOo......",
    "...hhhhOOLOOOOo.......",
    "......hhhOOOOOo.......",
    ".........sss.sss......",
    ".........sSs.sSs......",
    "........ssSs.sSSs.....",
)
WITCH = (
    "..........vv..........",
    ".........vVVv.........",
    "........vVVVVv........",
    ".......vVVyyVVv.......",
    ".....vvvvvvvvvvvv.....",
    "...vvVVVVVVVVVVVVvv...",
    ".......gggggggL.......",
    "......gkrggkrggL......",
    "......ggggggggLL......",
    "..b...gggddgggLL......",
    ".bBb...ggggggLL.......",
    "..b...vVVVVVVVvLL.....",
    "h.gg.vVVVVVVVVVvL.....",
    "hhggvVVVBBVVVVVVv.....",
    "h..gvVVVBBVVVVVVv.....",
    "h...vVVVVVVVVVVVVv....",
    "h...vVVVVVVVVVVVVv....",
    "h..vVVVVVVVVVVVVVVv...",
    "h..vvvvvvvvvvvvvvvv...",
)
GLASS = (".xxxxxx.", "xqqqqqQx", "xqqqqQQx", "xqqqQQqx", "xqqQQqqx", "xqQQqqqx", ".xxxxxx.")
BAT = (
    "qq..................qq",
    "qQq......q..q......qQq",
    "qQQq.....qqqq.....qQQq",
    "qQwQq...qQQQQq...qQwQq",
    "qQQwQqq.QrQQrQ.qqQwQQq",
    ".qQQwQQqQQQQQQqQQwQQq.",
    ".qQQQwQQQQttQQQQwQQQq.",
    "..qQqQQQQQQQQQQQQqQq..",
    "..qq.qQQqQQQQqQQq.qq..",
    "..q...qq.qQQq.qq...q..",
    "..........qq..........",
    *("......................",) * 7,
)
STAFF = ("yy", "yy", "h.", "h.", "h.", "h.", "h.", "h.", "h.", "h.", "h.", "h.", "h.", "h.", "h.", "h.")
DRUMMER = _dressed(ORC, 0, (0, 10, DRUM))
BEARER = _dressed(ORC, 0, (0, 6, DOOR))
BREWER = _dressed(ORC, 0, (0, 7, LADLE), (0, 14, POT))
BANDLEADER = _dressed(ORC, 5, (6, 0, SHAKO), (1, 7, STAFF))
MIRROR = _dressed(TROLL, 0, (8, 9, GLASS))
_ORC_SKIN = {"g": (98, 116, 58), "G": (146, 164, 82), "k": (24, 20, 26), "a": (92, 62, 54), "A": (136, 90, 70), "b": (66, 50, 46), "Y": BRASS, "p": (78, 70, 78), "h": (112, 80, 58), "s": STEEL}

# art, accent, style of attack, mouth or weapon point, colors
FOES = {
    "Ember Lizard": (LIZARD, (255, 170, 96), "fire", (0, 6),
                     {"O": (214, 120, 62), "o": (150, 74, 48), "L": (250, 210, 140), "Y": (255, 214, 110), "r": (255, 120, 60), "R": (244, 90, 100), "d": (90, 36, 32)}),
    "Mountain Goat": (GOAT, (224, 230, 240), "smash", (1, 6),
                      {"w": (232, 232, 236), "W": (184, 188, 202), "b": (204, 196, 188), "n": (222, 150, 150), "d": (120, 90, 90), "y": (176, 150, 116), "k": (44, 40, 48)}),
    "Stone Guardian": (GUARDIAN, (214, 226, 160), "smash", (1, 15),
                       {"s": (112, 108, 100), "S": (164, 158, 142), "g": (212, 176, 96), "e": (150, 246, 180), "m": (102, 150, 82), "k": (58, 54, 52)}),
    "Puffball": (PUFFBALL, (236, 206, 160), "smash", (1, 9),
                 {"P": (222, 190, 150), "p": (170, 130, 110), "w": (255, 240, 214), "r": (255, 150, 120), "s": (150, 116, 100), "d": (92, 52, 56)}),
    "Mushroom Knight": (TOADSTOOL, (255, 140, 160), "blade", (1, 8),
                        {"R": (206, 70, 92), "r": (140, 42, 74), "w": (255, 236, 226), "C": (238, 222, 196), "c": (184, 164, 146), "d": (110, 70, 72), "A": (112, 124, 150),
                         "a": (76, 86, 112), "y": BRASS, "s": STEEL, "S": (96, 100, 120)}),
    "Pike in Armour": (PIKE, (140, 220, 200), "blade", (0, 7),
                       {"O": (92, 146, 116), "o": (58, 100, 92), "L": (206, 220, 170), "w": (255, 250, 220), "d": (52, 40, 48), "s": (96, 108, 134), "S": (158, 172, 196),
                        "y": BRASS, "F": (222, 128, 88), "f": (170, 88, 70)}),
    "Bubble Witch": (WITCH, (150, 220, 255), "magic", (2, 10),
                     {"V": (66, 108, 158), "v": (44, 70, 116), "y": BRASS, "g": (138, 190, 160), "L": (222, 232, 226), "d": (70, 60, 80), "r": (255, 240, 170),
                      "b": (150, 214, 246), "B": (226, 248, 255)}),
    "Mirror Troll": (MIRROR, (210, 190, 255), "smash", (2, 17),
                     {"g": (92, 86, 128), "G": (134, 126, 176), "L": (170, 160, 206), "M": (150, 120, 206), "m": (110, 86, 164), "n": (112, 104, 148), "d": (44, 38, 60),
                      "r": (190, 240, 255), "p": (76, 68, 100), "H": (112, 80, 58), "x": BRASS, "q": (150, 178, 222), "Q": (236, 246, 255)}),
    "Glass Bat": (BAT, (190, 232, 255), "claw", (9, 6),
                  {"q": (112, 140, 196), "Q": (170, 206, 240), "w": (246, 252, 255), "r": (255, 120, 150)}),
    "Drummer": (DRUMMER, (244, 170, 120), "smash", (2, 12),
                {**_ORC_SKIN, "t": (222, 208, 176), "w": (250, 240, 214), "r": (150, 52, 48), "R": (194, 78, 62), "y": BRASS, "A": (120, 84, 110), "a": (88, 60, 84)}),
    "Shieldbearer": (BEARER, (190, 200, 216), "smash", (1, 12),
                     {**_ORC_SKIN, "d": (92, 64, 46), "D": (142, 102, 68), "s": (150, 156, 170), "r": (255, 96, 76), "A": (96, 104, 122), "a": (70, 78, 96)}),
    "Brewer": (BREWER, (170, 224, 130), "smash", (1, 8),
               {**_ORC_SKIN, "e": (150, 220, 110), "E": (206, 250, 160), "s": (108, 112, 128), "S": (74, 78, 94), "r": (255, 96, 76), "A": (212, 200, 180), "a": (170, 156, 140)}),
    "Drum Major": (BANDLEADER, (255, 190, 104), "smash", (2, 8),
                   {**_ORC_SKIN, "y": BRASS, "w": (246, 240, 226), "r": (140, 44, 52), "R": (190, 66, 66), "A": (170, 56, 60), "a": (120, 40, 50), "p": (58, 56, 82)}),
    "Goblin": (GOBLIN, (164, 214, 123), "claw", (2, 10),
               {"g": (92, 136, 70), "G": (142, 194, 98), "Y": (255, 226, 110), "b": (98, 66, 50), "B": (134, 92, 64)}),
    "Orc": (ORC, (208, 196, 116), "smash", (1, 5),
            {"g": (98, 116, 58), "G": (146, 164, 82), "d": (54, 42, 36), "r": (255, 96, 76), "a": (92, 62, 54),
             "A": (136, 90, 70), "b": (66, 50, 46), "Y": BRASS, "p": (78, 70, 78), "s": STEEL}),
    "Troll": (TROLL, (150, 206, 176), "smash", (2, 17),
              {"g": (76, 108, 104), "G": (116, 154, 142), "L": (158, 188, 166), "M": (82, 116, 74), "m": (60, 88, 60),
               "n": (96, 128, 122), "d": (40, 46, 50), "r": (255, 204, 96), "p": (94, 74, 62), "H": (112, 80, 58)}),
    "Dragon": (DRAGON, (250, 156, 108), "fire", (1, 11),
               {"o": (164, 66, 52), "O": (226, 104, 70), "L": (250, 196, 128), "W": (150, 54, 58), "w": (204, 96, 78),
                "Y": (255, 236, 130), "d": (90, 32, 34)}),
    "Dark Knight": (KNIGHT, (188, 182, 236), "blade", (2, 15),
                    {"K": (52, 54, 74), "S": (112, 118, 150), "r": (255, 92, 104), "P": (178, 62, 88), "p": (124, 42, 70),
                     "v": (78, 52, 116), "g": BRASS}),
    "Necromancer": (NECROMANCER, (210, 156, 240), "magic", (3, 2),
                    {"V": (104, 72, 148), "v": (70, 48, 106), "e": (120, 232, 180), "E": (212, 255, 232), "g": BRASS}),
    "Ancient Dragon": (ELDER, (244, 204, 130), "fire", (1, 11),
                       {"a": (146, 104, 58), "A": (206, 160, 90), "L": (246, 222, 164), "W": (112, 78, 96),
                        "w": (180, 134, 116), "d": (74, 40, 40), "r": (120, 240, 255)}),
    "Mossy": (MOSSY, (176, 224, 150), "smash", (2, 17),
              {"g": (92, 104, 112), "G": (138, 152, 158), "L": (180, 192, 190), "M": (112, 160, 82), "m": (80, 124, 62),
               "n": (112, 124, 132), "d": (40, 46, 50), "r": (150, 214, 255), "p": (104, 84, 112), "H": (112, 80, 58), "q": (214, 78, 92)}),
    "Goblin King": (KING, (244, 206, 112), "claw", (3, 14),
                    {"g": (92, 136, 70), "G": (142, 194, 98), "Y": (255, 226, 110), "n": (110, 156, 78), "L": (184, 220, 136), "y": BRASS, "r": (170, 52, 74),
                     "R": (128, 38, 62), "w": (240, 236, 226), "b": (72, 58, 66)}),
    "Orc Warchief": (WARCHIEF, (255, 146, 112), "smash", (1, 7),
                     {"g": (98, 104, 58), "G": (150, 152, 82), "d": (54, 42, 36), "r": (255, 96, 76), "x": (112, 40, 44), "X": (168, 58, 56), "a": (92, 62, 54),
                      "A": (136, 90, 70), "b": (66, 50, 46), "Y": BRASS, "p": (62, 56, 66), "s": STEEL, "S": (120, 128, 146), "w": (232, 224, 204)}),
    "Skeleton": (SKELETON, (222, 224, 210), "blade", (1, 9), {"w": (222, 220, 200), "s": STEEL, "r": (120, 240, 184)}),
}


# The parts of the large dragon: accent and style of attack.
PARTS = {"Dragon Head": ((250, 156, 108), "fire"), "Dragon Wings": ((236, 132, 122), "gust"), "Dragon Tail": ((255, 190, 120), "sweep")}


@lru_cache(maxsize=32)
def foe(name):
    """Return (pixels, width, height, accent, attack style, muzzle) for an opponent."""
    if name in PARTS:
        from Scripts.Screens.dragon_art import MOUTH, SPOTS
        left, width, height, _ = SPOTS[name]
        # These are drawn together, by dragon_art.
        return (), width, height, *PARTS[name], (MOUTH[0] - left, height - 29 + MOUTH[1])
    art, accent, style, muzzle, colors = FOES.get(name, FOES["Goblin"])
    palette = tuple({**_COMMON, **colors}.items())
    return bake(art, palette), max(map(len, art)), len(art), accent, style, muzzle


def heart(name):
    """How high above the ground the middle of an opponent is, where blows land."""
    if name in PARTS:
        from Scripts.Screens.dragon_art import SPOTS
        return SPOTS[name][3]
    return min(foe(name)[2] * .55, 13)


def accent(name):
    if name in PARTS:
        return PARTS[name][0]
    return FOES.get(name, FOES["Goblin"])[1]


HEAD = (
    "..AAAAAA..",
    ".AkkkkkkA.",
    "AkkkkkkkkA",
    "AkkkkekkeA",
    "AkkkkekkeA",
    "AkkkkkkkkA",
    ".AkkkkkkA.",
    "..AAAAAA..",
)
TORSO = (
    ".....AA..",
    "...BAAAB.",
    "...BAAAAB",
    "...BAAAA.",
    "...BAAAA.",
    "....AAA..",
    "...YBBBB.",
)
LEGS = {
    "stand": ("...AA.AA..", "...AA..AA.", "..AA...AA.", "..AA...AA.", "..BBB..BBB"),
    "stride": ("...AAAA...", "..AA..AA..", ".AA....AA.", "AA......AA", "BB......BBB"),
    "crouch": ("..AAAAAA..", ".AA....AA.", ".BBB...BBB"),
    "air": ("..AAAAA...", ".AA..AAA..", "BB....BB.."),
}
CAPE = ((3, 0, 2), (2, 1, 3), (1, 2, 3), (1, 3, 3), (0, 4, 4), (0, 5, 4), (0, 6, 4), (0, 7, 3), (1, 8, 2))
FALLEN = (
    "..............AAAAAA..",
    ".....BBAA....AkkkkkkA.",
    "BAAAABBAAAAAAAkkxkxkA.",
    "BBAAAABBAAAAAAAkkkkA..",
)


def hero_height(pose):
    return len(HEAD) + len(TORSO) + len(LEGS[pose])


# What each class wears on its head: (rows, columns from the head, rows above it).
HATS = {
    "ranger": ((".......r..", "......rR..", "..GGGGr...", ".GGGGGGG..", "ggggggggggg"), 0, 4),
    "mage": (("..v........", "..vVv......", "...VVv.....", "...VVVv....", "..VVyVVv...", "..VVVVVv...", "vvvvvvvvvvvv"), -1, 6),
    "paladin": (("...yyyyyy...", "yyy......yyy", "...YYYYYY..."), -1, 4),
}
HAT_COLORS = {
    "ranger": (("G", (74, 148, 92)), ("g", (48, 104, 68)), ("r", (244, 132, 96)), ("R", (255, 196, 140))),
    "mage": (("V", (106, 92, 196)), ("v", (72, 60, 146)), ("y", (255, 220, 128))),
    "paladin": (("y", (255, 240, 176)), ("Y", (240, 198, 104))),
}


def worn_class(kind=None):
    """The class to draw. Scenes that name none show the current player's."""
    if kind is None:
        from Scripts import functions
        kind = class_of(getattr(functions, "player", None)).key
    return CLASSES[kind]


def draw_hero(pixels, x, feet, stops, pose="stand", *, clock=0.0, hand=(12, 13), alpha=1.0, flash=0.0,
              flash_color=(255, 255, 255), gray=0.0, kind=None):
    """Draw the player in their equipped colors and return the hand position."""
    from Scripts.player_colors import color_rows

    hero = worn_class(kind)
    cape = hero.cape
    if flash > .25 and sum(flash_color) > 380:
        flash = flare(flash, .25)

    if pose == "fallen":
        rows = color_rows(stops, 22)
        for y, line in enumerate(FALLEN):
            for dx, mark in enumerate(line):
                if mark == ".":
                    continue
                tone = rows[21 - dx]
                color = (20, 20, 26) if mark == "k" else (150, 150, 160) if mark == "x" else dim(tone, .6) if mark == "B" else tone
                pixels.dot(x + dx - 4, feet - len(FALLEN) + y, mix(color, (112, 114, 124), 0 if mark == "k" else gray * .5), alpha)
        return x, feet
    legs = LEGS[pose]
    height = hero_height(pose)
    top = round(feet - height)
    x = round(x)
    tones = color_rows(stops, 20)

    def shade(color):
        if gray:
            color = mix(color, (112, 114, 124), gray)
        return mix(color, flash_color, flash) if flash else color

    for dx, dy, size in CAPE:
        sway = math.sin(clock * 3 + dy * .55) * dy * .16
        for step in range(size):
            pixels.dot(x + dx + sway + step - 1, top + 9 + dy, shade(dim(cape, .7 if step == 0 else 1)), alpha)
    row = 0
    for part in (HEAD, TORSO, legs):
        for line in part:
            tone = tones[min(19, row)]
            for dx, mark in enumerate(line):
                if mark == "A":
                    color = tone
                elif mark == "B":
                    color = dim(tone, .62)
                elif mark == "k":
                    color = (20, 21, 28)
                elif mark == "e":
                    # A short blink keeps an idle fighter alive.
                    color = (20, 21, 28) if clock % 4.3 > 4.16 else (244, 246, 255)
                elif mark == "Y":
                    color = BRASS
                else:
                    continue
                pixels.dot(x + dx, top + row, shade(color), alpha)
            row += 1
    if hero.key in HATS:
        rows, left, above = HATS[hero.key]
        # The halo floats on its own; hats sit on the head.
        lift = above + (round(math.sin(clock * 2.1) * .6) if hero.key == "paladin" else 0)
        for dx, dy, color in bake(rows, HAT_COLORS[hero.key]):
            pixels.dot(x + left + dx, top - lift + dy, shade(color), alpha)
    hand_x, hand_y = x + hand[0], top + hand[1]
    pixels.line(x + 7, top + 10, hand_x, hand_y, shade(tones[11]), alpha, thick=2)
    pixels.dot(hand_x, hand_y, shade(PEACH_SKIN), alpha)
    return hand_x, hand_y


PEACH_SKIN = (244, 208, 178)


def _bow(pixels, x, y, ux, uy, length, alpha, glow, pull):
    """A bow held in the middle. pull draws the string and its arrow back."""
    ahead_x, ahead_y = -uy, ux
    reach = length * .75
    tips = []
    for step in range(-12, 13):
        part = step / 12
        bend = 3.2 * (1 - part * part) - 1.2 - pull * abs(part) * 1.2
        px, py = x + ux * reach * part + ahead_x * bend, y + uy * reach * part + ahead_y * bend
        tone = BRASS if abs(step) < 3 else (206, 146, 88) if step > 0 else (168, 108, 68)
        pixels.dot(px, py, mix(tone, glow, .4) if glow else tone, alpha)
        if abs(step) == 12:
            tips.append((px, py))
    nock = x - ahead_x * (1.2 + 6 * pull), y - ahead_y * (1.2 + 6 * pull)
    for tip in tips:
        pixels.line(*tip, *nock, (220, 226, 236), alpha * .75)
    if pull > .1:
        pixels.line(*nock, nock[0] + ahead_x * 12, nock[1] + ahead_y * 12, glow or (236, 226, 204), alpha)
        pixels.dot(nock[0] + ahead_x * 13, nock[1] + ahead_y * 13, STEEL, alpha)
    return x + ux * reach, y + uy * reach


def draw_weapon(pixels, x, y, angle, kind=None, *, alpha=1.0, glow=None, length=None, pull=0.0):
    """Draw a hand-held weapon, or the player's own. Angle 0 points right and 90 points up."""
    turn = math.radians(angle)
    ux, uy = math.cos(turn), -math.sin(turn)
    kind = kind or worn_class().arms
    length = length or {"sword": 12, "hammer": 9, "dark": 14, "bow": 12, "staff": 11, "mace": 9}[kind]
    if kind == "bow":
        return _bow(pixels, x, y, ux, uy, length, alpha, glow, pull)
    if kind == "staff":
        pixels.line(x - ux * 7, y - uy * 7, x + ux * (length - 2), y + uy * (length - 2), (150, 104, 74), alpha)
        cx, cy = x + ux * length, y + uy * length
        light = glow or (190, 176, 255)
        pixels.disc(cx, cy, 5 if glow else 3.6, light, .5 * alpha, soft=True)
        for dx, dy in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
            pixels.dot(cx + dx, cy + dy, mix(light, (255, 255, 255), .65 if dx == dy else .15), alpha)
        for side in (-1, 1):
            pixels.dot(cx - ux * 1.6 - uy * 2 * side, cy - uy * 1.6 + ux * 2 * side, BRASS, alpha)
        return cx, cy
    if glow:
        for step in range(2, length + 1, 2):
            pixels.disc(x + ux * step, y + uy * step, 2.4, glow, .3 * alpha, soft=True)
    if kind == "mace":
        cx, cy = x + ux * length, y + uy * length
        pixels.line(x - ux * 2, y - uy * 2, cx, cy, (222, 206, 176), alpha)
        for dx in range(-2, 3):
            for dy in range(-2, 3):
                if abs(dx) + abs(dy) < 4:
                    tone = (255, 238, 178) if dx + dy < -1 else (214, 162, 74) if dx + dy > 1 else (246, 204, 112)
                    pixels.dot(cx + dx, cy + dy, mix(tone, glow, .35) if glow else tone, alpha)
        pixels.dot(cx + ux * 3, cy + uy * 3, (255, 250, 220), alpha)
        return cx + ux * 3, cy + uy * 3
    if kind == "hammer":
        pixels.line(x - ux * 2, y - uy * 2, x + ux * length, y + uy * length, WOOD, alpha)
        cx, cy = x + ux * length, y + uy * length
        for across in range(-4, 5):
            for along in range(-2, 4):
                px, py = cx + ux * along - uy * across, cy + uy * along + ux * across
                tone = STEEL if along > 1 else BRASS if abs(across) == 4 else STEEL_DARK
                pixels.dot(px, py, mix(tone, glow, .35) if glow else tone, alpha)
                pixels.dot(px + .5, py, mix(tone, glow, .35) if glow else tone, alpha)
        return cx, cy
    light, shade = (STEEL, STEEL_DARK) if kind == "sword" else ((184, 120, 200), (92, 70, 128))
    if glow:
        light = mix(light, glow, .45)
    pixels.line(x - ux * 2, y - uy * 2, x, y, WOOD, alpha)
    for across in (-2, -1, 0, 1, 2):
        pixels.dot(x + ux - uy * across, y + uy + ux * across, BRASS, alpha)
    pixels.line(x + ux * 2 - uy * .7, y + uy * 2 + ux * .7, x + ux * (length - 1) - uy * .7,
                y + uy * (length - 1) + ux * .7, shade, alpha)
    pixels.line(x + ux * 2, y + uy * 2, x + ux * length, y + uy * length, light, alpha)
    return x + ux * length, y + uy * length


SHIELD = bake((
    ".sssss.", "sBBYBBs", "sBBYBBs", "sYYYYYs", "sBBYBBs", "sBBYBBs", ".sBYBs.", "..sss..",
), (("s", STEEL), ("B", (74, 118, 176)), ("Y", BRASS)))


@lru_cache(maxsize=16)
def flask(tint):
    """A small bottle, filled with a color."""
    return bake((".cc.", ".ww.", "wrrw", "wRrw", "wrrw", ".ww."), (("c", WOOD), ("w", (206, 222, 236)), ("r", tint), ("R", mix(tint, (255, 255, 255), .55))))


FLASK = flask((232, 84, 104))

# ---------------------------------------------------------------- equipment

ARMOR = (
    "..ll......ll..", ".lLLl....lLLd.", "lLLLLllllLLLLd", "lLLLLLLLLLLLLd", "lLdLLLLLLLLdLd",
    ".dd.LLLgLLL.dd", "....LLggLLd...", "....LLLgLLd...", "....LLLLLLd...", "....bbggbbb...",
    "....LLLLLLd...", "...LLLLLLLLd..", "...LLLd.LLLd..",
)
HELMET = (
    "......pp......", ".....pppp.....", "....llLLLd....", "...lLLLLLLd...", "..lLLLLLLLLd..", "..LLLLLLLLLd..",
    "..LkkkkkkkLd..", "..LLkLLLkLLd..", "..LLLLgLLLLd..", "..dLLLgLLLdd..", "...dLLgLLdd...", "....dddddd....",
)
GEM = (
    ".....ww.....", "....wLLl....", "...wLLLLl...", "..wLLLLLLl..", ".wLLLLLLLLl.", ".dllllllllD.",
    "..dLLLLLLD..", "...dLLLLD...", "....dLLD....", ".....DD.....",
)
SWORD = (
    "............wL", "...........wLd", "..........wLd.", ".........wLd..", "........wLd...", ".......wLd....",
    "......wLd.....", ".g...wLd......", "..g.wLd.......", "...ggd........", "...bgg........", "..b...g.......", ".g............",
)
SMALL = {
    "Weapons": (".....wL", "....wLd", "...wLd.", "g.wLd..", ".ggd...", ".bg....", "b..g..."),
    "Bodywear": ("LL...LL", "LLLLLLd", "L.LLL.d", "..LLd..", "..ggg..", "..LLd..", ".LLLLd."),
    "Helmets": ("...p...", "..LLL..", ".LLLLd.", ".LkkkL.", ".LLLLd.", ".LLgLd.", "..Lgd.."),
    "Fragments": ("...w...", "..wLl..", ".wLLLl.", "wLLLLLl", ".dLLLd.", "..dLd..", "...d..."),
}
EMBLEMS = {"Weapons": SWORD, "Bodywear": ARMOR, "Helmets": HELMET, "Fragments": GEM}


def emblem(category, tint, small=False):
    """Return (pixels, width, height) for a piece of gear in its rarity color."""
    art = (SMALL if small else EMBLEMS).get(category, SMALL["Weapons"] if small else SWORD)
    palette = (("L", tint), ("l", mix(tint, (255, 255, 255), .38)), ("w", mix(tint, (255, 255, 255), .7)), ("d", dim(tint, .62)),
               ("D", dim(tint, .45)), ("g", BRASS), ("b", WOOD), ("p", (206, 74, 92)), ("k", (24, 24, 32)))
    return bake(art, palette), max(map(len, art)), len(art)


# ---------------------------------------------------------------- backdrops

BIOMES = {
    "Goblin": ((20, 30, 46), (62, 92, 86), (40, 66, 60), (28, 48, 44), (58, 78, 46), (38, 52, 36)),
    "Orc": ((44, 26, 36), (134, 76, 56), (86, 52, 48), (62, 38, 38), (108, 74, 52), (72, 48, 40)),
    "Troll": ((14, 20, 28), (34, 52, 60), (30, 44, 52), (22, 32, 40), (56, 68, 70), (36, 46, 50)),
    "Dragon": ((34, 16, 26), (140, 56, 40), (78, 34, 38), (52, 24, 30), (84, 54, 50), (50, 32, 36)),
    "Dark Knight": ((16, 18, 38), (60, 58, 102), (44, 44, 76), (30, 30, 54), (74, 74, 96), (46, 46, 66)),
    "Necromancer": ((16, 16, 30), (56, 66, 82), (40, 46, 62), (28, 32, 46), (58, 70, 62), (38, 46, 46)),
    "Ancient Dragon": ((38, 34, 62), (206, 138, 104), (112, 84, 104), (76, 58, 82), (128, 104, 92), (82, 66, 70)),
    "mushrooms": ((18, 14, 36), (74, 52, 96), (52, 42, 82), (34, 28, 60), (62, 74, 82), (34, 42, 56)),
    "halls": ((8, 18, 32), (40, 92, 116), (28, 62, 84), (18, 42, 62), (44, 96, 112), (16, 44, 64)),
    "vaults": ((20, 14, 40), (96, 82, 148), (68, 56, 116), (42, 34, 80), (92, 82, 128), (44, 38, 76)),
    "Camp": ((12, 16, 34), (38, 50, 78), (26, 36, 54), (18, 26, 40), (46, 58, 48), (30, 38, 36)),
}
PINE = ("...#...", "..###..", "..###..", ".#####.", "..###..", ".#####.", "#######", ".#####.", "#######", "...#...", "...#...")
TENT = ("....#....", "...###...", "...###...", "..##.##..", ".###.###.", ".##...##.", "###...###")
CROSS = (".#.", "###", ".#.", ".#.", ".#.")
STONE = (".##.", "####", "####", "####", "####")
PILLAR = ("#####", ".###.", ".###.", ".###.", ".###.", ".###.", ".###.", ".###.", "#####")
TREE = ("#...#..", ".#.#..#", "..##.#.", "...##..", "...#...", "...#...", "...#...", "..##...", "..###..")
TOWER = ("#.##.#", "######", "######", "##..##", "##..##", "######", "######", "######", "######", "######", "######", "######")


def _stamp(pixels, art, x, bottom, color):
    for dy, line in enumerate(art):
        for dx, mark in enumerate(line):
            if mark == "#":
                pixels.dot(x + dx, bottom - len(art) + dy, color)


# Where the bosses of the caves fight.
HOMES = {"Mossy": "Troll", "Goblin King": "Goblin", "Orc Warchief": "Orc", "Drummer": "Orc", "Shieldbearer": "Orc", "Brewer": "Orc", "Drum Major": "Orc", "Ember Lizard": "Dragon", "Mountain Goat": "Dragon", "Dragon Head": "Dragon", "Stone Guardian": "Ancient Dragon"}


def _tall_caps(pixels, rng, width, ground):
    """Glowing mushrooms as tall as trees, the far ones first."""
    for layer, count in ((.35, 9), (.0, 6)):
        for index in range(count):
            x, tall = round((index + rng.uniform(.15, .85)) * width / count), rng.randrange(round(ground * .32), round(ground * .72))
            cap, glow = rng.randrange(4, 9), rng.choice(((255, 132, 190), (140, 240, 200), (190, 150, 255)))
            fade = lambda color: mix(color, (44, 34, 74), .34 + layer)
            pixels.disc(x, ground - tall, cap * 2, glow, .16, soft=True)
            for y in range(tall):
                pixels.rect(x - 1 + math.sin(y * .16 + index) * .8, ground - y, 2, 1, fade((196, 184, 198)))
            for row in range(cap):
                half = cap * math.sqrt(1 - ((cap - row) / (cap + .5)) ** 2) + 1
                pixels.rect(x - half, ground - tall - cap + row, half * 2 + 1, 1, fade(mix(glow, (255, 255, 255), .3 * (1 - row / cap))))
            for spot in range(3):
                pixels.dot(x - cap / 2 + spot * cap / 2, ground - tall - rng.randrange(1, max(2, cap - 1)), (255, 246, 232), .8)


def _cut_stone(pixels, rng, width, ground):
    """Crystals from below and above, with one bright and one dark side."""
    for index in range(22):
        x, tall, wide = rng.randrange(width), rng.randrange(6, round(ground * .55)), rng.randrange(3, 7)
        tone, hanging = rng.choice(((150, 130, 230), (110, 180, 230), (220, 130, 200), (120, 210, 200))), index % 3 == 0
        tone = mix(tone, (38, 30, 72), rng.uniform(.35, .7))
        for y in range(tall if not hanging else tall // 2):
            half = wide / 2 * min(1, (tall - y) / (wide * 1.2))
            row = y if hanging else ground - y
            pixels.rect(x - half, row, max(1, half), 1, mix(tone, (255, 255, 255), .32))
            pixels.rect(x, row, max(1, half), 1, dim(tone, .8))


@lru_cache(maxsize=32)
def backdrop(name, width, height, ground):
    """Build one arena. It is cached, so callers draw on a copy."""
    name = HOMES.get(name, name)
    top, low, far, near, floor, deep = BIOMES.get(name, BIOMES["Goblin"])
    rng = random.Random(name)
    pixels = Pixels(width, height)
    for y in range(height):
        color = mix(top, low, clamp(y / ground) ** 1.6) if y < ground else mix(floor, deep, (y - ground) / max(1, height - ground))
        pixels.rows[y] = [color] * width
    if name not in ("Troll", "mushrooms", "halls", "vaults"):
        for _ in range(width // 6):
            y = rng.randrange(0, max(2, ground // 2))
            pixels.dot(rng.randrange(width), y, mix(pixels.rows[y][0], (240, 240, 255), rng.uniform(.25, .7)))
    # Two ridges from summed waves give every arena its own horizon.
    phases = [rng.uniform(0, math.tau) for _ in range(6)]

    def horizon(x, layer, base, swing):
        wave = (math.sin(x * .061 + phases[layer]) + .55 * math.sin(x * .147 + phases[layer + 2])
                + .3 * abs(math.sin(x * .33 + phases[layer + 4])))
        return round(ground * (base - swing * wave))

    if name in ("Dark Knight", "Necromancer", "Camp"):
        moon = width * .52, ground * (.28 if ground < 36 else .4)
        if width <= 126:
            # It hangs over a valley, not behind a mountain.
            free = lambda part: min(horizon(round(width * part) + dx, 0, .50, .17) for dx in range(-7, 8)) - moon[1]
            part = next((part for part in (.52, .46, .58, .4, .64, .34, .7) if free(part) > 5), max((.52, .4, .64, .3, .72), key=free))
            moon = width * part, moon[1]
        pixels.disc(*moon, 7, (190, 200, 230), .22, soft=True)
        pixels.disc(*moon, 3.3, (228, 230, 240))
        pixels.disc(moon[0] - 1, moon[1] + 1, 1, (196, 200, 216))
    if name == "Ancient Dragon":
        pixels.disc(width * .5, ground * .74, 13, (255, 214, 150), .5, soft=True)
        pixels.disc(width * .5, ground * .74, 5, (255, 232, 184))

    for layer, (color, base, swing) in enumerate(((far, .50, .17), (near, .72, .11))):
        for x in range(width):
            rise = horizon(x, layer, base, swing)
            for y in range(max(0, rise), ground):
                pixels.rows[y][x] = color if y > rise else mix(color, low, .35)

    if name in ("Goblin", "Camp"):
        for x in range(-3, width, 9):
            _stamp(pixels, PINE, x + rng.randrange(4), ground - rng.randrange(3), mix(near, (0, 0, 0), .22))
    elif name == "Orc":
        for x in (8, 52, 96):
            _stamp(pixels, TENT, x + rng.randrange(6), ground, mix(far, (222, 150, 100), .24))
        for x in range(0, width, 3):
            for y in range(ground - 4 - x % 2, ground):
                pixels.dot(x, y, (58, 38, 34))
        for x in (30, 78):
            pixels.line(x, ground - 15, x, ground, (62, 42, 36))
            for y in range(6):
                pixels.rect(x + 1, ground - 15 + y, 6 - y // 2, 1, (152, 58, 50))
    elif name == "Troll":
        for x in range(0, width, 5):
            drop = rng.randrange(2, 9)
            for y in range(drop):
                pixels.rect(x + y // 3, y, max(1, 4 - y // 2), 1, mix(near, (0, 0, 0), .35))
        for _ in range(7):
            x = rng.randrange(4, width - 6)
            glow = rng.choice(((112, 220, 210), (150, 200, 250)))
            pixels.disc(x + 1, ground - 3, 4, glow, .3, soft=True)
            pixels.rect(x, ground - 3, 3, 1, glow)
            pixels.dot(x + 1, ground - 2, (188, 196, 190))
            pixels.dot(x + 1, ground - 1, (188, 196, 190))
    elif name == "mushrooms":
        _tall_caps(pixels, rng, width, ground)
    elif name == "halls":
        for x in (10, 34, 58, 86, 112):
            _stamp(pixels, PILLAR, x + rng.randrange(-3, 4), ground, mix(near, (170, 226, 236), .16))
        for x in (24, 66, 102):
            for y in range(ground):
                pixels.rect(x + y * .3, y, 7, 1, (190, 240, 250), .1 * (1 - y / ground) + .03)
    elif name == "vaults":
        _cut_stone(pixels, rng, width, ground)
    elif name == "Dragon":
        peak = round(width * .5)
        for y in range(4, ground):
            half = 3 + (y - 4) * 1.05
            for x in range(round(peak - half), round(peak + half)):
                pixels.dot(x, y, mix(far, (0, 0, 0), .2))
        pixels.disc(peak, 4, 8, (255, 134, 70), .55, soft=True)
        for x, y in ((peak, 5), (peak + 1, 7), (peak, 9), (peak - 1, 11), (peak - 2, 13), (peak - 1, 15), (peak + 1, 17)):
            pixels.rect(x, y, 2, 2, (255, 146, 72))
        for x in range(0, width, 11):
            pixels.rect(x + rng.randrange(6), ground + 2 + rng.randrange(3), 5, 1, (232, 104, 58))
    elif name == "Dark Knight":
        for x in (6, 38, 74, 106):
            _stamp(pixels, TOWER, x, ground, mix(near, (0, 0, 0), .2))
            pixels.rect(x + 2, ground - 9, 2, 2, (244, 196, 108))
        for x in range(0, width, 4):
            pixels.rect(x, ground - 5, 2, 1, mix(near, (0, 0, 0), .2))
        pixels.rect(0, ground - 4, width, 4, mix(near, (0, 0, 0), .2))
    elif name == "Necromancer":
        for x in range(3, width, 13):
            art = rng.choice((CROSS, STONE, STONE, TREE))
            _stamp(pixels, art, x + rng.randrange(6), ground, mix(near, (128, 138, 156), .22) if art is not TREE else (24, 26, 36))
    elif name == "Ancient Dragon":
        for x in (5, 24, 90, 110):
            _stamp(pixels, PILLAR, x, ground, mix(near, (236, 202, 170), .24))

    for y in range(ground, height):
        lava = name == "Dragon" and y >= ground + 2
        if not lava:
            pixels.rows[y] = [mix(floor, deep, (y - ground) / max(1, height - ground))] * width
    for x in range(width):
        pixels.rows[ground][x] = mix(floor, (255, 255, 255), .16)
    for _ in range(width // 3):
        y = rng.randrange(ground + 1, height) if height > ground + 1 else ground
        pixels.rect(rng.randrange(width), y, rng.randrange(1, 4), 1, mix(floor, deep, rng.random()))
    return pixels


def draw_weather(pixels, condition, clock, ground):
    """Animate the encounter condition using only the clock."""
    width = pixels.width
    settings = {
        "Clear skies": (12, 1.3, -.5, (236, 238, 200), .4),
        "Momentum": (18, 34, 0, (150, 214, 255), .5),
        "Dry ground": (30, 9, -.8, (214, 180, 126), .45),
        "Crosswind": (26, 46, 3, (206, 226, 236), .45),
        "Rising heat": (30, 2, -7, (255, 150, 78), .8),
    }
    count, speed_x, speed_y, color, alpha = settings.get(condition, settings["Clear skies"])
    for index in range(count):
        x = (index * 37.7 + clock * speed_x * (.7 + index % 5 * .12)) % width
        y = (index * 13.3 + clock * speed_y * (.6 + index % 4 * .2)) % ground
        glow = alpha * (.45 + .55 * math.sin(clock * 1.7 + index * 2.1) ** 2)
        for tail in range(4 if abs(speed_x) > 20 else 1):
            pixels.dot(x - tail, y, color, glow * (1 - tail * .25))


def draw_ground(pixels, land, clock, feet):
    """What moves in the regions of the caves: spores, water and light in the crystals."""
    width = pixels.width
    if land.key == "mushrooms":
        for index in range(34):
            life = (clock * .05 * (1 + index % 3 * .4) + index * .137) % 1
            x = (index * 31.7 + 5 * math.sin(clock * .5 + index)) % width
            pixels.dot(x, feet - life * feet, ((255, 176, 220), (176, 246, 214), (222, 196, 255))[index % 3], .75 * math.sin(math.pi * life))
    elif land.key == "halls":
        top = feet - (5 if land.flooded else 0)
        for x in range(-6, width + 6, 2):
            wave = round(math.sin(x * .17 + clock * 1.3) * .8)
            if land.flooded:
                for y in range(top + wave, feet + 7):
                    pixels.rect(x, y, 2, 1, (74, 160, 190), .36 * min(1, (feet + 7 - y) / 6))
            if math.sin(x * .31 - clock * 1.1) > .45:
                pixels.rect(x, top + wave, 2, 1, (206, 246, 255), .6)
        for index in range(6):
            fall = (clock * .5 + index * .37) % 1
            pixels.dot((index * 41 + 13) % width, fall * fall * feet, (196, 238, 250), .8)
    elif land.key == "vaults":
        for index in range(12):
            glint = max(0, math.sin(clock * .9 + index * 1.9)) ** 12
            x, y = (index * 43.3 + 9) % width, 6 + (index * 17.7) % (feet - 12)
            tone = ((255, 190, 226), (190, 240, 255), (255, 244, 190))[index % 3]
            for dx, dy, soft in ((0, 0, 1), (1, 0, .5), (-1, 0, .5), (0, 1, .5), (0, -1, .5)):
                pixels.dot(x + dx, y + dy, tone, glint * soft)


def draw_fire(pixels, x, bottom, clock, size=1.0):
    """A flickering campfire or furnace flame."""
    pixels.disc(x, bottom - 4 * size, 13 * size, (255, 140, 60), .26 + .04 * math.sin(clock * 9), soft=True)
    for column in range(-4, 5):
        reach = (10 - abs(column) * 2.1) * size
        tall = reach * (.72 + .28 * math.sin(clock * 11 + column * 1.9) * math.cos(clock * 6.3 + column))
        for step in range(max(1, round(tall))):
            part = step / max(1, tall)
            pixels.dot(x + column + math.sin(clock * 7 + step * .7) * part, bottom - step,
                       mix((255, 240, 170), (240, 84, 46), clamp(part * 1.15 + abs(column) * .09)))


def draw_portrait(pixels, name, x, bottom, *, clock=0.0, alpha=1.0, light=1.0):
    art, width, height, *_ = foe(name)
    breath = round(math.sin(clock * 2.1) * .55)
    pixels.sprite(art, x, bottom - height + max(0, breath), alpha=alpha, light=light)
    if name == "Dark Knight":
        draw_weapon(pixels, x + 2, bottom - height + 15 + max(0, breath), 112, "dark", alpha=alpha)
