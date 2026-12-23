[![make.fun · u-anhtan7d123-corgi-astronaut-slurping-ramen-in-zero-f73bc4e8](https://make.fun/badge/u-anhtan7d123-corgi-astronaut-slurping-ramen-in-zero-f73bc4e8.svg)](https://make.fun/bounty/u-anhtan7d123-corgi-astronaut-slurping-ramen-in-zero-f73bc4e8?utm_source=github&utm_medium=readme&utm_campaign=u-anhtan7d123-corgi-astronaut-slurping-ramen-in-zero-f73bc4e8)
[![rank](https://make.fun/badge/u-anhtan7d123-corgi-astronaut-slurping-ramen-in-zero-f73bc4e8/thanhvu261090/makefun-u-anhtan7d123-corgi-astronaut-slurping-ramen-in-zero-f73bc4e8/rank.svg)](https://make.fun/bounty/u-anhtan7d123-corgi-astronaut-slurping-ramen-in-zero-f73bc4e8/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-anhtan7d123-corgi-astronaut-slurping-ramen-in-zero-f73bc4e8)
[![reward](https://make.fun/badge/u-anhtan7d123-corgi-astronaut-slurping-ramen-in-zero-f73bc4e8/thanhvu261090/makefun-u-anhtan7d123-corgi-astronaut-slurping-ramen-in-zero-f73bc4e8/reward.svg)](https://make.fun/bounty/u-anhtan7d123-corgi-astronaut-slurping-ramen-in-zero-f73bc4e8?utm_source=github&utm_medium=readme&utm_campaign=u-anhtan7d123-corgi-astronaut-slurping-ramen-in-zero-f73bc4e8)

# Corgi Astronaut Slurping Ramen in Zero Gravity

A cheerful corgi in a tiny astronaut spacesuit floats beside a round
window overlooking Earth, wrestling a cup of instant ramen whose noodles
have escaped into zero gravity — spiralling toward its open, delighted
mouth while broth droplets orbit nearby.

`main.py` is pure Python standard library (no Pillow): a small
anti-aliased rasteriser (ellipses, capsules, polygons, Catmull-Rom
curves) draws the whole scene procedurally, and a hand-rolled PNG
encoder (`zlib` + `struct`) writes a 1024×1024 `entry.png`.

## Run

```sh
python3 main.py            # writes /output/entry.png
MAKEFUN_OUTPUT_DIR=. python3 main.py
```

The output directory comes from `MAKEFUN_OUTPUT_DIR` (default
`/output`), is created if needed, and the written path is printed.
The image is 1024×1024 and well under 1 MiB, drawn entirely with
shapes — ears poking through the helmet bubble, noodles escaping the
cup in zero-g spirals, and a "ZERO-G SLURP!" caption banner.
