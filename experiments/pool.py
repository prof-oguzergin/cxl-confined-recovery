"""One simulation of two hosts that share a pool device, and the receiver's decoder."""
import json, os, re, subprocess, tempfile
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
BIN = Path(os.environ.get("POOL_BIN", ROOT / "simulator/LeakyHammer/gem5/ext/ramulator2/ramulator2/build/ramulator2"))
CORE_NS, TCK_NS = 0.234375, 0.625       # core cycle and DDR5-3200 command clock
PLACEMENTS = 10
NEVER = 1 << 30                         # back-off threshold with PRAC off
AGGRESSOR = 0x20000000                  # sender's row
RECEIVER_REGION = 0x4000000             # 64 MB
CXL_NS = 62                             # one-way delay between a host and its link, without jitter
BANK_RECOVERY_NS = 300                  # one of the four commands that recover a single bank

CONFIG = """Frontend:
  impl: BHO3
  clock_ratio: 8
  num_expected_insts: {instructions}
  llc_capacity_per_core: 256KB
  llc_num_mshr_per_core: {in_flight}
  llc_latency: 47
  inst_window_depth: 128
  attacker_can_flush: true
  traces: [ {receiver} ]
  no_wait_traces: [ {others} ]
  Translation: {{ impl: RandomTranslation, max_addr: 17179869184, seed: {seed}{pages} }}
MemorySystem:
  impl: BHDRAMSystem
  clock_ratio: 3
  DRAM:
    impl: DDR5-VRR
    org: {{ preset: DDR5_16Gb_x8, channel: 1, rank: {ranks} }}
    timing: {{ preset: DDR5_3200AN, nVRR: {bank_recovery} }}
    RFM: {{ BRC: 2 }}
    PRAC: true
  BHDRAMController:
    impl: PRACDRAMController
    rank_confine: {confine}
{rule}    BHScheduler: {{ impl: PRACScheduler }}
    RefreshManager: {{ impl: {refresh} }}
    RowPolicy: {{ impl: {rows} }}
    plugins:
      - ControllerPlugin: {{ impl: PRAC, abo_delay_acts: 4, abo_recovery_refs: {rfms}, abo_act_ns: 180, abo_threshold: {threshold}, confine: {confine}, confine_one: {confine_one}, ref_mitigate: {mitigate_every}, debug: {trace} }}
  AddrMapper: {{ impl: RoBaRaCoCh_with_rit }}
"""

# Which pages a host may use. The low bits of the page number are the rank, and the sender always has rank 0.
PAGES = {"own rank": ", force_ppn_mask: {mask}, force_ppn_val: 1", "interleaved": "", "shared rank, own bank": ", force_ppn_mask: 49, force_ppn_val: 16"}
RULES = {"shared queue": ["maint_target"], "postponed": ["maint_target", "maint_postpone"], "per rank": ["maint_per_rank"], "all reads wait": ["maint_strict"], "all reads wait, postponed": ["maint_strict", "maint_postpone"]}
# When the refreshes of the two ranks come due. A number is the time from the sender's to the receiver's, in percent of a refresh interval.
REFRESH = {"sender first": "", "receiver first": ", reverse: true", "half an interval apart": ", stagger: true", "random": ", phase_seed: {seed}",
           "each at random": ", phase_seed: {seed}, random_each: true"}
# Rows close after cap reads: the last read also closes the row, or a separate precharge does, which waits in the queue of the refreshes. Or they stay open.
ROWS = {"attached precharge": "ClosedRowPolicy, cap: {cap}, auto_precharge: true", "separate precharges": "ClosedRowPolicy, cap: {cap}", "stay open": "OpenRowPolicy"}
# Mean of the exponential delay of every read, then the rare events: (share of reads, mean of a further exponential delay) or (mean gap, length) of pauses; ns
JITTER = {None: (0, {}), "light": (26, {}), "100 ns": (100, {}), "rare long delays": (24, {"POOL_TAIL": (9e-4, 380)}), "pauses of 2.5 us": (26, {"POOL_PAUSE": (1e5, 2500)})}


def sender_trace(kind):
    """Lines of "<instructions before the read> <address>"; the trace repeats."""
    name, _, n = kind.partition(":")
    n = int(n or 0)
    if name == "one row":               # 16 lines of one row, n instructions between reads
        return [f"{n} {AGGRESSOR + k*64}" for k in range(16)] * 200
    if name == "two rows":              # two rows of one bank in turn, for a controller that keeps rows open
        return [f"63 {AGGRESSOR + i*(1 << 18) + (j % 64)*64}" for j in range(400) for i in range(2)]
    if name == "many rows":             # n rows of one bank in turn
        return [f"0 {AGGRESSOR + i*(1 << 18) + (j % 64)*64}" for j in range(256) for i in range(n)]
    if name == "streaming":             # new lines all the time, on the sender's rank
        return [f"{n} {AGGRESSOR + (i//64)*8192 + (i % 64)*64}" for i in range(600000)]
    raise ValueError(kind)


