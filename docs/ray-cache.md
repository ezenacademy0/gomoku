# Reversible directional pattern cache

The C++ candidate caches each empty-point pattern from the Black and White perspectives, with board edges encoded as blocked. Playing or undoing one stone changes one ternary digit in at most 32 point/direction pairs. Pattern scores, win/referee rules, ordering and search policy are unchanged. An equal wall-clock search may nevertheless visit more nodes and return a different move.

Run `make test` for 320,360 generated scalar-code comparisons, including corners, board size changes, both colors and multi-step undo. For a fixed-work A/B check, build the same `tests/ray_ab_probe.cpp` against the parent and changed source trees separately, for example:

```sh
g++ -O3 -std=c++17 -I"$TREE/src" tests/ray_ab_probe.cpp "$TREE/src/board.cpp" -o /tmp/ray-probe
/tmp/ray-probe
```

Compare the three exact checksums (`order`, `eval`, `updates`), not the volatile timer. The 48 shallow fixed-depth scores and candidate-order digests matched in the development comparison. In three runs the 384-operation candidate-generation loop took about 1.33–1.37 ms before vs 0.43–0.45 ms after on the same development host; these are measurements of a microkernel, not overall engine speed or playing strength. No match wins follow from this optimization.
