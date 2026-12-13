#!/usr/bin/env python3
"""Independent, deliberately simple Makruk (Thai chess) move generator.

Used to cross-check the engine's bitboard move generation (perft) and its
counting / draw rules. Board: 0..63, a1 = 0, h8 = 63.
Letters (Fairy-Stockfish): K Khun, M Met, S Khon, N Ma, R Rua, P Bia.
"""

import random
import sys

START = "rnsmksnr/8/pppppppp/8/8/PPPPPPPP/8/RNSKMSNR w - - 0 1"


def sq(f, r):
    return r * 8 + f


def fr(s):
    return s % 8, s // 8


def name(s):
    f, r = fr(s)
    return "abcdefgh"[f] + str(r + 1)


class Pos:
    def __init__(self, fen=START):
        parts = fen.split()
        self.board = [None] * 64
        r = 7
        f = 0
        for ch in parts[0]:
            if ch == "/":
                r -= 1
                f = 0
            elif ch.isdigit():
                f += int(ch)
            else:
                self.board[sq(f, r)] = ch
                f += 1
        self.white = parts[1] == "w"
        # While a count runs, the halfmove field carries the counting ply
        self.clock = int(parts[4]) if len(parts) > 4 else 0

    def fen(self):
        rows = []
        for r in range(7, -1, -1):
            row, e = "", 0
            for f in range(8):
                p = self.board[sq(f, r)]
                if p is None:
                    e += 1
                else:
                    if e:
                        row += str(e)
                        e = 0
                    row += p
            if e:
                row += str(e)
            rows.append(row)
        return "/".join(rows) + (" w" if self.white else " b") + " - - 0 1"

    @staticmethod
    def is_white(p):
        return p.isupper()

    def attacks_from(self, s, p):
        """Squares attacked by piece p standing on s."""
        f, r = fr(s)
        white = p.isupper()
        t = p.upper()
        out = []

        def step(df, dr):
            nf, nr = f + df, r + dr
            if 0 <= nf < 8 and 0 <= nr < 8:
                out.append(sq(nf, nr))

        fwd = 1 if white else -1
        if t == "P":
            step(-1, fwd)
            step(1, fwd)
        elif t == "N":
            for df, dr in ((1, 2), (2, 1), (-1, 2), (-2, 1), (1, -2), (2, -1), (-1, -2), (-2, -1)):
                step(df, dr)
        elif t == "M":
            for df, dr in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
                step(df, dr)
        elif t == "S":
            for df, dr in ((1, 1), (1, -1), (-1, 1), (-1, -1), (0, fwd)):
                step(df, dr)
        elif t == "K":
            for df in (-1, 0, 1):
                for dr in (-1, 0, 1):
                    if df or dr:
                        step(df, dr)
        elif t == "R":
            for df, dr in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nf, nr = f + df, r + dr
                while 0 <= nf < 8 and 0 <= nr < 8:
                    out.append(sq(nf, nr))
                    if self.board[sq(nf, nr)] is not None:
                        break
                    nf += df
                    nr += dr
        return out

    def attacked(self, s, by_white):
        for t in range(64):
            p = self.board[t]
            if p is not None and p.isupper() == by_white and s in self.attacks_from(t, p):
                return True
        return False

    def king(self, white):
        k = "K" if white else "k"
        return self.board.index(k)

    def in_check(self):
        return self.attacked(self.king(self.white), not self.white)

    def pseudo_moves(self):
        moves = []
        for s in range(64):
            p = self.board[s]
            if p is None or p.isupper() != self.white:
                continue
            f, r = fr(s)
            if p.upper() == "P":
                fwd = 1 if self.white else -1
                promo_rank = 5 if self.white else 2
                t = sq(f, r + fwd)
                targets = []
                if self.board[t] is None:
                    targets.append(t)
                for c in self.attacks_from(s, p):
                    q = self.board[c]
                    if q is not None and q.isupper() != self.white:
                        targets.append(c)
                for t in targets:
                    moves.append((s, t, "m" if fr(t)[1] == promo_rank else ""))
            else:
                for t in self.attacks_from(s, p):
                    q = self.board[t]
                    if q is None or q.isupper() != self.white:
                        moves.append((s, t, ""))
        return moves

    def make(self, m):
        s, t, promo = m
        undo = (s, t, self.board[s], self.board[t])
        p = self.board[s]
        self.board[t] = (("M" if self.white else "m") if promo else p)
        self.board[s] = None
        self.white = not self.white
        return undo

    def unmake(self, undo):
        s, t, p, cap = undo
        self.board[s] = p
        self.board[t] = cap
        self.white = not self.white

    def legal_moves(self):
        out = []
        for m in self.pseudo_moves():
            u = self.make(m)
            ok = not self.attacked(self.king(not self.white), self.white)
            self.unmake(u)
            if ok:
                out.append(m)
        return out


VALUES = {"N": 700, "S": 640, "R": 1120, "M": 430}


