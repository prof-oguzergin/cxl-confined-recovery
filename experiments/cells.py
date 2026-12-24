"""Every configuration behind a number, a table cell or a figure of the letter. LATENCY cells send no bits; BITS cells do. See pool.simulate for the options."""
LATENCY, BITS = {}, {}
OFF = dict(prac=False)
RULES = ("shared queue", "postponed", "per rank")
TIMES = ("sender first", "receiver first", "half an interval apart", "random")
OPEN = dict(rows="stay open", sender="two rows")        # with open rows, one row alone would never be activated again
SEPARATE = dict(rows="separate precharges")             # by default, the fourth read from a row also closes it


def pair(cells, name, **c):
    """The same configuration with PRAC on and off."""
    cells[name + " / on"] = c
    cells[name + " / off"] = {**c, **OFF}


# --- No jitter, no bits: how long the slowest read of the receiver takes
LATENCY["text / idle sender"] = dict(scope="all", sender=None)
for x, c in ("unconfined", "all"), ("confined", "rank"): LATENCY[f"text / length of a recovery, {x} / shared queue / on"] = dict(scope=c, trace=True, instructions=100000)
pair(LATENCY, "fig3 / unconfined / shared queue", scope="all")
when = lambda t: dict(refresh=t, **(dict(draws=4) if t == "random" else {}))
for rows, c in {"rows close": {}, "rows stay open": OPEN}.items():
    for rule in RULES:
        for t in TIMES:
            LATENCY[f"table1 / {rows} / {rule} / {t} / on"] = dict(rule=rule, **c, **when(t))
            if rule != "postponed": LATENCY[f"table1 / {rows} / {rule} / {t} / off"] = dict(rule=rule, **c, **when(t), **OFF)      # without a recovery, nothing is postponed
for t in TIMES: LATENCY[f"table1 / separate precharges / shared queue / {t} / on"] = dict(**SEPARATE, **when(t))
for t in TIMES:
    LATENCY[f"table1 / separate precharges / shared queue / {t} / off"] = dict(**SEPARATE, **when(t), **OFF)
    for rule in RULES[1:]: LATENCY[f"table1 / separate precharges / {rule} / {t} / on"] = dict(rule=rule, **SEPARATE, **when(t))
ONE = dict(scope="bank", pages="shared rank, own bank")
pair(LATENCY, "text / one bank / shared queue", **ONE)
for rule in RULES[1:]: LATENCY[f"text / one bank / {rule} / on"] = dict(rule=rule, **ONE)
# The DRAM also refreshes endangered rows at every ordinary refresh: no sender reaches the threshold
for n in (1, 2, 4, 8, 16): LATENCY[f"text / mitigation at every refresh / sender with {n} row{'s'*(n > 1)} / on"] = dict(mitigate_every=1, sender=f"many rows:{n}" if n > 1 else "one row")
LATENCY["text / 64 rows reach the threshold together / postponed / on"] = dict(rule="postponed", sender="many rows:64", instructions=2400000)

# --- Bits of 100 us unless stated, light jitter
ALONE = dict(jitter="light", instructions=6400000)
BUSY = dict(busy=True, **ALONE)
LONG = lambda us: {**BUSY, "bit_us": us, "instructions": 64000*us}


def rules(name, off=True, shared="shared queue", postponed="postponed", **c):
    """The three columns of Table II."""
    BITS[f"table2 / {name} / {shared} / on"] = dict(rule=shared, **c)
    if off: BITS[f"table2 / {name} / {shared} / off"] = dict(rule=shared, **c, **OFF)
    BITS[f"table2 / {name} / {postponed} / on"] = dict(rule=postponed, **c)


