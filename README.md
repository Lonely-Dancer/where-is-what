# Where is what

A skill for Claude Code and other AI assistants (it also works as plain instructions for ChatGPT, Gemini and the like). It works out **where things are across several pictures of one scene** (plans, photos, renders, generated images, 3D views) and finds **what a drawing AI or a 3D model got wrong about place**: position, size, direction, shape of a route. It measures instead of arguing in words. Two uses: compare a result with its plan, and carry a scene over to a new viewpoint.

![Plan and result, both labelled and measured, on one sheet](examples/compare.jpg)

## The problem

"Move it left, behind the house, and make it a bit shorter." Left from where? Behind for whom? Shorter by how much? A person and an AI can both be sure and mean opposite things, and a round of image generation is wasted each time.

## The method

1. Put the **same labels on every view**: digits for objects, letters for parts of a route.
2. Put the **same direction cross** on every view (N, E, S, W or any four names). It belongs to the scene, not to the viewer.
3. **If something does not match, measure it on both views**: length, width, height, gap to two or three neighbours, side by the cross, turn, order along the route. Count in a shared unit (road width, a door, a tile), with dimension lines drawn on both.
4. Put the numbers in two columns: plan and picture. Where they disagree is the error.
5. Show every result **labelled, next to the plan, on one sheet**.
6. If a place word is unclear, say "I don't understand, show me the number" at once.
7. When a drawing AI keeps getting the layout wrong, make it draw the cheat sheet itself, on its own picture and on the plan, and list the differences.

Full rules: [SKILL.md](SKILL.md). Prompt for step 7: [prompts/self_check.md](prompts/self_check.md).

## Who it is for

The files are written for an AI assistant (Claude Code or any agent that reads `SKILL.md`). It helps the people who work with such an assistant on pictures where place matters: architects and visualisers, 3D artists, video editors who mix real footage with generated frames, builders and designers explaining a site or a room. The method itself (numbers, cross, shared unit, two columns) works by hand as well.

## Works with

- **Claude Code** (tested here): install as a skill, see below. Claude loads it by itself when a task is about where things are in a picture.
- **Other agents that read `SKILL.md`** (Codex, Cursor and others using the open Agent Skills format): put the same folder where that agent keeps its skills. Not tested.
- **ChatGPT, Gemini and other chat assistants:** there is no folder to install. Paste the text of `SKILL.md` into the chat, a project or custom instructions, and attach your pictures; if the assistant can run Python, give it `scripts/cheatsheet.py` as well. Only the self-check prompt (`prompts/self_check.md`) has been tried with ChatGPT.
- **By hand:** the method needs no AI at all. Number the objects, draw the cross, measure in a shared unit, put two columns side by side.

## Install

```
git clone https://github.com/Lonely-Dancer/where-is-what ~/.claude/skills/where-is-what
pip install pillow
```

Or copy this folder into your skills folder by hand. The script needs Python 3 and Pillow.

## Try it

```
python scripts/cheatsheet.py demo
```

This rebuilds the neutral example in `examples/`: a plan, a "result" with deliberate mistakes, both labelled, the comparison sheet above and the table [examples/measure.md](examples/measure.md).

Your own scene. The smallest data file (pixels of the image, origin top-left):

```json
{
  "image": "my_plan.png",
  "objects": [
    {"id": "1", "name": "House",  "outline": [[420,200],[660,200],[660,360],[420,360]]},
    {"id": "2", "name": "Garage", "outline": [[210,420],[340,420],[340,510],[210,510]]}
  ]
}
```

All fields (routes, cross, dimension lines, anchors): [references/data_format.md](references/data_format.md). Read the coordinates on a zoomed crop, run `mark`, look at the marked image and correct them. Then

```
python scripts/cheatsheet.py mark my_plan.json
python scripts/cheatsheet.py check my_plan.json my_result.json
python scripts/cheatsheet.py measure my_plan.json my_result.json
python scripts/cheatsheet.py sheet compare.jpg my_plan_marked.jpg my_result_marked.jpg --titles Plan Result
```

## Status

Version 0.2. What has and has not been tried:

- **Tried, one scene.** A phone photo of a building site (17 objects) was labelled and measured, rebuilt as simple 3D blocks, then rendered from the side and from above with the same labels and cross. The size check found 11 of the 17 first-round shapes wrong and showed the assumed camera height was wrong (2.95 m, not 1.5 m). A prediction made from the top view (what is left and right of a reference object, what is nearer) matched the side view in 15 rows of 15; both views came from the same 3D scene, so this shows the labels and the cross carry over between views, not that the 3D scene is right. The photos of that scene are private and are not in this repo.
- **Used in one real job, not measured:** checking pictures from a drawing AI against a site plan, and the self-check prompt.
- **Not tested:** how often the checks give false alarms; the script's flattening of an angled view from four ground points on real photos (it is exact on the synthetic example only); rooms, screens, video.
- **Experimental:** the "grey blockout, then render" fallback.
- **Limits by design:** coordinates are entered by the assistant or the person and must be checked by eye on the marked image; there is no automatic object detection. Sizes read from an angled view are unreliable unless the view is rectified from shared ground points or the scene is measured from above; SKILL.md says when a size may be reported and when not.

