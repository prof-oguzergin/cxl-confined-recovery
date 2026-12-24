# Confined RowHammer Recovery Can Still Leak Between Hosts of a CXL Memory Pool

Simulator changes, experiments, and results of the letter with this title by Oğuz Ergin.

DRAM with per-row activation counting (PRAC) asks for a pause of 1.6 to 2.2 µs when a row has been activated too often. We call this pause a recovery. Here, two hosts of a CXL memory pool have one rank each, and a recovery pauses only the rank that asked for it. The other host can still notice the recovery: if all refreshes wait in one queue, the refresh of the paused rank holds up the refresh of the other rank, and the reads of the other host wait. Precharges that wait in the same queue can be held up too. Two programs on different hosts can use this wait to communicate.

There are two remedies. The controller can postpone the maintenance of a recovering rank until the recovery is over. If each host has its own rank, one queue per rank works too. Ordinary traffic still leaks under both.

Everything runs in simulation. Nothing here attacks real hardware.

## Contents

| Path | Content |
|---|---|
| `simulator/pool.patch` | Our changes to Ramulator2 as released with [LeakyHammer](https://github.com/CMU-SAFARI/LeakyHammer) (commit `b2ef9ad`) |
| `simulator/setup.sh` | Fetches that release, applies the patch, and builds it |
| `experiments/cells.py` | Every configuration behind a number, a table cell, or a figure of the letter, by name |
| `experiments/pool.py` | One simulation: configuration, traces of the hosts, and the receiver's decoder |
| `experiments/run.py` | Runs configurations and stores their results |
| `experiments/tuned.py` | Lets the receiver choose its statistic and cutoff for each page placement by itself (Section VII) |
| `experiments/report.py` | Prints Tables I and II and the numbers of the text and the figures |
| `experiments/plot.py` | Draws Figs. 3 and 4 from the results, and calls `draw_setting.py` (Fig. 1) and `draw_queue.py` (Fig. 2) |
| `results/` | Our results, with one value for each page placement |
| `figures/` | The four figures |
| `litedram/` | The LiteDRAM test of Section V, with its own README |

## Use

You need Linux, git, CMake 3.14 or later, a C++20 compiler, and Python 3.9 or later with NumPy (and Matplotlib for the figures).

```bash
simulator/setup.sh
python3 experiments/report.py                       # tables and numbers from the stored results, no simulation
python3 experiments/run.py --list                   # names of the 172 configurations
python3 experiments/run.py --out /tmp/check "table2 / busy receiver host / shared queue"
python3 experiments/run.py --out /tmp/full --threads 8
python3 experiments/tuned.py /tmp/full 8
python3 experiments/report.py /tmp/full
```

The last three lines repeat the whole evaluation. Each configuration runs with ten random page placements. The simulations are deterministic, and `run.py` says whether a result equals the one in `results/`.

## Names

A name such as `table2 / rare long delays / shared queue / on` gives the place in the letter, the experiment, the queue rule, and whether PRAC is on.

| Queue rule | Meaning | Option of the simulator |
|---|---|---|
| shared queue | All refreshes, and precharges that are separate commands, wait in one queue and are served in order. A waiting command stops only the banks that it needs. | `maint_target` |
| postponed | As above, but the maintenance of a rank leaves the queue from the alert to the end of its recovery. | `maint_target`, `maint_postpone` |
| per rank | Each rank has its own queue. A waiting command stops all reads of its rank. | `maint_per_rank` |
| all reads wait | One queue. A waiting command stops the reads of all ranks, as in LeakyHammer's controller. With `, postponed`, the postponed rule is added. Table II lists these runs under shared queue and postponed. | `maint_strict` |

By default, the fourth read from a row also closes the row, as in the current [Ramulator2](https://github.com/CMU-SAFARI/ramulator2) (commit `6a0fdc1`). Two other cases have their own names:

| Name | Meaning |
|---|---|
| separate precharges | After the fourth read, a separate precharge closes the row. It waits in the same queue as the refreshes. The runs with LeakyHammer's controller also close rows in this way, after 4 or 16 reads. |
| rows stay open | A row is closed only when another row of its bank is needed. The sender then reads two rows in turn. |

The two ranks become due for a refresh together, with the sender's (`sender first`) or the receiver's (`receiver first`) first in the queue, `half an interval apart`, at a `random` distance that stays the same during a run (random refresh times in the names), or with every single refresh at a random time within its interval (`each at random`). In Table I, the random distances are four draws for each of the ten placements. If a name gives no refresh time, the sender's refresh is first. A name with a percentage gives the time from the sender's refresh to the receiver's.

With PRAC off there is nothing to postpone, so the postponed rules have no such runs. The PRAC-off row of Table I is the larger value of the shared queue and the per-rank queues. In Table II, one RFM command and the threshold of 1024 with 100 µs per bit change nothing if PRAC is off, so their PRAC-off value is that of the busy receiver host.

## What the patch adds

* **Confined recovery.** `confine` limits a recovery to the rank that raised the alert, and `confine_one` to one bank. This assumes an alert that names its source, which DDR5 does not provide. The public LeakyHammer release has no confined recovery, so this part is ours and does not show how its authors built theirs.
* **Queue rules.** See the table above.
* **Refresh times.** `reverse`, `stagger`, `shift_pct`, and `phase_seed` set when each rank is refreshed. `same_bank` replaces all-bank refreshes with same-bank ones.
* **Attached precharge.** With `auto_precharge`, the last read that a row may serve also closes it. This is the default in our experiments. Without this option, a separate precharge closes the row.
* **Proactive mitigation.** With `ref_mitigate: n`, every n-th refresh also mitigates the most activated row of each bank.
* **PRAC timings.** The released model keeps tRAS, tRTP, and tWR at their longer values without PRAC. The patch sets them to the shorter values that DDR5 gives for PRAC (16, 5, and 10 ns), as the erratum of [Chronus](https://arxiv.org/abs/2502.12650) describes.
* **CXL path.** `cxl_link.h` models a link and a request queue for each host. Its delays, the latency jitter, the rare long delays, and the pauses are set through the `POOL_*` environment variables, which `cxl_link.h` and `bhllc.cpp` describe.
* **Measurement.** The simulator logs every read of the receiver, with the time that it waited for a refresh or precharge stuck behind the recovering rank. It can switch the sender on and off with a bit string.

The patch has a few more options that the letter does not use.

## Limits

* We know of no pool device that is documented to use PRAC, and we do not know how products order their maintenance. The gem5 simulator, for example, refreshes each rank on its own, which avoids the wait.
* The model has one DRAM channel. It has no CXL switches, writes, link retries, or synchronization. Cores stand for hosts, the device has no cache, and the receiver knows when each bit begins.
* Whether the receiver waits depends on the controller. By default, or if rows stay open, it waits only if its own refresh comes due with the sender's or soon after it, and is served after it. With separate precharges, it waited at every refresh time that we tried.
* With LeakyHammer's own settings (16 reads per row and refreshes in pairs), PRAC helps the pair little with 100 µs per bit. It helps much more with 500 µs per bit.
* How much PRAC helps the pair also depends on the other programs. If they read in much shorter bursts, the pair gets few bits wrong even without PRAC.
* Both remedies need one rank per host. They do not stop the leak through ordinary traffic.

## License

MIT, see `LICENSE`. The simulator that `setup.sh` fetches has its own license.
