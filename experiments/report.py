#!/usr/bin/env python3
"""Print the tables of the letter and the numbers of its text and figures from results/ (or another directory with the same files)."""
import json, sys
from math import log2
from pathlib import Path
from statistics import mean, stdev

ROOT = Path(__file__).resolve().parent.parent
R = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "results"
L, B, C, U = (json.loads((R / f"{n}.json").read_text()) for n in ("latency", "bits", "curves", "tuned"))
RULES, TIMES = ("shared queue", "postponed", "per rank"), ("sender first", "receiver first", "half an interval apart", "random")
head = lambda t: print(f"\n== {t}")
slowest = lambda k: max(L[k]["max_ns"])/1000
error = lambda k: 100*sum(B[k]["errors"])/sum(B[k]["bits"])
each = lambda k: [100*e/n for e, n in zip(B[k]["errors"], B[k]["bits"])]
se = lambda k: stdev(each(k))/len(each(k))**.5
gbps = lambda k, *who: sum(mean(B[k][w + "_gbps"]) for w in who)
kbps = lambda k, us=100: 1000/us*(1 + (e := error(k)/100)*log2(e) + (1 - e)*log2(1 - e))      # capacity of a memoryless binary symmetric channel
def show(k): print(f"  {k:92s} {error(k):5.1f}% (standard error {se(k):.1f}) of {sum(B[k]['bits'])} bits")
def late(k): return max(L[k]["sender_refresh_wait_ns"])/1000, max(L[k]["receiver_refresh_wait_ns"])/1000

head("Table I: slowest read of the receiver (us), recovery confined to the sender's rank, no jitter")
print(f"  {'':34s}" + "".join(f"{r:>32s}" for r in ("rows close", "rows stay open")) + "\n  " + " "*34 + "".join(f"{x:>8s}" for x in ("S", "R", "half", "random"))*2)
cells = [(r, t) for r in ("rows close", "rows stay open") for t in TIMES]
for q in RULES: print(f"  {q:34s}" + "".join(f"{slowest(f'table1 / {r} / {q} / {t} / on'):8.2f}" for r, t in cells))
OFF = ("shared queue", "per rank")        # with PRAC off, the postponed rule equals the shared queue
for q in OFF: print(f"  {'PRAC off, ' + q:34s}" + "".join(f"{slowest(f'table1 / {r} / {q} / {t} / off'):8.2f}" for r, t in cells))
print(f"  {'PRAC off, larger of the two':34s}" + "".join(f"{max(slowest(f'table1 / {r} / {q} / {t} / off') for q in OFF):8.2f}" for r, t in cells))
print(f"  {'shared queue, separate precharges':34s}" + "".join(f"{slowest(f'table1 / separate precharges / shared queue / {t} / on'):8.2f}" for t in TIMES))

head("Table II: bits the receiver gets wrong (%), confined recovery")
print(f"  {'':58s}{'shared queue':>14s}{'postponed':>10s}\n  {'':58s}{'on':>7s}{'off':>7s}{'on':>10s}")
T2 = [k for k in B if k.startswith("table2")]
SAME_OFF = ("one RFM command", "back-off threshold 1024")       # with PRAC off, these equal the busy receiver host
for n in dict.fromkeys(k.split(" / ")[1] for k in T2):
    q = "all reads wait" if n.startswith("LeakyHammer") else "shared queue"         # LeakyHammer's rule is also one shared queue
    later = "all reads wait, postponed" if n.startswith("LeakyHammer") else "postponed"
    x = [f"table2 / {n} / {q} / on", f"table2 / {'busy receiver host' if n in SAME_OFF else n} / {q} / off", f"table2 / {n} / {later} / on"]
    print(f"  {n:58s}{error(x[0]):7.1f}{error(x[1]):7.1f}{error(x[2]):10.1f}")
show("table2 / busy receiver host / per rank / on")
s = sorted(((se(k), k) for k in T2), reverse=True)
print(f"  bits behind each rate: {min(sum(B[k]['bits']) for k in T2)} to {max(sum(B[k]['bits']) for k in T2)}")
print("  largest standard errors: " + "; ".join(f"{x:.1f} ({k})" for x, k in s[:2]))

