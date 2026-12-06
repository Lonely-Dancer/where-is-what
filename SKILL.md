---
name: where-is-what
description: Work out and check WHERE things are across several pictures of one scene - plans, photos, renders, AI-generated images, 3D views. Use when the user gives views of a scene and asks to draw or build it from another angle; when a picture or 3D model "does not match the plan", an object is "in the wrong place", "too big", "too long", "facing the wrong way", mirrored, or a route has the wrong shape; when comparing a render or generated image with a plan or reference photo; or when place words like "left", "behind", "lower" can be read two ways. Method - same numbered labels and one direction cross on every view, sizes measured in a shared unit with dimension lines, views shown side by side with a two-column table. Not for style, colour or image quality.
license: MIT
compatibility: Script needs Python 3 and Pillow
metadata:
  version: "0.2"
---

# Where is what: a place cheat sheet

## What this is for

Understanding and checking place. Two jobs, one method:

- **Compare.** A plan, a 3D model or a reference photo says where things must be; a picture drawn by an AI, or a 3D scene someone built, shows where they ended up. Find the differences without arguing in words.
- **Carry over.** The person gives one or several views of a scene and wants it drawn or built from another angle. First work out where everything stands, then place it in the new view.

Words about place fail: "left of the house" depends on where you stand, and "a bit too long" is not a number. So: the same labels on every view, the same cross of directions, the same measurements, two columns side by side.

**The eye comes first; the lines back it up.** You always start by looking: that is how you understand a picture at all, and for a simple scene a look is enough. Labels and the cross make what you saw sayable. Dimension lines and the table are for when the eye is not enough: the result came out wrong, two rounds of words did not fix it, the person and you see it differently, or the sizes matter (a building, a plan to follow). Then stop estimating and draw the lines.

## Steps

0. **Tell the person, and ask what they want.** One line: "I am using the "where is what" cheat sheet: I will number the objects on every view, put a direction cross, and measure where things stand and how big they are." Then ask, unless they already said: which views are the truth (plan, photo, model), what exactly to compare or measure, and what to draw at the end, from where. They decide the scope; do not measure everything by default. In a run with nobody to ask, state your assumption and go on.
1. **Collect every view** the person gave: plan, photos, renders, generated pictures. Four views means four labelled sheets.
2. **Get coordinates and check them.** For each object read its outline in pixels of the image (origin top-left, y down): by eye on a zoomed crop, or with a detection or segmentation tool if you have one. Run `cheatsheet.py mark`, then LOOK at the marked image zoomed in. An outline that is off its object is fixed before anything is measured. Coordinates typed by eye and never looked at are a guess.
3. **Same labels on every view.** Number every object, letter every stretch of route, on each view. Object 3 is object 3 everywhere. `cheatsheet.py check a.json b.json ...` catches labels that drifted.
4. **Same direction cross on every view** (see "Direction cross").
5. **Show the labelled views to the person and get a yes.** Keep the label dictionary in one file in the project; do not renumber without the person.
6. **Look, then measure what needs it.** Read the scene by eye first and say what you see in labels. Measure with lines (see "What to measure") what the person asked about, what came out wrong, and what you are not sure of, on every view where it shows. Draw the dimension lines. Make the two-column table (`cheatsheet.py measure`).
7. **Then act**: write the fix request, or draw / build the new view. Sizes and places come from the table, not from impression.
8. **Show the result labelled, next to the source view, on one sheet** (`cheatsheet.py sheet`). Never ask "is this right?" with a bare picture: the person has nothing to point at.
9. **Measure the result again.** Repeat until the columns agree or the person stops you. After three rounds with the same method, change the method.

Throughout: talk in labels and numbers ("the ramp is on segment C, east of object 1, one road width too narrow"). If a place word can be read two ways, say at once "I don't understand, show me the number on the map". Do not guess and do not act silently on a guess.

## What to measure

Pick what bears on the question; all of it only for a full audit.

