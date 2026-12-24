# LiteDRAM test

[LiteDRAM](https://github.com/enjoy-digital/litedram) is an open-source memory controller for FPGAs. It has no PRAC. It refreshes all ranks together and serves no read until every bank is ready. We simulate the unmodified source (commit `9d8b931`) with two ranks and stop the banks of rank 0 for 2 µs at a time, which stands for a recovery confined to that rank. Rank 1 is read all the time, and each script prints the longest gaps between two of its reads in ns (`longest_ns`), the number of refreshes, and how many of them came due during a pause (`during`).

| Script | Test | Output | Longest gap |
|---|---|---|---|
| `litedram_wait.py` | no pauses, and a pause every 12.37 µs | `wait.txt` | 0.60 µs, 2.45 µs |
| `litedram_repeat.py` | pauses at random times, 9, 12.37 or 18 µs apart on average | `repeat.txt` | 2.35 to 2.45 µs |
| `litedram_postpone.py` | the same pauses, but a refresh that comes due during one waits until it is over | `postpone.txt` | 0.57 µs |

## Use

You need Python 3 with [Migen](https://github.com/m-labs/migen), [LiteX](https://github.com/enjoy-digital/litex), and LiteDRAM at the commit above.

```bash
git clone https://github.com/enjoy-digital/litedram.git
git -C litedram checkout 9d8b931
export PYTHONPATH=$PWD/litedram                 # LiteX and Migen are installed or also on this path
python3 litedram_wait.py off 300000
python3 litedram_wait.py on 300000
python3 litedram_repeat.py on 200000 1237 1     # also: 1237 2, 900 3, 1800 4 (period in cycles of 10 ns, seed)
python3 litedram_postpone.py post 200000 1237 1
```
