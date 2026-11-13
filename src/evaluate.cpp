/*
  Stockfish, a UCI chess playing engine derived from Glaurung 2.1
  Copyright (C) 2004-2026 The Stockfish developers (see AUTHORS file)

  Stockfish is free software: you can redistribute it and/or modify
  it under the terms of the GNU General Public License as published by
  the Free Software Foundation, either version 3 of the License, or
  (at your option) any later version.

  Stockfish is distributed in the hope that it will be useful,
  but WITHOUT ANY WARRANTY; without even the implied warranty of
  MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
  GNU General Public License for more details.

  You should have received a copy of the GNU General Public License
  along with this program.  If not, see <http://www.gnu.org/licenses/>.
*/

#include "evaluate.h"

#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdlib>
#include <iomanip>
#include <iostream>
#include <memory>
#include <sstream>

#include "attacks.h"
#include "bitboard.h"
#include "misc.h"
#include "nnue/network.h"
#include "nnue/nnue_misc.h"
#include "position.h"
#include "types.h"
#include "uci.h"
#include "nnue/nnue_accumulator.h"

namespace Stockfish {

namespace {

// Distance of a square from the board centre (0..3)
int centre_distance(Square s) {
    const int f = file_of(s), r = rank_of(s);
    return std::max(std::max(3 - f, f - 4), std::max(3 - r, r - 4));
}

int king_distance(Square a, Square b) {
    return std::max(std::abs(file_of(a) - file_of(b)), std::abs(rank_of(a) - rank_of(b)));
}

// Score of one side's pieces, from that side's point of view
int side_score(const Position& pos, Color us, int phase) {

    const Color them  = ~us;
    const auto  occ   = pos.pieces();
    int         score = pos.non_pawn_material(us) + PawnValue * pos.count<PAWN>(us);

    for (Bitboard b = pos.pieces(us, PAWN); b;)
    {
        const Square s  = pop_lsb(b);
        const int    rr = relative_rank(us, s);  // 2 (start) .. 4 (one step from promotion)
        score += 12 * (rr - 2) * (rr - 1) + (centre_distance(s) <= 1 ? 8 : 0);
    }

    for (Bitboard b = pos.pieces(us, KNIGHT); b;)
        score += 22 - 9 * centre_distance(pop_lsb(b));

    for (Bitboard b = pos.pieces(us, BISHOP); b;)
    {
        const Square s = pop_lsb(b);
        score += 14 - 5 * centre_distance(s) + 3 * std::min(int(relative_rank(us, s)), 4);
    }

    for (Bitboard b = pos.pieces(us, QUEEN); b;)
        score += 10 - 4 * centre_distance(pop_lsb(b));

    for (Bitboard b = pos.pieces(us, ROOK); b;)
    {
        const Square s = pop_lsb(b);
        score += 4 * popcount(Attacks::attacks_bb<ROOK>(s, occ) & ~pos.pieces(us));
        if (!(file_bb(s) & pos.pieces(PAWN)))
            score += 20;
    }

    // Khun: sheltered in the middlegame, central in the endgame
    const Square ksq = pos.square<KING>(us);
    const int    mg  = -12 * std::min(int(relative_rank(us, ksq)), 3);
    const int    eg  = 24 - 10 * centre_distance(ksq);
    score += (mg * phase + eg * (24 - phase)) / 24;

    // Mop-up: drive a lone enemy Khun to the edge and approach it
    if (pos.count<ALL_PIECES>(them) == 1 && pos.count<ALL_PIECES>(us) > 1)
    {
        const Square theirK = pos.square<KING>(them);
        score += 40 * centre_distance(theirK) + 20 * (7 - king_distance(ksq, theirK)) + 200;
    }

    return score;
}

}  // namespace

// Simple handcrafted Makruk evaluation (material, piece placement, mop-up),
// from the point of view of the side to move. Used to bootstrap training data
// generation when no NNUE network is available.
Value Eval::simple_eval(const Position& pos) {

    const Color us = pos.side_to_move();

    // Game phase from the officers left on the board: 24 at the start, 0 when bare
    const int phase = std::min(24, 2 * pos.count<ROOK>() + pos.count<KNIGHT>() + pos.count<BISHOP>()
                                     + pos.count<QUEEN>() / 2 + pos.count<ROOK>());

    int v = side_score(pos, us, phase) - side_score(pos, ~us, phase) + 20;

    // Without Bia a lone Met or Ma (or Khon) usually cannot win: scale down
    for (Color c : {us, ~us})
        if (!pos.count<PAWN>(c) && !pos.count<ROOK>(c)
            && pos.non_pawn_material(c) - pos.non_pawn_material(~c) < KnightValue + QueenValue
            && (c == us ? v > 0 : v < 0))
            v /= 4;

    // Damp down the evaluation linearly while a count runs out
    v -= v * pos.rule50_count() / 199;

    return std::clamp(v, VALUE_TB_LOSS_IN_MAX_PLY + 1, VALUE_TB_WIN_IN_MAX_PLY - 1);
}

// Evaluate is the evaluator for the outer world. It returns a static evaluation
// of the position from the point of view of the side to move.
Value Eval::evaluate(const Eval::NNUE::Network&     network,
                     const Position&                pos,
                     Eval::NNUE::AccumulatorStack&  accumulators,
                     Eval::NNUE::AccumulatorCaches& caches,
                     int                            optimism) {

    assert(!pos.checkers());

    if (!network.is_usable())
        return simple_eval(pos);

    auto [psqt, positional] = network.evaluate(pos, accumulators, caches);

    Value nnue = psqt + positional;

    // Blend optimism and eval with nnue complexity
    int nnueComplexity = std::abs(psqt - positional);
    optimism += optimism * i64(nnueComplexity) / 476;
    nnue -= nnue * i64(nnueComplexity) / 18236;

    int material = 534 * pos.count<PAWN>() + pos.non_pawn_material();
    int v        = nnue + (nnue * i64(material) + optimism * i64(7675)) / 91000;

    // Damp down the evaluation linearly when shuffling
    v -= v * pos.rule50_count() / 199;

    // Guarantee evaluation does not hit the tablebase range
    v = std::clamp(v, VALUE_TB_LOSS_IN_MAX_PLY + 1, VALUE_TB_WIN_IN_MAX_PLY - 1);

    return v;
}

// Like evaluate(), but instead of returning a value, it returns
// a string (suitable for outputting to stdout) that contains the detailed
// descriptions and values of each evaluation term. Useful for debugging.
// Trace scores are from white's point of view
std::string Eval::trace(Position& pos, const Eval::NNUE::Network& network) {

    if (pos.checkers())
        return "Final evaluation: none (in check)";

    if (!network.is_usable())
    {
        Value v = simple_eval(pos);
        v       = pos.side_to_move() == WHITE ? v : -v;
        std::stringstream ss;
        ss << std::showpoint << std::showpos << std::fixed << std::setprecision(2);
        ss << "Handcrafted evaluation " << 0.01 * UCIEngine::to_cp(v, pos)
           << " (white side, no NNUE network loaded)";
        return ss.str();
    }

    auto accumulators = std::make_unique<Eval::NNUE::AccumulatorStack>();
    auto caches       = std::make_unique<Eval::NNUE::AccumulatorCaches>(network);

    std::stringstream ss;
    ss << std::showpoint << std::noshowpos << std::fixed << std::setprecision(2);
    ss << '\n' << NNUE::trace(pos, network, *caches) << '\n';

    ss << std::showpoint << std::showpos << std::fixed << std::setprecision(2) << std::setw(15);

    auto [psqt, positional] = network.evaluate(pos, *accumulators, *caches);
    Value v                 = psqt + positional;
    ss << "NNUE evaluation          " << v << " (side to move, internal units)\n";
    v = pos.side_to_move() == WHITE ? v : -v;
    ss << "NNUE evaluation        " << 0.01 * UCIEngine::to_cp(v, pos) << " (white side)\n";

    v = evaluate(network, pos, *accumulators, *caches, VALUE_ZERO);
    v = pos.side_to_move() == WHITE ? v : -v;

    ss << "Final evaluation      ";
    ss << 0.01 * UCIEngine::to_cp(v, pos) << " (white side)";
    ss << " [with scaled NNUE, ...]\n";

    return ss.str();
}

}  // namespace Stockfish
