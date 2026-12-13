#!/usr/bin/env python3
"""Compare the engine's Makruk counting state ('d' command) with the
independent referee in makruk_ref.py over random capture-heavy games.

  python3 counting_check.py ENGINE [GAMES] [auto|claim]

In claim mode countstart / countstop are issued at random whenever allowed."""
import random
import re
import subprocess
import sys

import makruk_ref as R

engine = sys.argv[1]
games = int(sys.argv[2]) if len(sys.argv) > 2 else 100
mode = sys.argv[3] if len(sys.argv) > 3 else "auto"
rng = random.Random(5)
p = subprocess.Popen([engine], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
RE = re.compile(r"Counting: (board's|pieces') honour, counted by (white|black), count (\d+) of (\d+)")


p.stdin.write(f"setoption name CountingMode value {mode}\n")


def engine_state(moves):
    p.stdin.write("position startpos moves " + " ".join(moves) + "\nd\nisready\n")
    p.stdin.flush()
    state = None
    while True:
        line = p.stdout.readline()
        m = RE.search(line)
        if m:
            state = ('board' if m.group(1).startswith('board') else 'pieces', m.group(2) == "white",
                     int(m.group(3)), int(m.group(4)))
        if line.startswith("readyok"):
            return state


checked = mism = endings = 0
for g in range(games):
    game = R.Game(mode=mode)
    moves = []
    while game.result() is None and len(moves) < 400:
        if mode == "claim":
            roll = rng.random()
            if roll < 0.3 and (game.count_type is None or roll < 0.03) and game.start_count():
                moves.append("countstart")
            elif roll > 0.97 and game.stop_count():
                moves.append("countstop")
            if game.result() is not None:
                break
        legal = game.pos.legal_moves()
        caps = [m for m in legal if game.pos.board[m[1]] is not None]
        m = rng.choice(caps) if caps and rng.random() < 0.5 else rng.choice(legal)
        game.play(m)
        moves.append(R.uci(m))
        ref = None if not game.count_type else (game.count_type, game.count_side, game.count_ply // 2,
                                                game.count_limit // 2)
        eng = engine_state(moves)
        checked += 1
        if ref != eng:
            mism += 1
            if mism <= 5:
                print("MISMATCH", game.pos.fen(), "ref", ref, "engine", eng, "last moves", moves[-3:])
    endings += game.count_type is not None
p.stdin.write("quit\n")
print(f"{games} games, {checked} positions compared, {mism} mismatches, {endings} games ended while counting")