rules("nothing else runs", **ALONE)
rules("busy receiver host", **BUSY)
BITS["table2 / busy receiver host / per rank / on"] = dict(rule="per rank", **BUSY)     # in the text
rules("four ranks, third host also busy", ranks=4, third_host=True, **BUSY)
rules("sender's host also busy", sender_busy=True, **BUSY)
rules("ten times longer bursts", burst=10, **BUSY)
rules("ten times shorter bursts", burst=0.1, **BUSY)
rules("200 us per bit", **LONG(200))
rules("rare long delays", **{**BUSY, "jitter": "rare long delays"})
rules("pauses of 2.5 us", **{**BUSY, "jitter": "pauses of 2.5 us"})
rules("receiver's refresh first", refresh="receiver first", **BUSY)
rules("random refresh times", refresh="random", **BUSY)
rules("every refresh at a random time", refresh="each at random", **BUSY)
rules("every refresh at a random time, 500 us per bit", refresh="each at random", **LONG(500))
rules("same-bank refresh", same_bank_refresh=True, **BUSY)
rules("rows stay open", **OPEN, **BUSY)
# With PRAC off, the next two equal the busy receiver host
rules("one RFM command", off=False, rfms=1, **BUSY)
rules("back-off threshold 1024", off=False, threshold=1024, **BUSY)
rules("back-off threshold 1024, 500 us per bit", threshold=1024, **LONG(500))
# Separate precharges close the rows
rules("separate precharges", **SEPARATE, **BUSY)
BITS["table2 / separate precharges / per rank / on"] = dict(rule="per rank", **SEPARATE, **BUSY)
rules("separate precharges, random refresh times", refresh="random", **SEPARATE, **BUSY)
rules("separate precharges, every refresh at a random time", refresh="each at random", **SEPARATE, **BUSY)
LEAKY = dict(shared="all reads wait", postponed="all reads wait, postponed", **SEPARATE)
CAP, PAIRS = dict(cap=16, sender="two rows"), dict(refresh_pairs=True)     # rows close after 16 reads, so the sender alternates between two rows
rules("LeakyHammer's controller, 4 reads", **LEAKY, **BUSY)
rules("LeakyHammer's controller, all its settings", **LEAKY, **CAP, **PAIRS, **BUSY)
rules("LeakyHammer's controller, all its settings, 500 us per bit", **LEAKY, **CAP, **PAIRS, **LONG(500))
# The hosts have different banks of one rank
rules("one bank recovers, nothing else runs, 100 ns jitter", **ONE, **{**ALONE, "jitter": "100 ns"})
rules("one bank recovers, busy receiver host", **ONE, **BUSY)

# Fig. 4(a): the refresh of the receiver's rank comes due x percent of an interval after the sender's; 0 is in Table II
for x in (5, 15, 20, 25, 30, 40, 50, 65, 80, 95): BITS[f"fig4a / default, {x}% / on"] = dict(refresh=x, **BUSY)
BITS["fig4a / default, 30% / off"] = dict(refresh=30, **BUSY, **OFF)
BITS["fig4a / default, 50% / off"] = dict(refresh="half an interval apart", **BUSY, **OFF)
for x in (5, 15, 30, 40, 50, 65, 80, 95): BITS[f"fig4a / separate precharges, {x}% / on"] = dict(refresh=x, **SEPARATE, **BUSY)
# Fig. 4(b): slower versions of the default sender, and streaming senders without PRAC
for n in (10, 24, 50): BITS[f"fig4b / default sender, {n} instructions between reads / on"] = dict(sender=f"one row:{n}", **BUSY)
for n in (24, 16, 10): BITS[f"fig4b / streaming, {n} instructions between reads / off"] = dict(sender=f"streaming:{n}", **BUSY, **OFF)
for n in (16, 24, 32, 64): BITS[f"fig4b / streaming, {n} reads in flight / off"] = dict(sender="streaming", in_flight=n, **BUSY, **OFF)

# Text: unconfined recovery (Section IV), other loads (Section VI), LeakyHammer's settings one by one (Section VII),
# ordinary traffic within a rank (Section VIII), interleaved pages and proactive mitigation (Section IX)
pair(BITS, "text / unconfined, busy receiver host / shared queue", scope="all", **BUSY)
for x, load in (0.5, 2.2), (2, 1.2), (4, 0.7): pair(BITS, f"text / busy receiver host, other programs read {load} GB per s / shared queue", idle=x, **BUSY)
pair(BITS, "text / LeakyHammer's controller, 16 reads / all reads wait", rule="all reads wait", **SEPARATE, **CAP, **BUSY)
pair(BITS, "text / LeakyHammer's controller, refreshes in pairs / all reads wait", rule="all reads wait", **SEPARATE, **PAIRS, **BUSY)
BITS["text / one bank recovers, nothing else runs, light jitter / shared queue / off"] = dict(**ONE, **ALONE, **OFF)
BITS["text / interleaved pages, busy receiver host / postponed / on"] = dict(rule="postponed", pages="interleaved", **BUSY)
BITS["text / mitigation at every fifth refresh, busy receiver host / shared queue / on"] = dict(mitigate_every=5, **BUSY)

# Statistic and cutoff chosen for each placement by itself, on runs of twice the length (tuned.py)
TUNED = [f"table2 / random refresh times / shared queue / {x}" for x in ("on", "off")]
# Fig. 3: distribution of the read latency over all placements, in steps of 10 ns
CURVES = ["fig3 / unconfined / shared queue / on", "fig3 / unconfined / shared queue / off"] + [f"table1 / rows close / {r} / sender first / on" for r in RULES]