Test cases and corrections are welcome: open an issue with the two pictures and what went wrong.

## Related work

The parts are known; this skill puts them into one hand-run workflow for checking a picture against a plan and carrying a scene between views.

- Set-of-Mark prompting (Yang et al., 2023): numbered marks on image regions so a model can refer to them.
- Visual Sketchpad (Hu et al., 2024): the model draws helper lines with code and reasons over its own sketch.
- Reference objects as units for spatial questions (for example SpatialPrompt, 2024).
- Automatic layout checks for generated images with object detectors (VISOR, T2I-CompBench).
- Single-view metrology and ground-plane rectification from photogrammetry.

---

# Где что стоит

Скилл для ИИ-помощников. Находит, **где рисующий ИИ или 3D-модель ошиблись с местом** (положение, размер, направление, форма дороги): картинка меряется по плану, а не обсуждается словами.

## Беда

«Сдвинь левее, за дом, и сделай покороче». Левее откуда? За домом для кого? Короче на сколько? Человек и ИИ оба уверены и понимают наоборот; каждый раз заход генерации уходит впустую.

## Способ

1. На всех видах **одни и те же метки**: цифры для объектов, буквы для участков пути.
2. На всех видах **один и тот же крестик направлений** (С, В, Ю, З или любые четыре названия). Он привязан к месту, а не к смотрящему.
3. **Что-то не сходится: мерить на обоих видах.** Длина, ширина, высота, зазор до двух-трёх соседей, сторона по крестику, поворот, порядок вдоль дороги. Считать в общей мерке (ширина дороги, дверь, плитка), размерные линии начертить на обоих.
4. Цифры в два столбика: план и картинка. Где расходятся, там ошибка.
5. Любой результат показывается **с метками, рядом с планом, на одном листе**.
6. Слово про место непонятно: сразу сказать «не понимаю, покажи номер».
7. Рисующий ИИ упорно ошибается: пусть сам начертит шпаргалку на своей картинке и на плане и перечислит расхождения.

Все правила: [SKILL.md](SKILL.md). Текст запроса для шага 7: [prompts/self_check.md](prompts/self_check.md).

## Кому пригодится

Файлы написаны для ИИ-помощника (Claude Code или любой агент, который читает `SKILL.md`). Польза тем, кто работает с таким помощником над картинками, где важно место: архитекторам и визуализаторам, 3D-моделлерам, монтажёрам, которые мешают настоящую съёмку с нарисованными кадрами, строителям и дизайнерам. Сам способ (номера, крестик, общая мерка, два столбика) годится и для работы руками.

## С чем работает

- **Claude Code** (проверено): ставится как скилл, Claude сам включает его, когда задача про то, где что стоит на картинке.
- **Другие агенты, которые читают `SKILL.md`** (Codex, Cursor и подобные): та же папка, в их папку скиллов. Не проверено.
- **ChatGPT, Gemini и другие чаты:** папку поставить некуда. Вставить текст `SKILL.md` в чат, проект или настройки и приложить картинки; если помощник умеет запускать Python, дать ему и `scripts/cheatsheet.py`. С ChatGPT опробован только запрос самопроверки (`prompts/self_check.md`).
- **Руками:** способ работает и без ИИ.

## Установка

```
git clone https://github.com/Lonely-Dancer/where-is-what ~/.claude/skills/where-is-what
pip install pillow
```

Или скопировать папку в папку скиллов вручную. Скрипту нужны Python 3 и Pillow.

## Проба

```
python scripts/cheatsheet.py demo
```

Соберёт пример в `examples/`: план, «результат» с нарочными ошибками, оба с метками, лист сравнения и таблицу замеров.

## Состояние

Версия 0.2. Опробован на одной сцене (фото стройки, 17 предметов: разметка, замер, сборка простыми 3D-блоками, виды сбоку и сверху с теми же метками). Сверка картинок рисующего ИИ с планом применялась в одной настоящей работе, но не измерялась. Не проверено: ложные тревоги, комнаты, экраны, видео. Координаты вводит помощник или человек и проверяет глазами; автоматического поиска объектов нет. Размеры на виде под углом ненадёжны без выпрямления по общим точкам на земле. Подробно: английский раздел «Status».

## License / Лицензия

See [LICENSE](LICENSE).
