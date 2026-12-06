Measure: A = plan.json, B = result.json, tolerance 15 %.
B rectified to A's frame from 4 anchors (max residual 0.0 px)
Position tolerance 0.5 U (unit dim).
Turn tolerance 20 deg.
Sides are read from the 2D direction of the cross; on an angled view they are approximate.

| Check | Item | A | B | Diff | Verdict |
|---|---|---|---|---|---|
| dim | U | 3.5 m | 3.5 m | +0.0 % | OK |
| dim | L | 3.6 U = 12.7 m | 5.5 U = 19.1 m | +50.0 % | MISMATCH |
| dim | V | 2.5 U = 8.8 m | 2.5 U = 8.8 m | +0.0 % | OK |
| dim | G | 2.8 U = 9.7 m | 3.9 U = 13.7 m | +41.0 % | MISMATCH |
| proportion | 1 Main house | 1.50 | 1.50 | +0.0 % | OK |
| proportion | 2 Guest house | 1.43 | 1.43 | +0.0 % | OK |
| proportion | 3 Garage | 1.45 | 2.18 | +50.0 % | MISMATCH |
| proportion | 5 Pond | 1.43 | 1.43 | +0.0 % | OK |
| proportion | T Terrace | 1.00 | 1.00 | +0.0 % | OK |
| position | 1 Main house | - | shift 0.0 U |  | OK |
| position | 2 Guest house | - | shift 2.1 U (SE) |  | MISMATCH |
| position | 3 Garage | - | shift 1.8 U (SW) |  | MISMATCH |
| position | 5 Pond | - | shift 0.0 U |  | OK |
| position | T Terrace | - | shift 0.0 U |  | OK |
| position | 4 Gate | - | shift 0.0 U |  | OK |
| turn | 1 Main house | 0 deg | 0 deg | 0 deg | OK |
| turn | 2 Guest house | 0 deg | 0 deg | 0 deg | OK |
| turn | 3 Garage | 0 deg | 0 deg | 0 deg | OK |
| side | 1 Main house from T | E | E |  | SAME |
| side | 1 Main house from 5 | W | W |  | SAME |
| side | 2 Guest house from 5 | S | S |  | SAME |
| side | 2 Guest house from 1 | SE | SE |  | SAME |
| side | 3 Garage from T | SW | SW |  | SAME |
| side | 3 Garage from 4 | NE | NE |  | SAME |
| side | 4 Gate from T | SW | SW |  | SAME |

25 rows: 20 OK, 5 MISMATCH or DIFFERENT

Not checked by this tool: count, order along the route, touching, route shape, levels, standing on the ground.
- objects with only a point 'at' (no outline), no proportion or turn: 4 Gate
- turn skipped, no clear long side (proportion under 1.2 or a round shape): 5 Pond, T Terrace
- route shape of paths is not measured (only presence): A Driveway, lower part, B Driveway, middle part, C Driveway, upper part, D Footpath