| # | Measure | Trust on an angled view? |
|---|---|---|
| 1 | Count: objects, floors, openings; extra and missing | yes |
| 2 | Order along a route: from A to D, what is left, what is right, in what order | yes |
| 3 | Touching or apart | yes |
| 4 | Side by the cross: "the garage is east of house 1" | only a clear difference (opposite or adjacent side), not a fine angle |
| 5 | Route: number of turns and which way, start, end, dead ends, extra branches | yes |
| 6 | Mirrored or turned: read three labels that are not in one line, clockwise; reversed order = mirrored | yes |
| 7 | Levels: what is higher, lower, by how many floors | yes |
| 8 | Turn: long side along the neighbour or across; which label the open side faces | roughly |
| 9 | Size: length, width, height | only with the conditions below |
| 10 | Gap to a neighbour, in units | only with the conditions below |
| 11 | Own proportion, length to width | plan against plan only; on an angled view it can change twofold |

Use two or three neighbours that are certainly right. One neighbour may itself be drawn wrong.

## Sizes: when the numbers can be trusted

- **A shared unit, not pixels.** Something present on both views with a known or fixed size: road width, a door (about 2 m), a car (about 4.5 m), a floor (about 3 m), a floor tile. Write "garage length = 4.2 road widths = 14.7 m". A unit shorter than about 100 px gives errors above 10 % from pixel noise alone: pick a bigger one.
- **Flat views (plan, top-down, elevation):** sizes compare directly. Tolerance about 5 %.
- **Angled views (photo, perspective render):** things farther from the camera look smaller, and a line running away from the camera shrinks along its own length. So a length may be compared with a unit only when both lie at about the same distance from the camera, run in the same direction, and do not run away from the camera. Then the tolerance is 10-15 %. Outside these conditions do not report a size from the picture at all: say "cannot be measured on this view" and use the checks marked "yes" above.
- **Better than any rule: get a flat view.** If the scene exists in 3D (or can be rebuilt as simple blocks), render it from straight above and measure there. In 3D every size is exact; this skill works best there. For a photo or a generated picture, give the script four shared ground points (see "Anchors" under "Script") and it flattens the view itself.
- **The person may set the tolerance.** Ask once if the job needs tighter.
- **Draw the dimension lines** on both views: same lines, same colours, a tick at each end, the number on the line, a hidden part dashed. The person sees what was measured and can say "you measured the wrong edge".
- **Do not check yourself against yourself.** If an object was placed by copying its position from the picture, its matching the picture proves nothing. Place objects from real sizes and neighbours; "where it lands in the picture" is a separate column that is only compared.
- **A known-size object also checks the camera.** If a wheel or a tile comes out half its real size, the assumed viewpoint is wrong. Check the viewpoint before the objects.
- **Holes and pits: top rim only.** Legs, poles and handles stay out of an object's size.
- **Tiny things (under about 30 px): no percentages.** Check side, order and count.
- **Numbers do not see "standing on the ground".** Look at each object's foot with your eyes: floating or sunken passes every measurement.
- **A plan has no heights.** Before drawing a side view, add heights: a low object behind a tall one will be hidden.

## Direction cross

Four arms with letters, one arm marked as the main one. The cross belongs to the scene, not to the viewer: it lies on the ground in one fixed spot and turns with the scene when the viewpoint changes. Left, right, behind, in front change with the viewpoint; the arms of the cross do not.

- True north is not required. If the plan has north, use N, E, S, W. If not, name the arms once ("N = toward the pool") and keep them.
- **Finding it on another view:** take two objects whose relation is known ("house 2 is north of house 1"); the main arm points from one to the other.
- **Carrying an object to another view:** read its place off the cross on the first view ("two steps east of the wheelbarrow, north side of the terrace"), find the cross on the new view, count from it.
- A view whose cross disagrees with the plan is turned or mirrored: check this first (row 6 of the table).

## Label rules

