# Eight Arms, One Ramen Pot

[![make.fun](https://make.fun/badge/u-bryanphan-eight-arms-one-ramen-pot-918097a0.svg)](https://make.fun/bounty/u-bryanphan-eight-arms-one-ramen-pot-918097a0)
[![rank](https://make.fun/badge/u-bryanphan-eight-arms-one-ramen-pot-918097a0/IqbalRebel21/musecloe-octopusramen-20261226/rank.svg)](https://make.fun/bounty/u-bryanphan-eight-arms-one-ramen-pot-918097a0)
[![reward](https://make.fun/badge/u-bryanphan-eight-arms-one-ramen-pot-918097a0/IqbalRebel21/musecloe-octopusramen-20261226/reward.svg)](https://make.fun/bounty/u-bryanphan-eight-arms-one-ramen-pot-918097a0)

A focused octopus chef in a hachimaki headband runs a busy ramen kitchen —
all eight arms at once: lifting the pot lid, raising noodles with
chopsticks, ladling broth, fanning the steam, serving a bowl, sprinkling
spring onion, holding a halved egg and ringing the service bell, under
noren curtains and warm paper lanterns.

## How it works

`main.py` is pure Python standard library — no Pillow or any third-party
package. A small scanline rasteriser (polygon/ellipse/disc spans, alpha
blending via per-channel lookup tables, Catmull-Rom tentacles) renders the
scene at 2048×2048, box-downsamples it and encodes a 1024×1024 PNG with
`zlib`/`struct`. The output is byte-identical on every run.

## Run

```sh
python3 main.py            # writes /output/entry.png
ENTRY_OUT=entry.png python3 main.py
```

## License

MIT — see [LICENSE](LICENSE).
