#!/usr/bin/env python3
"""Engine-vs-engine Makruk matches refereed by the independent rules in
makruk_ref.py (every move is checked for legality, results are decided by
the referee, including the counting rules).

  python3 makruk_match.py --engine1 PATH [--opt1 Name=Value ...] \
      --engine2 PATH [--opt2 Name=Value ...] --games 100 --nodes 20000
  (or --movetime MS). Openings: random_plies random moves, each played twice
  with colours reversed.
"""

import argparse
import math
import os
import random
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import makruk_ref as R  # noqa: E402


class Engine:
    def __init__(self, path, options):
        self.p = subprocess.Popen([path], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.DEVNULL, text=True, bufsize=1)
        self.send("uci")
        self.wait("uciok")
        for o in options:
            name, value = o.split("=", 1)
            self.send(f"setoption name {name} value {value}")
        self.send("isready")
        self.wait("readyok")

    def send(self, s):
        self.p.stdin.write(s + "\n")
        self.p.stdin.flush()

    def wait(self, token):
        while True:
            line = self.p.stdout.readline()
            if not line:
                raise RuntimeError("engine died")
            if line.startswith(token):
                return line

    def bestmove(self, moves, limit):
        self.send("position startpos" + (" moves " + " ".join(moves) if moves else ""))
        self.send("go " + limit)
        return self.wait("bestmove").split()[1]

    def newgame(self):
        self.send("ucinewgame")
        self.send("isready")
        self.wait("readyok")

    def quit(self):
        self.send("quit")
        self.p.wait()


def play(e_white, e_black, opening, limit):
    g = R.Game()
    moves = []
    for m in opening:
        g.play(m)
        moves.append(R.uci(m))
    for e in (e_white, e_black):
        e.newgame()
    while True:
        res = g.result()
        if res:
            return res[0], res[1], len(moves)
        if len(moves) >= 600:
            return 0.5, "move limit", len(moves)
        eng = e_white if g.pos.white else e_black
        bm = eng.bestmove(moves, limit)
        legal = {R.uci(m): m for m in g.pos.legal_moves()}
        # accept "e5e6" for "e5e6m"
        legal.update({k[:4]: v for k, v in legal.items() if len(k) == 5})
        if bm not in legal:
            raise RuntimeError(f"illegal move {bm} in {g.pos.fen()} after {' '.join(moves)}")
        g.play(legal[bm])
        moves.append(R.uci(legal[bm]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine1", required=True)
    ap.add_argument("--engine2", required=True)
    ap.add_argument("--opt1", action="append", default=[])
    ap.add_argument("--opt2", action="append", default=[])
    ap.add_argument("--games", type=int, default=20)
    ap.add_argument("--nodes", type=int)
    ap.add_argument("--movetime", type=int)
    ap.add_argument("--random-plies", type=int, default=6)
    ap.add_argument("--seed", type=int, default=1)
    args = ap.parse_args()
    limit = f"nodes {args.nodes}" if args.nodes else f"movetime {args.movetime or 100}"

    rng = random.Random(args.seed)
    e1 = Engine(args.engine1, args.opt1)
    e2 = Engine(args.engine2, args.opt2)
    score, reasons = 0.0, {}
    w = d = l = 0
    for i in range(args.games):
        if i % 2 == 0:
            g = R.Game()
            opening = []
            for _ in range(args.random_plies):
                m = rng.choice(g.pos.legal_moves())
                g.play(m)
                opening.append(m)
        white, black = (e1, e2) if i % 2 == 0 else (e2, e1)
        res, why, n = play(white, black, opening, limit)
        s1 = res if i % 2 == 0 else 1 - res
        score += s1
        w += s1 == 1
        d += s1 == 0.5
        l += s1 == 0
        reasons[why] = reasons.get(why, 0) + 1
        print(f"game {i+1}: engine1 {'white' if i % 2 == 0 else 'black'} {s1} ({why}, {n} plies)", flush=True)
    e1.quit()
    e2.quit()
    n = args.games
    p = min(max(score / n, 1e-3), 1 - 1e-3)
    elo = -400 * math.log10(1 / p - 1)
    print(f"engine1 +{w} ={d} -{l}  score {score}/{n} ({100*score/n:.1f}%)  Elo {elo:+.0f}")
    print("endings:", reasons)


if __name__ == "__main__":
    main()
