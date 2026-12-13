# One Image: The Cat Is Innocent

[![make.fun bounty](https://make.fun/badge/u-ikancesi-one-image-the-cat-is-innocent-12088b7c.svg)](https://make.fun/bounty/u-ikancesi-one-image-the-cat-is-innocent-12088b7c)
[![rank](https://make.fun/badge/u-ikancesi-one-image-the-cat-is-innocent-12088b7c/ciqqqs-stack/makefun-cat-innocent/rank.svg)](https://make.fun/bounty/u-ikancesi-one-image-the-cat-is-innocent-12088b7c)
[![reward](https://make.fun/badge/u-ikancesi-one-image-the-cat-is-innocent-12088b7c/ciqqqs-stack/makefun-cat-innocent/reward.svg)](https://make.fun/bounty/u-ikancesi-one-image-the-cat-is-innocent-12088b7c)

A plump orange tabby sits perfectly upright and prim — front paws neatly
together, chin raised, eyes serenely closed, tail curled around its feet —
the picture of innocence. Except for the clear S-curve trail of white flour
pawprints that leads across the dark floor from a tipped-over flour sack
straight to the cat, whose front paws are dusted bright white. One clue,
readable at thumbnail size, no caption needed.

## How it is drawn

`main.py` is pure Python 3 standard library — no Pillow, no assets. It
implements a small software rasterizer (filled ellipses, polygons, thick
polylines and arcs) that renders the scene as bold flat shapes at 2×
supersampling, box-downsamples to 1024×1024 for anti-aliasing, and encodes
the PNG itself with `zlib` + `struct`. The dark teal room makes the orange
cat and the white pawprint trail pop; strong silhouettes and minimal clutter
keep the gag legible small.

## Usage

```sh
python3 main.py
```

Writes `/output/entry.png` (1024×1024). Set `MAKEFUN_OUTPUT_DIR` to write
`entry.png` into a different directory instead, e.g. for local testing:

```sh
MAKEFUN_OUTPUT_DIR=./out python3 main.py
```

## License

MIT — see [LICENSE](LICENSE).