def busy_trace(placement, rank, ranks, idle=1, burst=1):
    """Other programs of a busy host: bursts of reads to random rows of one rank. burst scales their mean length
    and the mean time between them, idle only the time."""
    g = np.random.default_rng(900 + placement + (1000*rank if ranks > 2 else 0))
    t = []
    while len(t) < 60000*max(1, burst):
        t += [f"7 {(int(g.integers((1 << 20)//ranks, (1 << 22)//ranks))*ranks + rank)*4096 + int(g.integers(64))*64}" for _ in range(1 + int(g.exponential(1560*burst)))]
        t[-1] = f"{int(idle*burst*g.exponential(426000))} " + t[-1].split()[1]
    return t


def simulate(placement, sender="one row", prac=True, scope="rank", rule="shared queue", refresh="sender first", rows="attached precharge", cap=4, pages="own rank",
             threshold=128, rfms=4, mitigate_every=0, same_bank_refresh=False, refresh_pairs=False, ranks=2, busy=False, idle=1, burst=1, sender_busy=False, third_host=False,
             jitter=None, bits=None, bit_us=100, in_flight=16, instructions=800000, draw=0, trace=False):
    """sender=None: idle. scope: what a recovery stops ("all" ranks, the "rank" that raised the alert, or only its "bank").
    busy: other programs run on the receiver's host, see busy_trace for idle and burst. sender_busy: also on the sender's host, on its rank.
    third_host: a third busy host with its own rank (rank 2).
    mitigate_every=n: every n-th refresh also refreshes the neighbors of the most activated row of each bank.
    draw: with refresh="random", which of the random refresh times of this placement.
    trace: also measure how long a recovery lasts."""
    mean, rare = JITTER[jitter]
    low = lambda x: str(bool(x)).lower()
    with tempfile.TemporaryDirectory(prefix="pool_") as d:
        def write(name, lines):
            p = os.path.join(d, name)
            Path(p).write_text("\n".join(lines) + "\n")
            return p
        start = placement*0x1234567 & (RECEIVER_REGION - 1) & ~63
        receiver = write("receiver", [f"15 {(start + i*64) & (RECEIVER_REGION - 1)}" for i in range(instructions//16 + 4000)])
        others = [write("sender", sender_trace(sender))] if sender else []
        if busy: others.append(write("busy", busy_trace(placement, 1, ranks, idle, burst)))
        if sender_busy: others.append(write("sender_busy", busy_trace(placement + 500, 0, ranks)))
        if third_host: others.append(write("third", busy_trace(placement, 2, ranks)))
        manager = "DelayedRefresh, max_delays: 2" if refresh_pairs else "AllBank" + (", same_bank: true" if same_bank_refresh else "") \
            + (REFRESH[refresh].format(seed=100*draw + placement) if refresh in REFRESH else f", shift_pct: {refresh}")
        config = write("config.yaml", [CONFIG.format(
            instructions=instructions, in_flight=in_flight, receiver=receiver, others=", ".join(others), seed=123 + placement, ranks=ranks,
            pages=PAGES[pages].format(mask=ranks - 1), bank_recovery=round(BANK_RECOVERY_NS/TCK_NS), confine=low(scope != "all"), confine_one=low(scope == "bank"),
            rule="".join(f"    {x}: true\n" for x in RULES[rule]), refresh=manager, rows=ROWS[rows].format(cap=cap),
            rfms=rfms, threshold=threshold if prac else NEVER, mitigate_every=mitigate_every, trace=low(trace))])
        log = os.path.join(d, "reads")
        env = dict(os.environ, POOL_READ_LOG=log, POOL_SEED=str(placement), POOL_CXL="1", POOL_CXL_HOST=str(CXL_NS - mean/2))
        if busy: env["POOL_CXL_PORTS"] = "0,1,0" + (",3" if third_host else ",1" if sender_busy else "")      # the host of each core
        if mean: env["POOL_JITTER"] = str(mean/CORE_NS)
        for k, (a, b) in rare.items(): env[k] = f"{a if k == 'POOL_TAIL' else a/CORE_NS}:{b/CORE_NS}"
        if bits: env["POOL_BITS"] = f"{round(bit_us*1000/CORE_NS)}:{bits}"
        o = subprocess.run([str(BIN), "-f", config], capture_output=True, text=True, env=env)
        if o.returncode: raise RuntimeError(o.stderr[-500:])
        reads = np.array(Path(log).read_text().split(), float).reshape(-1, 4)*[CORE_NS, CORE_NS, TCK_NS, TCK_NS]
        # completion time, latency, and how long the read waited in the controller for a refresh or a precharge of its rank that was stuck behind the recovering rank, ns
    stat = lambda k: int(m.group(1)) if (m := re.search(rf"\b{k}:\s*(\d+)", o.stdout)) else 0
    ms = stat("memory_system_cycles")*TCK_NS/1e6
    gbps = lambda core: sum(stat(f"reads_core{core}_rank{r}") for r in range(4))*64/ms/1e6
    v = reads[:, 1]
    lengths = {}
    if trace:       # from the alert to the end of the last command of the recovery; the log names the cycle in which that command starts
        events = [(int(t), what) for t, what in re.findall(r"\[PRAC\] \[(\d+)\] <[^>]*> (Asserting|-> <ABOState::DELAY>)", o.stdout)]
        ns = [(b[0] - a[0] + stat("nRFM1"))*TCK_NS for a, b in zip(events, events[1:]) if a[1] == "Asserting" != b[1]]
        lengths = dict(recovery_min_ns=min(ns), recovery_max_ns=max(ns))
    # over_650_refresh: reads over 650 ns that waited for such a refresh
    # refresh_wait: longest time from the moment a refresh comes due to its start; max_count: highest activation count of any row
    return reads, dict(mean_ns=v.mean(), max_ns=v.max(), over_650=(v > 650).sum(), over_650_refresh=((v > 650) & (reads[:, 2] > 0)).sum(),
                       over_1500_pct=100*(v > 1500).mean(), sender_gbps=gbps(1), receiver_gbps=gbps(0), busy_gbps=gbps(2),
                       recoveries=stat("prac_num_recovery"), max_count=stat("prac_max_count"), sender_refresh_wait_ns=stat("refresh_wait_max_rank0")*TCK_NS,
                       receiver_refresh_wait_ns=stat("refresh_wait_max_rank1")*TCK_NS, ms=ms, **lengths)


# --- Decoder -------------------------------------------------------------------------------------------------------
_rng = np.random.default_rng(1)
BITS = ["".join(map(str, _rng.integers(0, 2, 2000))) for _ in range(PLACEMENTS)]
LIMITS = np.arange(250, 2501, 50)       # ns
STATISTIC = ["mean", "count"] + [f">{t}" for t in LIMITS]


def features(reads, bit_us, placement):
    """Statistics of the reads that complete in each bit (first and last bit dropped), and the bits sent."""
    window = (reads[:, 0]/1000//bit_us).astype(int)
    v = reads[:, 1]
    n = np.bincount(window)
    f = np.array([np.bincount(window, v)/np.maximum(n, 1), -n.astype(float)]
                 + [np.bincount(window, v > t, len(n))/np.maximum(n, 1) for t in LIMITS])
    i = np.arange(1, len(n) - 1)
    empty = np.where(np.arange(len(f))[:, None] == 1, 0, 9e9)
    return np.where(n[i] > 0, f[:, i], empty), np.array([int(BITS[placement][k % 2000]) for k in i])


def tune(f, y):
    """The statistic and the cutoff with the smallest sum of the two error rates."""
    best = (9, 0, 0)
    for i in range(len(f)):
        zero, one = np.sort(f[i][y == 0]), np.sort(f[i][y == 1])
        cut = np.unique(f[i])
        if len(cut) > 1: cut = (cut[:-1] + cut[1:])/2
        loss = 1 - np.searchsorted(zero, cut, "right")/len(zero) + np.searchsorted(one, cut, "right")/len(one)
        j = loss.argmin()
        best = min(best, (loss[j], i, cut[j]))
    return best[1:]


def decode(samples):
    """Choose statistic and cutoff on five placements, test on the other five, and swap. Returns errors and bits per placement."""
    errors, sent, chosen = [0]*PLACEMENTS, [len(s[1]) for s in samples], []
    for half in (0, 1):
        i, cut = tune(*(np.concatenate([samples[r][z] for r in range(half, PLACEMENTS, 2)], -1) for z in (0, 1)))
        chosen.append(STATISTIC[i])
        for r in range(1 - half, PLACEMENTS, 2): errors[r] = int(((samples[r][0][i] > cut) != samples[r][1]).sum())
    return errors, sent, chosen


def decode_alone(sample):
    """Choose statistic and cutoff on one half of the bits of one placement, test on the other half, and swap. Returns the errors."""
    f, y = sample
    errors, first = 0, np.arange(len(y)) < len(y)//2
    for train in (first, ~first):
        i, cut = tune(f[:, train], y[train])
        errors += int(((f[i][~train] > cut) != y[~train]).sum())
    return errors
