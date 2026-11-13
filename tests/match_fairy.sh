#!/bin/bash
# Makruk-Stockfish (embedded net) vs Fairy-Stockfish (makruk NNUE), refereed by
# Makruk-Stockfish/tests/makruk_match.py, games split over parallel processes.
#
#   bash external/match_fairy.sh <games> "<go limit>"     e.g. 200 "nodes 20000" | 200 "movetime 100"
#   OURS_NET=path.nnue  use another network for our engine (default: the embedded one)
#   FAIRY=path          Fairy-Stockfish binary   (default: <workspace>/external/Fairy-Stockfish/src/stockfish)
#   FAIRY_NET=path      its makruk network       (default: <workspace>/external/nets/makruk-a8c621e24a8c.nnue,
#                       from https://fairy-stockfish.github.io/nnue/)
# <workspace> is the folder that holds this repository.
set -euo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
ROOT="$(cd "$REPO/.." && pwd)"
games=$1; limit=$2
PROCS=${PROCS:-$(getconf _NPROCESSORS_ONLN)}
ours="$REPO/src/stockfish"
fairy="${FAIRY:-$ROOT/external/Fairy-Stockfish/src/stockfish}"
fnet="${FAIRY_NET:-$ROOT/external/nets/makruk-a8c621e24a8c.nnue}"
for f in "$ours" "$fairy" "$fnet"; do [ -e "$f" ] || { echo "missing $f (see the header of this script)"; exit 1; }; done
opt1=(); [ -n "${OURS_NET:-}" ] && opt1=(--opt1 "EvalFile=$(cd "$(dirname "$OURS_NET")" && pwd)/$(basename "$OURS_NET")")
case "$limit" in
  nodes*) lim=(--nodes "${limit#nodes }") ;;
  movetime*) lim=(--movetime "${limit#movetime }") ;;
esac
logs=$(mktemp -d)
pairs=$(( (games + 1) / 2 )); p=$PROCS; [ "$p" -gt "$pairs" ] && p=$pairs
for i in $(seq 1 "$p"); do
  n=$(( pairs / p )); [ "$i" -le $(( pairs % p )) ] && n=$(( n + 1 ))
  python3 "$REPO/tests/makruk_match.py" --engine1 "$ours" ${opt1[@]+"${opt1[@]}"} \
    --engine2 "$fairy" --opt2 "UCI_Variant=makruk" --opt2 "EvalFile=$fnet" \
    --games $(( 2 * n )) "${lim[@]}" --random-plies 8 --seed $(( 100 + i )) > "$logs/m_$i.txt" 2>&1 &
done
wait
grep -h -E "Error|illegal|died" "$logs"/m_*.txt | head -3 || true
cat "$logs"/m_*.txt | awk '/^endings:/ {sub(/^endings: /, ""); e = e $0 " "} END {print "endings:", e}'
cat "$logs"/m_*.txt | awk -v lim="$limit" '
  /^engine1 \+/ { w += substr($2, 2); d += substr($3, 2); l += substr($4, 2) }
  END {
    n = w + d + l; if (n == 0) { print "no games finished"; exit 1 }
    s = (w + d / 2) / n; p = s < 0.001 ? 0.001 : (s > 0.999 ? 0.999 : s)
    # 95% interval from the per-game score variance
    v = (w + d / 4) / n - s * s; se = sqrt(v / n); lo = s - 1.96 * se; hi = s + 1.96 * se
    if (lo < 0.001) lo = 0.001; if (lo > 0.999) lo = 0.999; if (hi < 0.001) hi = 0.001; if (hi > 0.999) hi = 0.999
    printf "Makruk-SF vs Fairy-SF (%s): +%d =%d -%d  score %.1f%%  Elo %+.0f  (95%%: %+.0f .. %+.0f, %d games)\n",
      lim, w, d, l, 100 * s, -400 * log(1 / p - 1) / log(10), -400 * log(1 / lo - 1) / log(10), -400 * log(1 / hi - 1) / log(10), n
  }'
echo "logs: $logs"
