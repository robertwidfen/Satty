#!/usr/bin/env python3
"""Demo recorded with assets/recorder.py on 2026-11-21 00:31.

Replay: .venv/bin/python assets/usage.py [--offset DX DY] [--speed F] [--max-pause S] [--delay S]
Edit freely: remove mistakes, adjust waits, coordinates or texts; see replay.py.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from replay import *  # noqa: E402,F403

type_text("b")
# brush wave centered under "Brush" (x 728), on y 417 like the line and arrow;
# the drawn stroke ends ~6 px before the last point (smoothing), so the points
# span 687..775 for a visible 685..772
drag(
    [
        (0.00, 687, 430),
        (0.29, 708, 407),
        (0.34, 715, 404),
        (0.38, 720, 404),
        (0.39, 720, 406),
        (0.41, 724, 407),
        (0.47, 733, 419),
        (0.53, 737, 428),
        (0.59, 741, 428),
        (0.63, 745, 424),
        (0.68, 752, 422),
        (0.71, 754, 420),
        (0.76, 761, 419),
        (0.80, 766, 415),
        (0.88, 772, 414),
        (0.95, 773, 416),
        (1.13, 775, 416),
    ]
)
# straight segments with Shift over "Brush" at y 362 like the line and arrow above
move([(0.00, 775, 416), (0.20, 687, 392)])
drag(
    [
        (0.00, 687, 392),
        (0.20, 687, 362),
        "-shift",
        "+shift",
        (0.40, 769, 362),
        "-shift",
        "+shift",
        (0.60, 769, 392),
    ],
    mods=["shift"],
)
type_text("l")
move([(0.00, 769, 392), (0.20, 831, 426)])
# as wide as the line above
drag([(0.00, 831, 426), (0.20, 918, 408)])
move([(0.00, 918, 408), (0.20, 831, 362)])
drag([(0.00, 831, 362), (0.20, 918, 362)], mods=["shift"])
type_text("a")
move([(0.00, 918, 362), (0.20, 980, 362)])
drag([(0.00, 980, 362), (0.20, 1080, 362)], mods=["shift"])
type_text("f")
move([(0.00, 1080, 362), (0.20, 1080, 417)])
drag([(0.00, 1080, 417), (0.20, 980, 417)], mods=["shift"])
type_text("h")
move([(0.00, 980, 417), (0.20, 1130, 389)])
drag([(0.00, 1130, 389), (0.20, 1226, 388)], mods=["shift"])
type_text("g")
move([(0.00, 1226, 388), (0.20, 1237, 429)])
# 11 px left and right of the text highlight, 11 px above it and below "Block"
drag([(0.00, 1237, 429), (0.20, 1119, 363)])
type_text("r")
type_text("k")
# Rectangles and ellipses share their boxes: the ellipse touches the sides
# of the rectangle. An ellipse is dragged along the rectangle inside it,
# whose corners lie on the ellipse, i.e. its box shrunk by sqrt(2).
# Rectangle / Ellipse: box 667,447 - 792,531 around the two text lines
move([(0.00, 1119, 363), (0.20, 667, 447)])
drag([(0.00, 667, 447), (0.20, 792, 531)])
type_text("e")
move([(0.00, 792, 531), (0.20, 685, 459)])
drag([(0.00, 685, 459), (0.20, 774, 519)])
# Square / Circle (Ctrl): box 832,447 - 916,531
type_text("r")
move([(0.00, 774, 519), (0.20, 832, 447)])
drag([(0.00, 832, 447), (0.20, 916, 531)], mods=["ctrl"])
type_text("e")
move([(0.00, 916, 531), (0.20, 844, 459)])
drag([(0.00, 844, 459), (0.20, 904, 519)], mods=["ctrl"])
# Centered (Alt): dragged from 1025,489, the center of the boxes on the left,
# so that the top and bottom edges match theirs
type_text("r")
move([(0.00, 904, 519), (0.20, 1025, 489)])
drag([(0.00, 1025, 489), (0.20, 1081, 531)], mods=["alt"])
type_text("e")
move([(0.00, 1081, 531), (0.20, 1025, 489)])
drag([(0.00, 1025, 489), (0.20, 1065, 519)], mods=["alt"])
# With Aspect (Shift): 112x84, exactly 4:3
type_text("r")
move([(0.00, 1065, 519), (0.20, 1128, 447)])
drag([(0.00, 1128, 447), (0.20, 1240, 531)], mods=["shift"])
type_text("u")
drag([(0.00, 672, 573), (0.20, 763, 603)])
type_text("i")
move([(0.00, 763, 603), (0.20, 856, 603)])
drag([(0.00, 856, 603), (0.20, 759, 577)])
key("f", mods=["shift"])
move([(0.00, 759, 577), (0.20, 951, 597)])
drag([(0.00, 951, 597), (0.20, 878, 574)])
type_text("x")
move([(0.00, 878, 574), (0.20, 1128, 599)])
drag([(0.00, 1128, 599), (0.20, 969, 576)])
key("x", mods=["shift"])
move([(0.00, 969, 576), (0.20, 1259, 600)])
drag([(0.00, 1259, 600), (0.20, 1124, 574)])
type_text("m")
# markers, text and image vertically centered on the text line at y 632
move([(0.00, 1124, 574), (0.20, 761, 634)])
click(761, 634)
move([(0.00, 761, 634), (0.20, 797, 634)])
click(797, 634, mods=["alt"])
type_text("k")
move([(0.00, 797, 634), (0.20, 833, 634)])
click(833, 634)
move([(0.00, 833, 634), (0.20, 869, 634)])
click(869, 634, mods=["alt"])
type_text("t")
# the click sets the bottom of the text box, about 2 px below the baseline;
# so the text stands on the baseline of the line, at y 639
move([(0.00, 869, 634), (0.20, 991, 640)])
click(991, 640)
type_text("Text")
hotkey("ctrl", "Return")
type_text("o")
drag([(0.00, 1153, 614), (0.20, 1218, 652)])
wait_window()  # the file dialog opens after the drag
# wait(0.1)  # maybe faster
type_text("satty")
move([(0.00, 994, 704), (0.20, 816, 480)])
double_click(816, 480)

# activate pointer tool
wait(0.1)
click(759, 624)
type_text("v")
wait(0.1)

# now posiition and style of markers
# horizontal drags only, so the markers stay centered on the text line;
# marker 1 to the left edge of the screenshotq
drag([(0.00, 759, 624), (0.20, 666, 622)])
# marker 2, enlarged later, centered between "Marker" and marker 3
move([(0.00, 666, 624), (0.20, 797, 632)])
drag([(0.00, 797, 632), (0.20, 779, 632)])
type_text("2")
wait(0.3)
type_text("-")
wait(0.3)
type_text(".")
wait(0.3)
type_text(",")
wait(0.3)
type_text("f")
wait(0.3)
type_text("k")
wait(0.3)
type_text("f")
wait(0.3)
move([(0.00, 786, 640), (0.20, 774, 668)])
drag([(0.00, 774, 668), (0.20, 772, 699)])
wait(0.3)
move([(0.00, 772, 699), (0.20, 775, 672)])
drag([(0.00, 775, 672), (0.20, 778, 648)])
wait(0.3)
move([(0.00, 778, 648), (0.20, 812, 633)])
drag([(0.00, 812, 633), (0.20, 914, 638)])
wait(0.3)
move([(0.00, 914, 638), (0.20, 816, 633)])
drag([(0.00, 816, 633), (0.20, 721, 637)])
wait(0.3)


# now chnage the rectangle
click(796, 524)
type_text("2")
wait(0.3)
type_text("-")
wait(0.3)
type_text(".")
wait(0.3)
type_text(",")
wait(0.3)
move([(0.00, 788, 533), (0.20, 1059, 830)])
click(1059, 830, duration=1.30)
key("Return")
wait(0.3)
move([(0.00, 1059, 830), (0.20, 1311, 827)])
click(1311, 827)
wait(0.3)
move([(0.00, 1058, 822), (0.20, 837, 822)])
click(837, 822)
wait(0.3)

# spotlight and lensblur on the circle (center 874,489, radius 42): like the
# ellipse they are dragged along the square whose corners lie on the circle,
# from the center with Alt, i.e. by 42 / sqrt(2) = 30 in both directions
type_text("s")
drag([(0.00, 874, 489), (0.20, 904, 519)], mods=["alt"])
wait(1.0)
hotkey("ctrl", "z")
hotkey("shift", "u")
drag([(0.00, 874, 489), (0.20, 904, 519)], mods=["alt"])
wait(1.0)
hotkey("ctrl", "z")

# change highlght level and color
click(1176, 426)
type_text("2")
wait(0.30)
type_text("-")
wait(0.30)
type_text(",")
wait(0.30)
key("Delete")
wait(0.30)
hotkey("ctrl", "z")

# caps style of arrow
click(1050, 414)
wait(0.30)
type_text("k")
wait(0.30)
type_text("k")
wait(0.30)
type_text("f")
wait(0.30)
type_text("k")
wait(0.30)
type_text("f")
key("Escape")

# now crop and copy and insert
type_text("c")
drag([(0.00, 818, 431), (0.20, 932, 547)])
hotkey("ctrl", "c")
wait(0.3)
hotkey("ctrl", "z")
wait(0.3)
hotkey("ctrl", "v")
wait(0.3)
move([(0.00, 932, 547), (0.20, 945, 492)])
drag([(0.00, 945, 492), (0.20, 1230, 657)])
wait(0.3)
hotkey("ctrl", "z")
hotkey("ctrl", "z")

# make line strait - change arrow
click(911, 406)
move([(0.00, 911, 406), (0.20, 917, 403)])
drag([(0.00, 917, 403), (0.20, 914, 422)], mods=["shift"])
move([(0.00, 914, 422), (0.20, 999, 408)])
click(999, 408)
move([(0.00, 999, 408), (0.20, 1080, 414)])
drag([(0.00, 1080, 414), "+shift", (0.20, 976, 358)])

# resize centered ellipse and rectangle
click(1019, 523)
move([(0.00, 1019, 523), (0.20, 1023, 528)])
drag([(0.00, 1023, 528), (0.20, 1024, 507)])
move([(0.00, 1024, 507), (0.20, 1028, 523)])
click(1028, 523)
drag([(0.00, 1025, 526), (0.20, 1028, 507)])
key("Escape")