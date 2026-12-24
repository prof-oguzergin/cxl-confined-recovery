"""As litedram_repeat.py. With "post", a refresh that comes due during a pause of rank 0 is not requested before the pause is over.
Usage: python3 litedram_postpone.py on|off|post <cycles> <period> <seed>"""
import sys, json
from migen import *
from litedram.modules import MT41K128M16
from litedram.phy.model import get_sdram_phy_settings
from litedram.common import cmd_request_rw_layout
from litex.soc.interconnect import stream
from litex.gen.sim import run_simulation
import litedram.core.controller as C
import random
MODE, CYCLES, PERIOD, SEED = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]); CLK = 100e6; HOLD = 200
rng = random.Random(SEED); STARTS = set(); _t = PERIOD
while _t < CYCLES: STARTS.add(_t); _t += PERIOD + rng.randrange(-PERIOD//4, PERIOD//4)
HELD = [False]*(CYCLES + HOLD)
for _s in STARTS:
    for _k in range(HOLD): HELD[_s + _k] = True
hold = Signal(); Base = C.BankMachine
class Confined(Base):
    def __init__(self, n, *a, settings=None, **k):
        Base.__init__(self, n, *a, settings=settings, **k)
        if n >= 2**settings.geom.bankbits: return
        cmd, gnt = self.cmd, self.refresh_gnt
        self.cmd, self.refresh_gnt = stream.Endpoint(cmd_request_rw_layout(len(cmd.a), len(cmd.ba))), Signal()
        self.comb += [cmd.connect(self.cmd, omit={"valid", "ready"}), self.cmd.valid.eq(cmd.valid & ~hold), cmd.ready.eq(self.cmd.ready & ~hold), self.refresh_gnt.eq(gnt & ~hold)]
C.BankMachine = Confined
# "post": no new refresh is requested during a pause; it is requested when the pause is over. A refresh that has begun is not interrupted.
if MODE == "post":
    R0 = C.Refresher
    class Postponed(R0):
        def __init__(self, *a, **k):
            R0.__init__(self, *a, **k); inner = self.cmd; self.cmd = stream.Endpoint(cmd_request_rw_layout(len(inner.a), len(inner.ba))); run = Signal()
            self.comb += [inner.connect(self.cmd, omit={"valid", "ready"}), self.cmd.valid.eq(inner.valid & (run | ~hold | self.cmd.ready)), inner.ready.eq(self.cmd.ready)]
            self.sync += If(~inner.valid, run.eq(0)).Elif(inner.valid & inner.ready, run.eq(1))

m = MT41K128M16(CLK, "1:4"); phy = get_sdram_phy_settings("DDR3", 16, CLK); phy.nranks = 2
c = C.LiteDRAMController(phy, m.geom_settings, m.timing_settings, CLK, C.ControllerSettings(refresh_cls=Postponed) if MODE == "post" else None)
nb = 2**m.geom_settings.bankbits; done = []; held = []; ref = []
def reader(bank, step):
    r = getattr(c.interface, f"bank{bank}"); a = 0; yield r.we.eq(0); yield r.valid.eq(1); yield r.addr.eq(0)
    for t in range(CYCLES):
        yield
        if (yield r.ready): a += step; yield r.addr.eq(a % 2**len(r.addr))
        if bank >= nb and (yield r.rdata_valid): done.append(t)
def recover():
    old = 0
    for t in range(CYCLES):
        h = MODE != "off" and HELD[t]; yield hold.eq(int(h)); held.append(h)
        v = (yield c.refresher.cmd.valid)
        if v and not old: ref.append(t)
        old = v; yield
import migen.fhdl.specials as sp                                   # the simulator needs a read signal on every memory port, also on write-only ones
F = c.get_fragment()
for x in F.specials:
    if isinstance(x, sp.Memory):
        for q in x.ports:
            if q.dat_r is None: q.dat_r = Signal(x.width)
run_simulation(F, [reader(0, 1), reader(nb, 1), recover()])
gap = sorted(((b - a)*10, a) for a, b in zip(done, done[1:]));
print(json.dumps(dict(mode=MODE, period=PERIOD, seed=SEED, tREFI_us=m.timing_settings.tREFI/100, tRFC_ns=m.timing_settings.tRFC*10, reads=len(done), refreshes=len(ref), during=sum(held[t] for t in ref if t < len(held)), longest_ns=[g for g, _ in gap[-12:]])))