head("Section III: setup")
busy = "table2 / busy receiver host / {} / {}".format
S, O, P = busy("shared queue", "on"), busy("shared queue", "off"), busy("postponed", "on")
print(f"  uncontended read: {mean(L['text / idle sender']['mean_ns']):.0f} ns")
for x in ("unconfined", "confined"):
    s = L[f"text / length of a recovery, {x} / shared queue / on"]
    print(f"  end of a recovery after the alert, {x}: {min(s['recovery_min_ns'])/1000:.2f} to {max(s['recovery_max_ns'])/1000:.2f} us")
print(f"  busy host: its other programs read {gbps(O, 'busy'):.2f} GB/s (PRAC off), {gbps(S, 'busy'):.2f} (on); the receiver completes {gbps(S, 'receiver')*1e5/64:.0f} (on) to {gbps(O, 'receiver')*1e5/64:.0f} (off) reads per bit")

head("Section IV: unconfined recovery")
for z in ("off", "on"):
    k = f"fig3 / unconfined / shared queue / {z}"
    print(f"  PRAC {z:3s} mean {mean(L[k]['mean_ns']):.0f} ns, slowest {slowest(k):.3f} us, {mean(L[k]['over_1500_pct']):.1f}% above 1.5 us")
for z in ("on", "off"): show(f"text / unconfined, busy receiver host / shared queue / {z}")

