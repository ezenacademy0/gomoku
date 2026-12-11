# Can stock Rapfi choose a legal Pro / Long Pro third stone?

**Yes, as an externally enforced opening restriction.** This was a two-position probe of the unchanged opponent, not a game against the candidate. No win, completed game, or 20-second acceptance result is reported here.

## Opponent and two observations

- Stable release [250615](https://github.com/dotb1ue/rapfi/releases/tag/250615), source `1be1551ced57e38d53ed58f6d74bf6f8b4bdc230`, Linux x86-64 AVX512-VNNI executable (version 0.43.01).
- Binary SHA-256 `b1e313a98d8c6d683ecd6e0b2c1f976aee9f643636b20fead44ff89453567801`; bundled unmodified config `32b9180c91247541d399ceef62906d5ffeb48e34eb5f261612987633820d5d3c`. Standard neural weights `mix9svqstandard_bs15.bin.lz4`, SHA-256 `84334f5db96f45b3e36ebdde06d2259d878ae1eb347b7cf74574ac908b8d9e7d`; loading that filename was observed in both processes. See [opponent setup](rapfi.md).
- 15×15, zero-based coordinates, black center (7,7); white at (8,7); black to play. In separate cold processes at full skill, one thread and **150 ms nominal** with **4,000 ms wall guard**:

| Case | Forbidden black-third points | Stock Rapfi's own reply | Chebyshev distance from center | Wall time observed |
|---|---|---|---:|---:|
| Pro | Center 5×5 inclusive, x,y=5…9 | 10,6 | 3 | 303 ms |
| Long Pro | Center 7×7 inclusive, x,y=4…10 | 11,6 | 4 | 252 ms |

Both replies arrived within the diagnostic guard; neither met a 150 ms hard response clock. Initialization/model loading was not subtracted. Search diagnostics reported `OptiTime 108ms | MaxTime 120ms` in both. Coordinates are observations, not required deterministic results.

## Reproduce the third-move request

Keep the executable in the official release directory, with its weights and config. Start a fresh process, issue `START 15`, wait for `OK`, then send the following lines. For Pro let R=2; for Long Pro use R=3.

```text
INFO rule 1
INFO strength 100
INFO timeout_match 0
INFO timeout_turn 150
INFO thread_num 1
INFO pondering 0
INFO caution_factor 5
YXBLOCK
<one x,y line for every x=7-R..7+R and y=7-R..7+R, inclusive>
DONE
BOARD
7,7,1
8,7,2
DONE
```

The angle-bracket line is pseudocode. Generate all mask lines (including occupied center points) before transmitting DONE; do not substitute a predetermined legal move. Ignore informational MESSAGE lines; reject an ERROR, a timeout, occupied cell or an out-of-mask violation. `max(abs(x-7),abs(y-7)) > R` is the check. The referee does not need separate searches to score all third-move candidates: Rapfi performs its own search with illegal roots excluded.

## Clearing state and scope

The probe sent `YXBLOCKRESET` then `RESTART` and observed `OK`, then ended. To **continue a game** after receiving the legal third stone, do not restart it: clear the mask using `YXBLOCKRESET` and send `INFO caution_factor 3` to restore the released config's original candidate mode, `square3_line4`. Send those before any later search. This restoration is source/config-verified; no following turn with the restored range was measured in this probe. If using another release or a customized config, determine its original range rather than assuming 3.

Under [protocol source lines 312–340](https://github.com/dotb1ue/rapfi/blob/1be1551ced57e38d53ed58f6d74bf6f8b4bdc230/Rapfi/command/gomocup.cpp#L312-L340), caution 5=FULL_BOARD and 3=SQUARE3_LINE4. Changing mode rebuilds the board from the move history and clears search state. [Lines 674–706](https://github.com/dotb1ue/rapfi/blob/1be1551ced57e38d53ed58f6d74bf6f8b4bdc230/Rapfi/command/gomocup.cpp#L674-L706) collect the YXBLOCK points and [dispatch lines 1304–1306](https://github.com/dotb1ue/rapfi/blob/1be1551ced57e38d53ed58f6d74bf6f8b4bdc230/Rapfi/command/gomocup.cpp#L1304-L1306) clear them. The [search thread](https://github.com/dotb1ue/rapfi/blob/1be1551ced57e38d53ed58f6d74bf6f8b4bdc230/Rapfi/search/searchthread.cpp#L333-L391) filters blocked root moves even in the candidate fallback; normal move ordering, pruning and symmetry handling still apply. This does not turn `Pro` or `Long Pro` into native named protocol rule IDs and does not verify all other aspects of a complete match.
