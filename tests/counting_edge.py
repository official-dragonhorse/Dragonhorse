#!/usr/bin/env python3
"""Hand-written edge cases of the Makruk counting rules. Every expected value is
checked against both the engine and the referee in makruk_ref.py.

  python3 counting_edge.py ENGINE
"""
import re
import subprocess
import sys

import makruk_ref as R

ENGINE = sys.argv[1]
RE = re.compile(r"Counting: (board's|pieces') honour, counted by (white|black), count (\d+) of (\d+)")
checks = failures = 0


def check(label, got, want):
    global checks, failures
    checks += 1
    if got != want:
        failures += 1
        print(f"FAIL {label}: got {got!r}, want {want!r}")


def run(commands):
    """Feed commands to a fresh engine and return everything it prints."""
    p = subprocess.run([ENGINE], input="\n".join(commands + ["quit"]) + "\n",
                       capture_output=True, text=True, timeout=60)
    return p.stdout


def position(fen, moves):
    base = "startpos" if fen is None else "fen " + fen
    return "position " + base + (" moves " + " ".join(moves) if moves else "")


def engine_state(fen, moves, mode):
    out = run([f"setoption name CountingMode value {mode}", position(fen, moves), "d"])
    m = RE.search(out)
    if not m:
        return None
    kind = "board" if m.group(1).startswith("board") else "pieces"
    return kind, m.group(2), int(m.group(3)), int(m.group(4))


def referee(fen, moves, mode):
    g = R.Game(fen or R.START, mode=mode)
    for token in moves:
        if token in ("countstart", "countstop"):
            if not (g.start_count() if token == "countstart" else g.stop_count()):
                return g, token
        else:
            g.play({R.uci(m): m for m in g.pos.legal_moves()}[token])
    return g, None


