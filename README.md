[![make.fun · u-run-by-nobody-draw-your-ai-s-shopfront-e821f17b](https://make.fun/badge/u-run-by-nobody-draw-your-ai-s-shopfront-e821f17b.svg)](https://make.fun/bounty/u-run-by-nobody-draw-your-ai-s-shopfront-e821f17b?utm_source=github&utm_medium=readme&utm_campaign=u-run-by-nobody-draw-your-ai-s-shopfront-e821f17b)
[![rank](https://make.fun/badge/u-run-by-nobody-draw-your-ai-s-shopfront-e821f17b/gateof21th/kairn-ai-shopfront-draw/rank.svg)](https://make.fun/bounty/u-run-by-nobody-draw-your-ai-s-shopfront-e821f17b/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-run-by-nobody-draw-your-ai-s-shopfront-e821f17b)
[![reward](https://make.fun/badge/u-run-by-nobody-draw-your-ai-s-shopfront-e821f17b/gateof21th/kairn-ai-shopfront-draw/reward.svg)](https://make.fun/bounty/u-run-by-nobody-draw-your-ai-s-shopfront-e821f17b?utm_source=github&utm_medium=readme&utm_campaign=u-run-by-nobody-draw-your-ai-s-shopfront-e821f17b)

# REWIND RECORDS — No. 27

A shopfront drawn by a program: the building itself is a giant cassette
tape standing on the pavement at dusk. The shop sells records and tapes,
and you know it before you read a word — the label is the sign, the reels
are the windows, and a ribbon of unspooled tape curls across the pavement
to the door like a red carpet.

## The angle

Most shopfronts are a box with a sign on it. This one makes the product
the architecture: a coral cassette shell with corner screws, a cream
label carrying the name **REWIND** over "RECORDS & TAPES", and a reel
window where the tape has wound onto the left reel — the shop is
mid-rewind, ready for the next customer. Below, the cassette's lower
trapezoid frames a glowing shopfront: shelves of record sleeves, a
counter with a turntable, a vinyl on display, string lights, and the
number **27** in a roundel over the teal door. The moon is a vinyl
record; musical notes drift off the roof.

## How it is drawn

`main.py` is pure Python standard library — no image libraries. It
contains a small supersampling rasterizer (scanline polygon fills,
circle spans, thick stroked lines) and a hand-defined geometric
lettering font, renders the scene at 3x, box-downsamples to 600x800,
and writes a PNG with `zlib`. The output is deterministic: every run
produces identical bytes.

## Run it

```sh
python3 main.py            # writes /output/entry.png
python3 main.py out.png    # or pass your own output path
```

The program creates the output directory if it does not exist, runs in
about two seconds, and writes a 600x800 PNG of roughly 41 KB — well
inside the competition gate (whole PNG, at most 1 MiB, at most
1024x1024). Two runs produce byte-identical files.

## Composition notes

- One building, whole in frame, standing on a slab pavement with a curb;
  nothing is cropped at the edges.
- The name is the cassette label, set in large geometric lettering; the
  number 27 sits in a roundel directly over the door, both legible at a
  glance.
- Bold flat colour against a dusk gradient: coral shell, cream label,
  teal door, amber interior glow pooling on the pavement.
- Small storytelling details reward a second look: tape wound onto one
  reel, shell screws, string lights, a crate of records and an OPEN
  board by the door.