head("Section V: confined recovery")
c = C["table1 / rows close / shared queue / sender first / on"]
top = L["table1 / rows close / shared queue / sender first / off"]["max_ns"]
print("  reads slower than the slowest one without PRAC, shared queue: {:.2f}% to {:.2f}%".format(*sorted(100*c["slower"][int(max(top)//10) + i] for i in (0, 1))))
print("  latest start of a refresh after it comes due (us), sender's / receiver's rank:")
for r in ("rows close", "rows stay open"):
    for q in RULES:
        x = [(t, *late(f"table1 / {r} / {q} / {t} / on")) for t in TIMES]
        print(f"    {r:15s} {q:13s} " + "; ".join(f"{t} {a:.2f} / {b:.2f}" for t, a, b in x))
hold = L["table1 / rows close / shared queue / sender first / on"]
print(f"  shared queue: {sum(hold['over_650_refresh']):.0f} of the {sum(hold['over_650']):.0f} reads over 0.65 us waited for a stuck refresh")
a, b = late("text / 64 rows reach the threshold together / postponed / on"); print(f"  64 rows at the threshold together, postponed: {a:.2f} / {b:.2f}")
WHO = ("sender", "receiver", "busy")
print("  busy receiver host, GB/s read by the sender, the receiver, the other programs, and all together:")
for q in RULES: print(f"    {q:13s} " + " ".join(f"{gbps(busy(q, 'on'), w):.3f}" for w in WHO) + f" {gbps(busy(q, 'on'), *WHO):.2f}")
lite = {n: [json.loads(x) for x in (ROOT / "litedram" / f"{n}.txt").read_text().splitlines() if x.startswith("{")] for n in ("wait", "repeat", "postpone")}
gap = lambda n, mode: max(max(x["longest_ns"]) for x in lite[n] if x["mode"] == mode)/1000
print(f"  LiteDRAM, longest gap between two reads: no pauses {gap('wait', 'off'):.2f} us, pauses {gap('wait', 'on'):.2f}, refresh also waits {gap('postpone', 'post'):.2f}")
print("    pauses at random times: " + ", ".join(f"{max(x['longest_ns'])/1000:.2f}" for x in lite["repeat"] if x["mode"] == "on"))

head("Section VI and Fig. 4(b): what the receiver can read")
rate = lambda k: sum(B[k]["recoveries"])/sum(B[k]["ms"])
print(f"  left of the 10 kb/s sent: {kbps(S):.1f} kb/s with PRAC on, {kbps(O):.1f} off")
print(f"  sender, shared queue and postponed: {gbps(S, 'sender'):.2f} and {gbps(P, 'sender'):.2f} GB/s on average, {2*gbps(S, 'sender'):.2f} and {2*gbps(P, 'sender'):.2f} during a 1; {rate(S):.1f} and {rate(P):.1f} recoveries per ms")
F4 = [S] + [k for k in B if k.startswith("fig4b")]
peak = lambda k: 100*2*gbps(k, "sender")/12.8          # the sender is silent in half of the bits; the peak is 12.8 GB/s
for k in F4: print(f"  {k:66s} {peak(k):5.1f}% of the peak bandwidth, error {error(k):5.1f}% ± {se(k):.1f}")
print(f"  bandwidth of streaming with 32 reads in flight over the default sender with 24 instructions between reads: {peak('fig4b / streaming, 32 reads in flight / off')/peak('fig4b / default sender, 24 instructions between reads / on'):.1f}")
print("  other programs of the receiver's host (GB/s), error with PRAC on and off:")
for n in ("busy receiver host, other programs read 0.7 GB per s", "busy receiver host, other programs read 1.2 GB per s", "busy receiver host", "busy receiver host, other programs read 2.2 GB per s"):
    k = next(k for k in B if k.endswith(f" / {n} / shared queue / on"))[:-3]
    print(f"    {gbps(k + ' on', 'busy'):.2f}: {error(k + ' on'):.1f} {error(k + ' off'):.1f}")

head("Section VII and Fig. 4(a): time from the sender's refresh to the receiver's (% of an interval), PRAC on")
for r, zero in (("default", S), ("separate precharges", "table2 / separate precharges / shared queue / on")):
    x = [(0, zero)] + [(int(k.split(", ")[1].split("%")[0]), k) for k in B if k.startswith(f"fig4a / {r}") and k.endswith("/ on")]
    print(f"  {r:20s} " + ", ".join(f"{t}%: {error(k):.1f}" for t, k in sorted(x)))
print(f"  default, PRAC off    0%: {error(O):.1f}, " + ", ".join(f"{t}%: {error(f'fig4a / default, {t}% / off'):.1f}" for t in (30, 50)))
for z in ("on", "off"):
    k = f"table2 / random refresh times / shared queue / {z}"
    x = [100*a/n for a, n in zip(U[k]["alone"], U[k]["bits"])]
    print(f"  random refresh times, own cutoff, PRAC {z}: {sum(e < 3 for e in x)} of {len(x)} placements below 3%, lowest {min(x):.1f}% (" + ", ".join(f"{e:.1f}" for e in x) + ")")
print("  LeakyHammer's controller, error with PRAC on and off, and recoveries per ms:")
for n in ("table2 / LeakyHammer's controller, 4 reads", "text / LeakyHammer's controller, 16 reads", "text / LeakyHammer's controller, refreshes in pairs", "table2 / LeakyHammer's controller, all its settings", "table2 / LeakyHammer's controller, all its settings, 500 us per bit"):
    k = n + " / all reads wait / "
    print(f"    {n.split('controller, ')[1]:34s} {error(k + 'on'):5.1f} {error(k + 'off'):5.1f} {rate(k + 'on'):6.1f}")

head("Section VIII: one bank recovers, the hosts share a rank")
for q, z in (("shared queue", "on"), ("shared queue", "off"), ("postponed", "on"), ("per rank", "on")): print(f"  slowest read, {q}, PRAC {z}: {slowest(f'text / one bank / {q} / {z}'):.2f} us")
show("text / one bank recovers, nothing else runs, light jitter / shared queue / off")

head("Section IX: other defenses")
for k in B:
    if k.startswith(("text / interleaved", "text / mitigation")): show(k)
for k in L:
    if k.startswith("text / mitigation"): print(f"  {k}: {sum(L[k]['recoveries']):.0f} recoveries, highest activation count {max(L[k]['max_count']):.0f}")
