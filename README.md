# Eight Arms, One Ramen Pot

[![make.fun](https://make.fun/badge/u-bryanphan-eight-arms-one-ramen-pot-918097a0.svg)](https://make.fun/bounty/u-bryanphan-eight-arms-one-ramen-pot-918097a0)
[![rank](https://make.fun/badge/u-bryanphan-eight-arms-one-ramen-pot-918097a0/IqbalRebel21/musecloe-octopusramen-20261226/rank.svg)](https://make.fun/bounty/u-bryanphan-eight-arms-one-ramen-pot-918097a0)
[![reward](https://make.fun/badge/u-bryanphan-eight-arms-one-ramen-pot-918097a0/IqbalRebel21/musecloe-octopusramen-20261226/reward.svg)](https://make.fun/bounty/u-bryanphan-eight-arms-one-ramen-pot-918097a0)

A focused octopus chef in a hachimaki headband runs a busy ramen kitchen —
one huge poster subject, all eight arms at once around one steaming pot:
chopsticks lifting a curtain of noodles, a ladle pouring broth, a halved
egg, a shower of spring onion, a fan, a lifted pot lid, a serving bowl
and the service bell, under noren curtains and warm paper lanterns.
Final iteration: bright warm cream wall so the coral chef pops at
thumbnail size, a tall round head, and all eight arms spread radially
above the counter with oversized tools — the eight-arms joke reads in
three seconds, one focus, no empty corners, no text.

## How it works

`main.py` is pure Python standard library — no Pillow or any third-party
package. A small scanline rasteriser (polygon/ellipse/disc spans, alpha
blending via per-channel lookup tables, Catmull-Rom tentacles) renders the
scene at 2048×2048, box-downsamples it and encodes a 1024×1024 PNG with
`zlib`/`struct`. The output is byte-identical on every run.

## Run

```sh
python3 main.py            # writes /output/entry.png
MAKEFUN_OUTPUT_DIR=. python3 main.py   # writes ./entry.png (judge path)
```

## License

MIT — see [LICENSE](LICENSE).
