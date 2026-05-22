# G73 to Explicit G1 Converter

Small helper script to post-process drilling code and replace `G73` canned cycles with explicit `G0`/`G1` moves.

## Why

Some controllers/simulators do not support `G73` consistently. This script expands each `G73` line into regular linear moves so the toolpath is explicit.

## What `G73` Parameters Mean (here)

The script reads these words from each `G73` line:

- `X`, `Y`: hole location
- `Z`: final depth
- `Q`: peck increment
- `R`: retract plane
- `F`: drill feedrate

For each peck, it:

1. feeds deeper by `Q` (until `Z`),
2. rapids back by `--chip-break` distance,
3. repeats until final depth,
4. rapids to `R` at the end of the hole.

## Requirements

- Python 3.8+

## Usage

```bash
python3 g73_to_g1.py input.nc output.nc
python3 g73_to_g1.py input.nc output.nc --chip-break 0.5
```

### Example

```bash
python3 g73_to_g1.py case-parts.nc case-parts-expanded.nc
```

## Notes

- Original `G73` lines are preserved as **comments only**, for traceability:
  - `(expanded from: G73 X... Y... Z... Q... R... F...)`
- The original input file is never modified; output is written to a new file.
- Units follow the source program (`G20`/`G21`), so `Q`, `R`, `Z`, and `--chip-break` are in your active program units.
- If a `G73` line is missing required words (`Z`, `Q`, `R`, or feed), that line is left unchanged.
