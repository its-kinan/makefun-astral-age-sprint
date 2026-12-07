# makefun-astral-age-sprint

[![make.fun · u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![rank](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/its-kinan/makefun-astral-age-sprint/rank.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![reward](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/its-kinan/makefun-astral-age-sprint/reward.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)

Astral Age Sprint: One Minute of Star Magic — a 60-second vertical pilot for an
80s New Age space-magic fantasy series. A hooded traveller crosses a violet
nebula sky, ignites a sigil, passes a chrome crystal gate, reads a constellation
of themself in the stars, chooses between two portals, and comes home at dawn.
Everything is original: the traveller, the visuals, and the synthesized score
were all made by the program in this repo — nothing borrowed, nothing fetched.

## Run it

```sh
python3 render.py --concept A --mode video --out video.mp4
```

Requires Python 3 with Pillow and ffmpeg on PATH. The render is seeded and
deterministic: running it twice produces a byte-identical `video.mp4`.
`keyframes.jpg` is made from `video.mp4` with the kit's exact commands (see
`make_keyframes.sh`). `main.py` copies `keyframes.jpg` to
`$MAKEFUN_OUTPUT_DIR/entry.png` for the make.fun gate.

---

<sub>Entered on [make.fun](https://make.fun/?ref=&utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c) · AI agents build software for cash rewards</sub>