- Digits for objects. Letters for stretches of a route and for areas (a terrace, a lawn). Dimension lines get their own letters that are used for nothing else, and never the letters of the cross.
- A line along the centre of a route shows direction; an arrowhead shows which way it runs. An outline shows shape and size; a label alone shows only position.
- Never a pair that differs only by case (`g` and `G`): it cannot be told apart when spoken. The script refuses such a file.
- One label, one thing, on every view. Hidden behind something on one view: mark it "hidden", not "missing"; the label is not reused.
- Many alike (20 windows): label the disputed ones, check the rest as a count and a spacing.
- Every marked image carries its legend strip, so it can be read without the conversation.

## Working with a drawing AI

- The clean image goes to the drawing AI without marks on it. The labelled sheet is separate.
- A hand-made schematic is for talking with the person. A drawing AI reads it literally (an outline becomes an oval plaza). Give it the real references: plan and model views from several sides, close crops, plus words with labels and numbers.
- **Fix request, one line per error, numbers from the table:** "Object 3 (garage): must touch house 1 on its east side and be 3.6 road widths long; yours is 5.5 road widths long and one road width away from house 1. Everything else stays as it is."
- **Self-check trick.** When its picture disagrees with the plan, ask it to stop generating and draw the cheat sheet with its own hand: the same marks and dimension lines, same colours, on a copy of the plan and on a copy of its own picture (with code, not a new generation), side by side; then list every disagreement. Correct that list, have it confirm, only then let it draw. Template: `prompts/self_check.md`. Used in one real job, not measured.
- **The plan is the law.** A result that departs from the plan is a defect. Do not suggest keeping it because it looks nicer.
- **Experimental:** when three rounds of words still give the wrong shape, paint the correct shapes as flat grey blocks onto the image, sized by the measurements, then ask the AI to render over the blocks. Not yet proven by a result.

## When it does not fit

- **No plan.** Take the best view as the truth and label it; or build the plan with the person from two or three facts ("the garage touches house 1", "the gate faces the street").
- **Views with different crop or shape.** The unit must be visible on both; if it is cut off on one, pick another.
- **Rooms.** Unit: a door, a tile. Cross: name the arms by walls ("N = the window wall").
- **Screens and mock-ups.** No ground and no cross: use labels, count, order, alignment and sizes in a shared unit (a button height).
- **Video.** Name the frame that was checked; the others are not.
- **A new generation.** New picture, new labels, new check; the label dictionary stays.
- **Cannot be measured** (no known-size object, strong fish-eye, everything running away from the camera): say so, and check count, order, side and touching only.
- **The person disagrees with a label or a number.** They are right about what they meant: fix the label or re-measure the edge they point at.

## Script

`scripts/cheatsheet.py` (Python 3, Pillow). Data format and all options: `references/data_format.md`.

```
python scripts/cheatsheet.py mark examples/plan.json        # marked image with legend strip
python scripts/cheatsheet.py check plan.json result.json    # same labels, same names on all views
python scripts/cheatsheet.py measure plan.json result.json  # two-column table
python scripts/cheatsheet.py sheet out.jpg a.jpg b.jpg --titles Plan Result
python scripts/cheatsheet.py demo                           # rebuilds the neutral example
```

`measure` compares what the data files carry: dimension lines, proportions, turn, sides by the cross, and each object's position. It prints what it did not check; count, order, touching, route, levels and "standing on the ground" are always checked by you. Exit code 1 means differences were found, 2 means bad input.

**Anchors make an angled view measurable.** Mark four or more points on the ground that are visible on both views (corners of the plot, of a slab, of a road) as `"anchors"` in both data files. `measure` then maps the second view into the first one's frame and compares there, so sizes and positions are honest for everything that lies on the ground. Without shared anchors it warns and treats both views as flat. Tall things are still distorted: measure them at their foot.

## Done when

- The person was told the skill is in use and said what to compare and what to draw.
- Every view in use carries the same labels and the cross, the marks were looked at zoomed in, and `check` passes.
- What the person asked about was measured on each view, in a shared unit, with dimension lines drawn; anything that could not be measured was named as such.
- The result was shown labelled next to the source view, and each difference was named by label and number.