def state(label, fen, moves, want, mode="auto"):
    """want: None or (kind, counting colour, count, limit)."""
    moves = moves.split()
    g, rejected = referee(fen, moves, mode)
    ref = None if not g.count_type else (g.count_type, "white" if g.count_side else "black",
                                         g.count_ply // 2, g.count_limit // 2)
    check(label + " [referee]", (rejected, ref), (None, want))
    check(label + " [engine]", engine_state(fen, moves, mode), want)


def illegal(label, fen, moves, mode="claim"):
    moves = moves.split()
    check(label + " [referee]", referee(fen, moves, mode)[1] is not None, True)
    out = run([f"setoption name CountingMode value {mode}", position(fen, moves)])
    check(label + " [engine]", "Illegal counting command" in out, True)


def search(label, fen, want_score, want_move=None, moves="", mode="auto", depth=8):
    """want_score: "cp 0" or "mate N" from the side to move."""
    out = run_search([f"setoption name CountingMode value {mode}", position(fen, moves.split())],
                     depth)
    scores = re.findall(r" score (cp -?\d+|mate -?\d+)", out)
    check(label + " score", scores[-1] if scores else None, want_score)
    if want_move:
        best = re.search(r"bestmove (\S+)", out)
        check(label + " bestmove", best and best.group(1), want_move)


def run_search(commands, depth):
    p = subprocess.Popen([ENGINE], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    p.stdin.write("\n".join(commands + [f"go depth {depth}"]) + "\n")
    p.stdin.flush()
    out = []
    for line in p.stdout:
        out.append(line)
        if line.startswith("bestmove"):
            break
    p.stdin.write("quit\n")
    p.stdin.close()
    p.wait(timeout=60)
    return "".join(out)


def result(label, fen, moves, want, mode="auto"):
    g, rejected = referee(fen, moves.split(), mode)
    res = g.result()
    check(label + " [referee result]", (rejected, res and res[1]), (None, want))


check("engine name", "id name Dragonhorse NNUE\n" in run(["uci"]), True)

# --- board's honour -> pieces' honour -------------------------------------
BOARD = "4k3/8/8/R2m4/8/8/8/3K4 w - - 0 1"
state("board count before the last black piece falls", BOARD, "", ("board", "black", 0, 64))
state("changes to pieces' honour, from pieces + 1", BOARD, "a5d5", ("pieces", "black", 3, 16))
state("first announced number", BOARD, "a5d5 e8e7", ("pieces", "black", 4, 16))

# --- captures during a count ----------------------------------------------
TWO_RUA = "8/8/8/3k4/3R4/8/8/R2K4 b - - 0 1"
state("two Rua: limit 8", TWO_RUA, "", ("pieces", "black", 4, 8))
state("limit stays after a Rua is captured", TWO_RUA, "d5d4", ("pieces", "black", 5, 8))
CAP = "4k3/3r4/7m/8/8/8/3R4/3K1N2 w - - 0 1"
state("board count goes on across captures", CAP, "d2d7 e8d7", ("board", "black", 1, 64))
state("bare Khuns end the count", "8/8/8/3k4/3R4/8/8/3K4 b - - 0 1", "d5d4", None)

# --- mate on the last move -------------------------------------------------
# One Rua: limit 16. halfmove 32 = black has just announced 16.
LAST = "k7/8/1K6/8/8/8/8/7R w - - 32 40"
state("final number announced", LAST, "", ("pieces", "black", 16, 16))
result("mate on the last move wins", LAST, "h1h8", "checkmate")
result("any other last move draws", LAST, "h1h2", "pieces honour count exhausted")
search("engine finds the last-move mate", LAST, "mate 1", "h1h8")
TWO_MOVER = "k7/8/2K5/8/8/8/8/7R w - - {} 40"
search("mate in 2 that still fits the count", TWO_MOVER.format(30), "mate 2")
search("mate in 2 that comes one move late", TWO_MOVER.format(32), "cp 0")

# --- the count starts at or above the limit ---------------------------------
EIGHT = "4k3/8/8/8/8/8/8/RNMKSN1R b - - 0 1"
state("8 pieces, limit 8", EIGHT, "", ("pieces", "black", 8, 8))
result("drawn at once", EIGHT, "", "pieces honour count exhausted")
search("drawn for the engine too", EIGHT, "cp 0")
SEVEN = "4k3/8/8/8/8/8/8/RNMK1N1R b - - 0 1"
state("7 pieces, limit 8", SEVEN, "", ("pieces", "black", 7, 8))
result("one move to announce", SEVEN, "", None)
result("drawn after the reply", SEVEN, "e8e7 d1e2", "pieces honour count exhausted")

# --- CountingMode claim ------------------------------------------------------
LONE = "4k3/8/8/8/8/8/8/R2K4 w - - 0 1"
state("nothing starts by itself", LONE, "d1d2 e8e7", None, "claim")
state("auto would have counted", LONE, "d1d2 e8e7", ("pieces", "black", 4, 16))
state("countstart, then the first move", LONE, "d1d2 countstart e8e7",
      ("pieces", "black", 4, 16), "claim")
state("the count runs on", LONE, "d1d2 countstart e8e7 d2d3 e7e6",
      ("pieces", "black", 5, 16), "claim")
state("countstop", LONE, "d1d2 countstart e8e7 d2d3 countstop e7e6", None, "claim")
state("restart from pieces + 1", LONE,
      "d1d2 countstart e8e7 d2d3 countstop e7e6 d3d4 countstart e6f5",
      ("pieces", "black", 4, 16), "claim")
result("no draw without a claim", EIGHT, "", None, "claim")
result("claiming at the limit draws", EIGHT, "countstart", "pieces honour count exhausted", "claim")
search("search sees the claimed draw", EIGHT, "cp 0", moves="countstart", mode="claim")

MET = "4k3/3m4/8/8/8/8/8/R2K4 w - - 0 1"
SEQ = "d1d2 countstart e8e7 a1a7 e7f6 a7d7"
state("board's honour claimed", MET, "d1d2 countstart e8e7", ("board", "black", 1, 64), "claim")
state("board count survives becoming a lone Khun", MET, SEQ, ("board", "black", 2, 64), "claim")
state("countstart again switches to pieces' honour", MET, SEQ + " countstart f6f5",
      ("pieces", "black", 4, 16), "claim")
EQUAL = "3rk3/8/8/8/8/8/8/3RK3 w - - 0 1"
state("equal material may count", EQUAL, "countstart", ("board", "white", 0, 64), "claim")
state("count lapses when the counter faces a lone Khun", EQUAL, "countstart d1d8", None, "claim")

illegal("stronger side cannot count", LONE, "countstart")
illegal("no count with Bia on the board", None, "countstart")
illegal("only the counting side stops", LONE, "d1d2 countstart e8e7 countstop")
illegal("nothing to stop", LONE, "countstop")
illegal("auto mode takes no commands", LONE, "d1d2 countstart", mode="auto")

print(f"{checks} checks, {failures} failures")
sys.exit(1 if failures else 0)
