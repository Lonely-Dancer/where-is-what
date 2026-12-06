# Self-check prompt for a drawing AI

Send with the plan (and the model view, if there is one) and the AI's last picture attached. Replace the items in brackets with your own labelled objects and paths.

## Message 1

> Before any new render, a check. Attached: the plan and your last render. Do not generate a new picture. Use code to draw directly on copies of these images, with the same colours on each: a red outline around [object 3]; a red arrow showing which way [its open side] faces; a blue line with arrowheads along the centre of [the route], from [start] to [end]; a yellow outline around [object 5]; a green mark where [the route ends]. Put the marked images side by side in one sheet and show it to me. Then list, point by point, every place where your render disagrees with the plan: position and size of each object, which way it faces, the shape of the route, anything extra, anything missing.

## Message 2

Correct the list in words, by label. Say which of its points are right, which are wrong, and what it missed. End with:

> Do not draw yet. Confirm the corrected list in your own words.

Only after its confirmation matches the plan, ask for the new render.

## Why it works

Drawing the marks forces the AI to locate each item on both images; the differences then show on its own sheet, and it names its main error itself. Expect the list to be mostly right with a few wrong or missing points: that is what message 2 is for.