class Game:
    """A Makruk game with the full set of draw rules (independent re-implementation
    of the engine logic): counting (board's / pieces' honour), threefold
    repetition, stalemate and bare Khun vs bare Khun."""

    def __init__(self, fen=START, mode="auto"):
        self.mode = mode  # "auto" or "claim" (the engine's CountingMode)
        self.pos = Pos(fen)
        self.count_type = None  # None, "board" or "pieces"
        self.count_side = None  # True = white counts
        self.count_ply = 0
        self.count_limit = 0
        self.history = [self.key()]
        if mode == "auto":
            self.update_counting(from_fen=True)
            if self.count_type and self.pos.clock > 0:
                self.count_ply = self.pos.clock

    def key(self):
        return self.pos.fen().split(" ")[0] + (" w" if self.pos.white else " b")

    def pieces(self, white):
        return [p for p in self.pos.board if p is not None and p.isupper() == white]

    def clear_count(self):
        self.count_type, self.count_side, self.count_ply, self.count_limit = None, None, 0, 0

    def no_count_possible(self):
        b = self.pos.board
        return any(p in ("P", "p") for p in b) or sum(p is not None for p in b) == 2

    def update_counting(self, from_fen=False):
        if self.no_count_possible():
            self.clear_count()
            return
        if self.mode == "claim":
            if self.count_type:
                if len(self.pieces(not self.count_side)) == 1:
                    self.clear_count()
                else:
                    self.count_ply += 1
            return
        w, k = self.pieces(True), self.pieces(False)
        stm_white = self.pos.white
        if len(w) == 1 or len(k) == 1:
            weak_white = len(w) == 1
            if not from_fen and self.count_type == "pieces" and self.count_side == weak_white:
                self.count_ply += 1
                return
            self.begin_pieces_count(weak_white)
        else:
            if not from_fen and self.count_type == "board":
                self.count_ply += 1
                return
            mw = sum(VALUES.get(p.upper(), 0) for p in w)
            mb = sum(VALUES.get(p.upper(), 0) for p in k)
            weak_white = True if mw < mb else False if mb < mw else stm_white
            self.begin_board_count(weak_white)

    def begin_pieces_count(self, weak_white):
        strong = [p.upper() for p in self.pieces(not weak_white)]
        r, s, n = strong.count("R"), strong.count("S"), strong.count("N")
        limit = 8 if r > 1 else 16 if r == 1 else 22 if s > 1 else 32 if n > 1 else 44 if s == 1 else 64
        total = len(self.pieces(True)) + len(self.pieces(False))
        self.count_type, self.count_side, self.count_limit = "pieces", weak_white, 2 * limit
        self.count_ply = 2 * total + (self.pos.white == weak_white)

    def begin_board_count(self, weak_white):
        self.count_type, self.count_side, self.count_limit = "board", weak_white, 128
        self.count_ply = 1 if self.pos.white == weak_white else 0

    def start_count(self):
        """Claim mode "countstart" by the side to move; False if not allowed."""
        if self.mode != "claim" or self.no_count_possible():
            return False
        us = self.pos.white
        mine, theirs = self.pieces(us), self.pieces(not us)
        if len(mine) == 1:
            self.begin_pieces_count(us)
            return True

        def material(ps):
            return sum(VALUES.get(p.upper(), 0) for p in ps)

        if len(theirs) > 1 and material(mine) <= material(theirs):
            self.begin_board_count(us)
            return True
        return False

    def stop_count(self):
        """Claim mode "countstop" by the counting side; False if not allowed."""
        if self.mode != "claim" or not self.count_type or self.count_side != self.pos.white:
            return False
        self.clear_count()
        return True

    def play(self, m):
        self.pos.make(m)
        self.update_counting()
        self.history.append(self.key())

    def result(self):
        """None if the game goes on, else (score for white, reason)."""
        moves = self.pos.legal_moves()
        if not moves:
            if self.pos.in_check():
                return (0.0 if self.pos.white else 1.0), "checkmate"
            return 0.5, "stalemate"
        if sum(p is not None for p in self.pos.board) == 2:
            return 0.5, "bare Khuns"
        if self.count_limit and self.count_ply > self.count_limit:
            return 0.5, f"{self.count_type} honour count exhausted"
        if self.history.count(self.history[-1]) >= 3:
            return 0.5, "threefold repetition"
        return None


def perft(pos, depth):
    if depth == 0:
        return 1
    moves = pos.legal_moves()
    if depth == 1:
        return len(moves)
    n = 0
    for m in moves:
        u = pos.make(m)
        n += perft(pos, depth - 1)
        pos.unmake(u)
    return n


def uci(m):
    return name(m[0]) + name(m[1]) + m[2]


def random_positions(count, seed, max_plies=160):
    """Positions from random games, biased towards captures so that endgames,
    promotions and lone-Khun positions show up."""
    rng = random.Random(seed)
    out = []
    while len(out) < count:
        pos = Pos()
        plies = rng.randint(1, max_plies)
        for _ in range(plies):
            moves = pos.legal_moves()
            if not moves:
                break
            caps = [m for m in moves if pos.board[m[1]] is not None]
            m = rng.choice(caps) if caps and rng.random() < 0.6 else rng.choice(moves)
            pos.make(m)
            pieces = sum(p is not None for p in pos.board)
            if pieces <= 2:
                break
        if sum(p is not None for p in pos.board) > 2:
            out.append(pos.fen())
    return out


if __name__ == "__main__":
    if sys.argv[1] == "perft":
        print(perft(Pos(" ".join(sys.argv[3:]) or START), int(sys.argv[2])))
    elif sys.argv[1] == "random":
        for f in random_positions(int(sys.argv[2]), int(sys.argv[3])):
            print(f)
