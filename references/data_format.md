# Data file format

One JSON file per view (plan, photo, render, generated picture). The script is `scripts/cheatsheet.py`
(Python 3 and Pillow; `pip install -r requirements.txt`).

## Minimal file

```json
{
  "image": "plan.png",
  "objects": [
    {"id": "1", "name": "House", "outline": [[520, 200], [820, 200], [820, 400], [520, 400]]},
    {"id": "2", "name": "Gate", "at": [160, 820]}
  ]
}
```

`python scripts/cheatsheet.py mark plan.json` writes `plan_marked.jpg` (image, labels, legend strip).

## Fields

Top level
- `image`: the picture, path relative to the JSON file (needed by `mark`; `measure` needs it only for the
  position tolerance in % of width).
- `out`: name of the marked image (default: image name + `_marked.jpg`).
- `title`: heading in the legend strip.

`objects` (digits for things; letters for areas)
- `id`: digits (`"3"`); for an area (a terrace, a lawn) a letter plus `"kind": "area"`.
- `name`: the same name for the same object in every file.
- `outline`: list of 3 or more `[x, y]` points, drawn as a closed shape. Gives size, proportion, turn.
- `at`: one `[x, y]` point, for something small or hidden. Use `outline` or `at`; areas need `outline`.
- `kind`: `"area"` draws a dashed blue outline.
- `label_at`: `[x, y]` where the label circle goes; a leader line is drawn if it is far from the object.
- `color`: `[r, g, b]`.

`paths` (letters; a stretch of route)
- `id`, `name`: as above. `points`: 2 or more `[x, y]`, drawn as a smooth curve.
- `arrow`: true draws an arrowhead at the last point. `dashed`: true draws a dashed line.
- `label_at`, `color`: as above.

`cross` (the direction cross)
- `at`: `[x, y]` centre. `main`: `[x, y]` a point the main arm points to (must differ from `at`).
- `labels`: 4 names, main arm first, then clockwise: `["N", "E", "S", "W"]`.
- `size`: arm length in px at 1280 px width (default 120). `note`: legend text, e.g. `"N = toward the pond"`.

`dims` (dimension lines)
- `id`: letters, not used for anything else and not equal to a cross label. `name`: free text.
- `a`, `b`: the two end points `[x, y]`.
- `meters`: real length of this line; makes it the unit dim (known size). Without `unit` and `meters` the
  line is shown in pixels and not compared.
- `unit`: id of the unit dim; the length is then written in that unit (`3.6 U = 12.7 m`).
- `dashed_from`: 0..1, the part of the line from this fraction on is dashed (a hidden part).
- `label_at`: `[x, y]` for the number. Default: beside the middle of the line, on the side away from the
  nearest label. `color`: `[r, g, b]`.

`anchors`
- `{"P1": [x, y], "P2": [x, y], ...}`: named points on the ground that exist in both views (corners of a plot
  or a slab). Same names in both files. Drawn as small white crosses with their names.

## Rules

- Coordinates are pixels of the image: origin top-left, x to the right, y down.
- `image` paths are relative to the JSON file.
- Object ids are digits, path / area / dim ids are letters. No two ids that differ only by case (`g`, `G`).
- A dim id may not equal a cross label of the same file (dim `W` with labels N, E, S, W is an error).
- The same id has the same name in every file; `check` reports drift.
- Anchors need 4 or more well spread points for a full correction; 2 or 3 fit scale, rotation and shift only.

## Subcommands

- `mark DATA.json`: draw the marked image with legend strip.
- `check A.json [B.json ...]`: same labels and names on all views; an id missing from one file is a warning.
- `sheet OUT.jpg IMG1 IMG2 [...] [--titles T1 T2 ...] [--height 1000]`: images side by side, same height,
  one title each (the count must match the images).
- `measure A.json B.json [--tol 15] [--ref ID] [--pos-tol N] [--turn-tol 20] [--out table.md]`: two-column table.
  - `--tol`: size and proportion tolerance in percent.
  - `--ref ID`: compare sides only against this object (default: each object against its 2 nearest neighbours).
  - `--pos-tol`: position tolerance, in unit-dim units (default 0.5) or, with no unit dim, in % of A's image width (default 3).
  - `--turn-tol`: turn tolerance in degrees (default 20).
  - `--out`: also write the table to a file.
- `demo`: rebuilds the neutral example in `examples/`. `selftest`: built-in checks.

Exit codes: 0 = fine (for `measure`: no differences), 1 = `measure` found differences (a MISMATCH or DIFFERENT row),
2 = bad input: one line `error: <file>: <what is wrong>`, no traceback.

## What `measure` compares

- Dim lengths in the shared unit; proportion (long : short side of the minimum-area rectangle).
- With 4+ shared anchors B is mapped into A's frame by a homography first; with 2-3 by a similarity (scale,
  rotation, shift). Then it also adds `position` rows (centroid shift, in the unit dim, with the direction
  by A's cross) and `turn` rows (angle of the long side; skipped for proportion under 1.2 or round shapes).
- Without shared anchors the views are treated as flat and equal in scale, and a warning says so.
- `side` rows: the side of each object against its 2 nearest neighbours (or `--ref`), by each file's cross.
- `presence` rows: an object, path or dim present in one file only.
- It does not check: count, order along the route, touching, route shape, levels, standing on the ground.
  The "Not checked" block under the table lists these and every skipped item.

## How to get coordinates

1. Open the picture zoomed on one object and read its corners (outline) or centre (`at`) in pixels, or take
   them from a detection or segmentation tool. Ground points that are in both views become anchors.
2. Run `mark`, then look at the marked image zoomed in.
3. An outline off its object, a label on the wrong thing: correct the numbers and run `mark` again.
   Measure only after the marks sit on the objects.
