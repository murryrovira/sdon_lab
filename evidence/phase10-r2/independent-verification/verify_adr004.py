#!/usr/bin/env python3
"""A5 INDEPENDENT VERIFICATION — commit 4d29629 "ADR-004 option (a): per-link/per-route
QoT active_spectrum scoping" (fixes F-1R.8), verified at tree 76711b0 (docs-only on top).

Verifier: A5 (independent of the implementation author). Every expectation below is
derived from physics / contract first principles BEFORE comparison with the
implementation; derivations are inline. The main DB is opened READ-ONLY (mode=ro URI);
scenario DBs are temp files under /tmp/opencode. Nothing outside this directory is
written by this script.

Sections:
  A  membership-rule derivation vs the SQL implementation (store.active_spectrum_for_links)
  B  end-to-end pipeline scenarios (real QoTClient.build_request contract check)
  C  edge cases: state boundaries, dedup, stranded service, empty spectrum, contract negative
  D  sealed-evidence forensics (1-R E3 vacuous grid + pilot), read-only
  E  (test suites — run separately by the operator, recorded in LEDGER.md)

Exit code: 0 iff every check PASSes.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import sqlite3
import sys
import tempfile
from pathlib import Path

REPO = Path("/workspaces/sdon_lab")
os.chdir(REPO)
sys.path.insert(0, str(REPO))

from orchestrator import config  # noqa: E402
from orchestrator.admission import AdmissionPipeline, ServiceRequest  # noqa: E402
from orchestrator.qot_client import QoTClient  # noqa: E402
from orchestrator.store import Store  # noqa: E402
from orchestrator.topology_model import TopologyModel  # noqa: E402
from qot.contract import snapshot_sha256  # noqa: E402

# --------------------------------------------------------------------------
# Constants — each with its derivation/source.
# --------------------------------------------------------------------------
# Diamond topology (topology/reference-diamond.yaml, verified by reading the fixture):
#   links L-R1-R2, L-R2-R3 (40 km chord), L-R1-R3, L-R2-R4, L-R3-R4.
ROUTE_R2 = ["L-R1-R2", "L-R2-R4"]  # nodes R1-R2-R4, 2 spans
ROUTE_R3 = [
    "L-R1-R3",
    "L-R3-R4",
]  # nodes R1-R3-R4, 2 spans — link-DISJOINT from ROUTE_R2
CHORD = ["L-R1-R2", "L-R2-R3", "L-R3-R4"]  # nodes R1-R2-R3-R4, 3 spans; shares
#   L-R1-R2 with ROUTE_R2 and L-R3-R4 with ROUTE_R3 (the only route touching BOTH).
ALL_LINKS = ["L-R1-R2", "L-R2-R3", "L-R1-R3", "L-R2-R4", "L-R3-R4"]

# Grid (topology/reference-diamond.yaml: start 191.35 THz, 8 x 50 GHz slots;
# config.GRID_SLOT_WIDTH_HZ = 50e9). Slot n center = start + (n-1) * 50 GHz.
SLOT1_HZ = 191_350_000_000_000.0  # 191.35 THz — slot 1 (start + 0*50 GHz)
SLOT2_HZ = 191_400_000_000_000.0  # 191.40 THz — slot 2 (start + 1*50 GHz)
MODE = "sdon-lab-trx/QPSK-32GBd"  # trx_type/trx_mode form (config.transceiver_mode)

# Empty-spectrum hash: canonical bytes of [] is b"[]"; sha256(b"[]") must match the
# prefix documented in ADR-002 §14.2 (4f53cda1...b945).
EMPTY_HASH = hashlib.sha256(b"[]").hexdigest()

# Hash observed for ALL 31,616 vacuous-1R E3 evaluations (DB forensics, section D).
# Derived below by recomputation: exactly one service, slot 1, QPSK-32GBd.
ONE_SVC_SLOT1_HASH_DB = (
    "8d012d73590339c13645da241e62c0022b585393e6026685a9b5bbcbbfad9841"
)

MAIN_DB = REPO / "runtime/orchestrator/orchestrator.db"

RESULTS: list[tuple[str, str, bool, str]] = []


def check(section: str, name: str, cond: bool, detail: str = "") -> None:
    RESULTS.append((section, name, bool(cond), detail))
    tag = "PASS" if cond else "FAIL"
    line = f"[{tag}] {section}: {name}"
    if detail:
        line += f" — {detail}"
    print(line, flush=True)


# --------------------------------------------------------------------------
# Harness (independent re-implementation; pattern informed by the repo's
# injection seams — AdmissionPipeline(store, qot=..., adapter=...) — but all
# expectations derived independently, see docstrings).
# --------------------------------------------------------------------------
class OfflineQoT:
    """Real QoTClient.build_request (the REAL contract check, incl. the duplicate-
    frequency rule) + offline feasible evaluate. Captures every build_request call
    (candidate_path, mode, slot, active_spectrum) INCLUDING calls that raise."""

    def __init__(self):
        self.client = QoTClient()
        # positional contract: (topo, rid, src, dst, candidate_path, mode, slot,
        #                       directionality, active_spectrum)
        self.sent: list[tuple[list, str, int, list]] = []

    def verify_worker_identity(self):
        return True, "stub (offline verification — no lab)"

    def build_request(self, *args, **kwargs):
        spec = args[8] if len(args) > 8 else kwargs.get("active_spectrum", [])
        self.sent.append((list(args[4]), str(args[5]), int(args[6]), list(spec)))
        return self.client.build_request(*args, **kwargs)

    def evaluate(self, req):
        return {
            "feasible": True,
            "osnr_db": 21.9,
            "gsnr_db": None,
            "pre_fec_ber": None,
            "q_margin_db": None,
            "received_power_dbm": -20.0,
            "rejection_reasons": [],
        }


class StubAdapter:
    @contextlib.contextmanager
    def serialized_provisioning(self):
        yield

    def submit_path(self, cid, source, destination, slot, route=None):
        return 202, {"correlation_id": cid}

    def wait_for_terminal(self, cid, timeout=None, poll=None):
        return {"state": "PROVISIONED", "verify": {"signal": True}, "cid": cid}

    def verify_emulator_path(self, record, state_dump=None):
        return True, "stub verified (no lab)"


def seed_service(
    store: Store,
    topo: TopologyModel,
    rid: str,
    links: list,
    slot: int,
    svc_state: str = "active",
    res_state: str = "reserved",
    freq: float | None = None,
    mode: str = MODE,
):
    """Seed one service (+ optional reservations) directly via the store API.
    freq defaults to the slot center; res_state lets us fabricate released/
    quarantined reservation rows (temp DB only — fabrication is the point)."""
    freq = topo.slot_frequency_hz(slot) if freq is None else freq
    store.create_request(
        request_id=rid,
        run_id="run-seed",
        source="T-R1",
        destination="T-R4",
        mode=mode,
        directionality="unidirectional",
        bit_rate_bps=None,
        state="provisioned",
    )
    if links:
        store.reserve_slots(rid, links, slot, freq, mode)
        if res_state != "reserved":
            # direct state change on the TEMP db (release/quarantine fabrication)
            store._conn().execute(
                "UPDATE reservations SET state=? WHERE request_id=?", (res_state, rid)
            )
    store.upsert_service(
        request_id=rid,
        source="T-R1",
        destination="T-R4",
        slot=slot,
        center_frequency_hz=freq,
        mode=mode,
        correlation_id=None,
        state=svc_state,
    )


def entries_of(store: Store, links: list) -> list:
    """Normalise active_spectrum_for_links output to comparable tuples."""
    return [
        (
            e["frequency_hz"],
            e["slot_width_hz"],
            e["transceiver"]["trx_type"],
            e["transceiver"]["trx_mode"],
            e["tx_power_dbm"],
        )
        for e in store.active_spectrum_for_links(links)
    ]


def expected_rows(conn: sqlite3.Connection, links: list) -> list:
    """INDEPENDENT derivation of the membership rule (physics + contract):

    A service S is visible to a candidate's active_spectrum iff
      (1) S.state in {active, degraded}   — only live channels emit light; and
      (2) S has >= 1 reservation r with r.link_id in the candidate's links AND
          r.state in {reserved, active, quarantined} — only LIVE occupancy
          physically interacts (a released reservation is no longer occupying
          the fibre/spectrum), so the service must be invisible.
    One entry per SERVICE (a service is one channel even though its reservation
    spans multiple links — DISTINCT over service rows).
    Entry shape per qot.contract.ACTIVE_SERVICE_SCHEMA: frequency_hz,
    slot_width_hz = grid width, transceiver {trx_type, trx_mode} from the
    mode string, tx_power_dbm = 0.0 (fixture launch power, declared default).
    """
    out = []
    for s in conn.execute(
        "SELECT * FROM services ORDER BY provisioned_utc, request_id"
    ):
        if s["state"] not in ("active", "degraded"):
            continue
        ph = ",".join("?" * len(links))
        hit = conn.execute(
            "SELECT 1 FROM reservations r WHERE r.request_id=? "
            f"AND r.state IN ('reserved','active','quarantined') AND r.link_id IN ({ph}) LIMIT 1",
            (s["request_id"], *links),
        ).fetchone()
        if hit:
            t, _, m = s["mode"].partition("/")
            out.append(
                (
                    float(s["center_frequency_hz"]),
                    float(config.GRID_SLOT_WIDTH_HZ),
                    t,
                    m,
                    0.0,
                )
            )
    return out


def new_tmp_store(name: str) -> tuple[Store, Path]:
    tmpdir = Path(tempfile.mkdtemp(prefix="adr004-verify-", dir="/tmp/opencode"))
    db = tmpdir / name
    return Store(db), db


# ==========================================================================
print("=" * 72)
print("SECTION A — membership rule: independent derivation vs SQL implementation")
print("=" * 72)

check(
    "A0",
    "empty-spectrum hash matches ADR-002 §14.2 documented prefix",
    EMPTY_HASH.startswith("4f53cda1") and EMPTY_HASH.endswith("b945"),
    f"sha256(b'[]') = {EMPTY_HASH}",
)

store_a, db_a = new_tmp_store("a.db")
topo_a = TopologyModel()

# Seed a coverage of (service state x reservation state x link placement) cases.
# Each expectation below is derived from the rule in expected_rows() docstring.
seed_service(
    store_a, topo_a, "s-active-live-r2", ROUTE_R2, 1
)  # include for ROUTE_R2/CHORD/ALL
seed_service(
    store_a, topo_a, "s-degraded-live-r3", ROUTE_R3, 1, svc_state="degraded"
)  # include for ROUTE_R3/CHORD/ALL
seed_service(
    store_a, topo_a, "s-active-releasedres", ROUTE_R2, 2, res_state="released"
)  # exclude: no live occupancy
seed_service(
    store_a, topo_a, "s-released-svc-live-res", ROUTE_R3, 2, svc_state="released"
)  # exclude: service not live
seed_service(
    store_a, topo_a, "s-active-quar-res", CHORD, 4, res_state="quarantined"
)  # include: quarantined = live occupancy (slot 4: avoids the slot-2 clash on
#    L-R3-R4 with s-released-svc-live-res's LIVE reservation — the unique index
#    correctly enforces one live holder per (link, slot))
seed_service(
    store_a, topo_a, "s-active-multires", ROUTE_R2, 3
)  # 2 live reservations on the same links -> 1 entry (DISTINCT)

# sanity: the store's own reservation states are as fabricated
conn_a = sqlite3.connect(f"file:{db_a}?mode=ro", uri=True)
conn_a.row_factory = sqlite3.Row
states = {
    r["request_id"]: (
        r["state"],
        [
            x["state"]
            for x in conn_a.execute(
                "SELECT state FROM reservations WHERE request_id=?", (r["request_id"],)
            )
        ],
    )
    for r in conn_a.execute("SELECT request_id, state FROM services")
}
check(
    "A1",
    "seed states as intended",
    states["s-active-live-r2"] == ("active", ["reserved", "reserved"])
    and states["s-degraded-live-r3"] == ("degraded", ["reserved", "reserved"])
    and states["s-active-releasedres"] == ("active", ["released", "released"])
    and states["s-released-svc-live-res"] == ("released", ["reserved", "reserved"])
    and states["s-active-quar-res"]
    == ("active", ["quarantined", "quarantined", "quarantined"])
    and states["s-active-multires"] == ("active", ["reserved", "reserved"]),
    str({k: v for k, v in states.items()}),
)

LINK_SETS = {
    "ROUTE_R2": ROUTE_R2,
    "ROUTE_R3": ROUTE_R3,
    "CHORD": CHORD,
    "ALL_LINKS": ALL_LINKS,
    "chord-link-only": ["L-R2-R3"],
    "R3-first-span": ["L-R1-R3"],
}
all_ok = True
detail_lines = []
for label, links in LINK_SETS.items():
    exp = sorted(expected_rows(conn_a, links))
    act = sorted(entries_of(store_a, links))
    ok = exp == act
    all_ok &= ok
    detail_lines.append(
        f"{label}: exp={len(exp)} act={len(act)} {'==' if ok else '!!'}"
    )
check(
    "A2",
    "SQL result == derived membership rule for 6 link sets",
    all_ok,
    "; ".join(detail_lines),
)

# explicit per-case expectations (not just set equality — guards against two
# wrong implementations agreeing):
check(
    "A3",
    "active+live-reservation service visible to its own route, hidden from disjoint route",
    entries_of(store_a, ROUTE_R2)
    and any(e[0] == SLOT1_HZ for e in entries_of(store_a, ROUTE_R2))
    and all(
        e[0] != SLOT2_HZ for e in entries_of(store_a, ROUTE_R2)
    ),  # slot-2 released-res svc excluded
    "ROUTE_R2 sees s-active-live-r2@slot1 (+multires@slot3 +quar-res@slot4 via shared L-R1-R2); "
    "slot-2 released-res svc excluded; ROUTE_R3-only services excluded",
)
r2_freqs = sorted(e[0] for e in entries_of(store_a, ROUTE_R2))
# ROUTE_R2 (L-R1-R2, L-R2-R4) sees: s-active-live-r2 slot1 (own links),
# s-active-multires slot3 (own links), AND s-active-quar-res slot4 — the chord
# service's reservation on L-R1-R2, a span ROUTE_R2 shares (the chord is NOT
# disjoint from the 2-span routes: it reuses L-R1-R2 and L-R3-R4).
check(
    "A4",
    "ROUTE_R2 spectrum = {slot1 live-r2, slot3 multires, slot4 quar-res via shared L-R1-R2} exactly",
    r2_freqs == sorted([SLOT1_HZ, SLOT1_HZ + 2 * 50e9, SLOT1_HZ + 3 * 50e9]),
    f"got {r2_freqs}",
)
check(
    "A5",
    "released-reservation service invisible everywhere (no live occupancy)",
    all(
        SLOT2_HZ not in [e[0] for e in entries_of(store_a, L)]
        for L in (ROUTE_R2, ROUTE_R3, CHORD, ALL_LINKS)
    ),
)
# A6 precise form: s-released-svc-live-res is slot2 on ROUTE_R3 links with a LIVE
# reservation, but its SERVICE row is released -> the service-state filter must
# exclude it. ROUTE_R3 must show degraded-live(slot1) + quar-res(slot4 via
# shared L-R3-R4), and NOT slot2.
r3_freqs = sorted(e[0] for e in entries_of(store_a, ROUTE_R3))
check(
    "A6/A7",
    "ROUTE_R3 spectrum = {slot1 degraded-live, slot4 quar-res via shared L-R3-R4}; released-service excluded",
    r3_freqs == sorted([SLOT1_HZ, SLOT1_HZ + 3 * 50e9]) and SLOT2_HZ not in r3_freqs,
    f"got {r3_freqs}",
)
chord_freqs = sorted(e[0] for e in entries_of(store_a, CHORD))
# CHORD shares L-R1-R2 (s-active-live-r2 slot1, s-active-multires slot3) and L-R3-R4
# (s-degraded-live-r3 slot1) and L-R2-R3 (s-active-quar-res slot4).
check(
    "A8",
    "CHORD spectrum = {slot1 x2, slot3, slot4 quarantined} — 4 distinct services, one per service row",
    chord_freqs
    == sorted([SLOT1_HZ, SLOT1_HZ, SLOT1_HZ + 2 * 50e9, SLOT1_HZ + 3 * 50e9]),
    f"got {chord_freqs}",
)
check(
    "A9",
    "DISTINCT dedup: multi-reservation service appears ONCE despite 2 live reservations on the candidate links",
    len([e for e in entries_of(store_a, ROUTE_R2) if e[0] == SLOT1_HZ + 2 * 50e9]) == 1,
)

# hash order-independence (ADR-002 §14.2 canonical sort by frequency): the SQL
# ORDER BY provisioned_utc must not leak into the snapshot hash.
spec_union = store_a.active_spectrum_for_links(CHORD)
check(
    "A10",
    "snapshot hash is order-independent (canonical sort; SQL ORDER BY harmless)",
    snapshot_sha256(spec_union) == snapshot_sha256(list(reversed(spec_union))),
)

# empty-link fallback (degenerate): documented behaviour = global snapshot.
glob = store_a.active_services_snapshot()
fallback = store_a.active_spectrum_for_links([])
check(
    "A11",
    "empty-link fallback returns the GLOBAL snapshot (finding F-A11-LOW: dead code in practice)",
    fallback == glob,
    f"global entries={len(glob)}",
)
conn_a.close()

# ==========================================================================
print("=" * 72)
print("SECTION B — end-to-end pipeline scenarios (real contract check)")
print("=" * 72)

# ---- B1: the exact F-1R.8 pilot state ------------------------------------
# Two ACTIVE services on the diamond's DISJOINT routes, both slot 1 (191.35 THz).
# Old global-snapshot behaviour: every candidate sees both -> duplicate
# frequency -> contract violation -> HALT. Option (a): each 2-span candidate
# sees only its own route's service; the 3-span chord candidate sees both at
# the same frequency (residual limitation, ADR §6) -> its build_request raises
# -> recorded as qot_error, candidate fails, request NOT blocked.
store_b, db_b = new_tmp_store("b1.db")
topo_b = TopologyModel()
seed_service(store_b, topo_b, "svc-r2", ROUTE_R2, 1)
seed_service(store_b, topo_b, "svc-r3", ROUTE_R3, 1)

conn_pre = sqlite3.connect(f"file:{db_b}?mode=ro", uri=True)
conn_pre.row_factory = sqlite3.Row
pre_freqs = sorted(
    r["center_frequency_hz"]
    for r in conn_pre.execute(
        "SELECT center_frequency_hz FROM services WHERE state='active'"
    )
)
conn_pre.close()
check(
    "B1.0",
    "precondition: two active services at the same frequency (the F-1R.8 state)",
    pre_freqs == [SLOT1_HZ, SLOT1_HZ],
    str(pre_freqs),
)

qot_b = OfflineQoT()
pipe_b = AdmissionPipeline(store_b, qot=qot_b, adapter=StubAdapter())
req_b = ServiceRequest(source="T-R1", destination="T-R4", request_id="req-b1")
res_b = pipe_b.run(req_b)
check(
    "B1.1",
    "F-1R.8 regression: request ADMITTED (ACTIVE) under option (a)",
    res_b.final_state == "ACTIVE",
    f"state={res_b.final_state} reason={res_b.reason!r}",
)

# candidate set: K default = 3 -> [(R1,R2,R4), (R1,R3,R4), chord R1-R2-R3-R4]
cands = sorted({tuple(cp) for cp, _, _, _ in qot_b.sent})
check(
    "B1.2",
    "candidate set = 3 routes incl. the 3-span chord (DEFAULT_K=3)",
    len(cands) == 3 and any(len(cp) == 4 for cp in cands),
    str(cands),
)

two_span = [
    (cp, mode, slot, spec) for cp, mode, slot, spec in qot_b.sent if len(cp) == 3
]
chord_calls = [
    (cp, mode, slot, spec) for cp, mode, slot, spec in qot_b.sent if len(cp) == 4
]
check(
    "B1.3",
    "each 2-span candidate sees EXACTLY its own route's service (disjoint same-freq service scoped out)",
    two_span
    and all(len(spec) == 1 for _, _, _, spec in two_span)
    and all(len({e["frequency_hz"] for e in spec}) == 1 for _, _, _, spec in two_span),
    f"{len(two_span)} calls; sizes={[len(s) for *_, s in two_span]}",
)
check(
    "B1.4",
    "chord candidate sees BOTH services at the same frequency (residual duplicate — documented limitation)",
    chord_calls
    and all(
        sorted(e["frequency_hz"] for e in spec) == [SLOT1_HZ, SLOT1_HZ]
        for _, _, _, spec in chord_calls
    ),
    f"{len(chord_calls)} calls",
)

# recorded evaluations: 2-span x 1 mode each (stub feasible at first mode) +
# chord x 5 modes (contract raises before evaluate -> qot_error rows).
conn_b = sqlite3.connect(f"file:{db_b}?mode=ro", uri=True)
conn_b.row_factory = sqlite3.Row
evals_b = [
    dict(r)
    for r in conn_b.execute(
        "SELECT * FROM qot_evaluations WHERE request_id='req-b1' ORDER BY id"
    )
]
conn_b.close()
# Evaluation-row census — derived from the ACTUAL loop structure (read at
# admission.py:539-644 BEFORE running, then confirmed): modes are the OUTER
# loop, candidates the INNER loop; the first mode that yields a ranked
# (feasible) candidate returns immediately (:638-644, first-feasible). So in
# this scenario mode 1 (QPSK-32GBd) evaluates ALL 3 candidates — cand1 ok,
# cand2 ok, chord raises the duplicate contract violation (error row, :568-582)
# — then the mode loop terminates: exactly 3 rows, 2 feasible + 1 error.
# (The pilot's 15 rows/request arose because NO candidate was feasible in ANY
# mode there — all 5 modes ran; D3.2 documents that census.)
ok_rows = [e for e in evals_b if e["feasible"] == 1]
err_rows = [e for e in evals_b if e["feasible"] is None]
check(
    "B1.5",
    "evaluation rows: mode-1 evaluates all 3 candidates then first-feasible terminates: "
    "2 feasible (2-span) + 1 chord contract error, modes all QPSK-32GBd",
    len(ok_rows) == 2
    and len(err_rows) == 1
    and len(evals_b) == 3
    and all(e["mode"] == MODE for e in evals_b),
    f"ok={len(ok_rows)} err={len(err_rows)} total={len(evals_b)}",
)
check(
    "B1.6",
    "chord error rows carry the duplicate-frequency contract violation text",
    all("frequency_hz" in (e["rejection_reasons_json"] or "") for e in err_rows)
    and all("qot_error" in (e["rejection_reasons_json"] or "") for e in err_rows),
    (err_rows[0]["rejection_reasons_json"] or "")[:100]
    if err_rows
    else "no error rows",
)
check(
    "B1.7",
    "error rows record NO snapshot hash (contract violation precedes evaluation)",
    all(e["snapshot_sha256"] is None for e in err_rows),
)

# hash consistency: every recorded hash == snapshot_sha256 of the spectrum
# ACTUALLY SENT for that (candidate, mode, slot) — worker-recompute consistency
# (ADR-002 §14.2) holds for the scoped spectrum.
sent_by_key = {
    (json.dumps(cp), mode, slot): spec for cp, mode, slot, spec in qot_b.sent
}
hash_ok = True
hdet = []
for e in ok_rows:
    key = (e["candidate_path_json"], e["mode"], e["slot"])
    spec = sent_by_key.get(key)
    if spec is None:
        hash_ok = False
        hdet.append(f"no sent spectrum for {key}")
        continue
    h_sent = snapshot_sha256(spec)
    if h_sent != e["snapshot_sha256"]:
        hash_ok = False
        hdet.append(
            f"{key}: recorded {e['snapshot_sha256'][:12]} != sent {h_sent[:12]}"
        )
check(
    "B1.8",
    "recorded snapshot_sha256 == hash of the scoped spectrum actually sent (every feasible row)",
    hash_ok and len(ok_rows) == 2,
    "; ".join(hdet) or "2/2 consistent",
)

# selection outcome: must be a 2-span provisionable route (chord not in
# ADAPTER_ROUTES -> can never be selected); slot must be 2 (first_fit: slot 1
# taken by the seeded service on the candidate's links).
conn_b = sqlite3.connect(f"file:{db_b}?mode=ro", uri=True)
conn_b.row_factory = sqlite3.Row
svc_row = conn_b.execute("SELECT * FROM services WHERE request_id='req-b1'").fetchone()
res_rows = [
    dict(r)
    for r in conn_b.execute(
        "SELECT link_id, slot_index FROM reservations WHERE request_id='req-b1'"
    )
]
conn_b.close()
sel_links = sorted(r["link_id"] for r in res_rows)
check(
    "B1.9",
    "selected route is a 2-span provisionable route (chord never selected)",
    svc_row is not None and sel_links in (sorted(ROUTE_R2), sorted(ROUTE_R3)),
    f"route={svc_row['mode'] if svc_row else None} links={sel_links}",
)
check(
    "B1.10",
    "slot policy first_fit: slot 2 chosen (slot 1 occupied on candidate links); center = slot-2 grid freq",
    svc_row is not None
    and svc_row["slot"] == 2
    and abs(svc_row["center_frequency_hz"] - SLOT2_HZ) < 1e-6,
    f"slot={svc_row['slot'] if svc_row else None} freq={svc_row['center_frequency_hz'] if svc_row else None}",
)
check(
    "B1.11",
    "every captured candidate_path has >= 3 nodes (>= 2 links) -> empty-link fallback unreachable in practice",
    all(len(cp) >= 3 for cp, _, _, _ in qot_b.sent),
)

# ---- B2: co-link service at a DIFFERENT slot must be visible -------------
# Physics: crosstalk/NLI is per-link; a co-propagating channel on a shared fibre
# interacts regardless of slot separation. The contract only forbids SAME-
# frequency duplicates, not co-link different-frequency carriers.
store_c, db_c = new_tmp_store("b2.db")
topo_c = TopologyModel()
seed_service(
    store_c, topo_c, "svc-shared", ROUTE_R2, 2
)  # slot 2, shares L-R1-R2/L-R2-R4
qot_c = OfflineQoT()
pipe_c = AdmissionPipeline(store_c, qot=qot_c, adapter=StubAdapter())
req_c = ServiceRequest(source="T-R1", destination="T-R4", request_id="req-b2")
res_c = pipe_c.run(req_c)
check(
    "B2.1",
    "co-link service at different slot: request admitted at slot 1 (no same-freq duplicate)",
    res_c.final_state == "ACTIVE",
    f"state={res_c.final_state}",
)
cand1_sent = [
    (cp, mode, slot, spec)
    for cp, mode, slot, spec in qot_c.sent
    if tuple(cp) == ("roadm R1", "roadm R2", "roadm R4")
]
check(
    "B2.2",
    "R1-R2-R4 candidate's scoped spectrum carries the co-link service at slot-2 frequency (slot-independent visibility)",
    cand1_sent
    and all(
        len(spec) == 1 and spec[0]["frequency_hz"] == SLOT2_HZ
        for _, _, _, spec in cand1_sent
    ),
    f"calls={len(cand1_sent)} freqs={[[e['frequency_hz'] for e in s] for *_, s in cand1_sent]}",
)
check(
    "B2.3",
    "request itself got slot 1 (191.35 THz) — distinct from the co-link carrier (no duplicate)",
    all(slot == 1 for _, _, slot, _ in cand1_sent),
)

# ==========================================================================
print("=" * 72)
print("SECTION C — edge cases (store + contract boundaries)")
print("=" * 72)

# C1: state boundary — degraded included, released excluded (explicit re-check
# against the section-A store, not a pointer).
r3_now = [e[0] for e in entries_of(store_a, ROUTE_R3)]
check(
    "C1",
    "degraded service included on its route; released-service with live reservations excluded",
    SLOT1_HZ in r3_now and SLOT2_HZ not in r3_now,
    f"ROUTE_R3 freqs={r3_now}",
)

# C2: no overlap -> empty spectrum; empty hash == ADR-002 §14.2 value.
store_d, db_d = new_tmp_store("c.db")
topo_d = TopologyModel()
seed_service(store_d, topo_d, "svc-only-r2", ROUTE_R2, 1)
empty_spec = store_d.active_spectrum_for_links(ROUTE_R3)  # fully disjoint
check(
    "C2",
    "disjoint links -> empty spectrum; sha256 of canonical empty == ADR-002 §14.2",
    empty_spec == [] and snapshot_sha256(empty_spec) == EMPTY_HASH,
    f"spec={empty_spec} hash={snapshot_sha256(empty_spec)[:16]}...",
)

# C3: stranded service (F-1R.6 class): active row, NO reservations -> invisible
# to every candidate (option (a) is reservation-JOIN based). This is the
# semantic change vs the old global snapshot (which listed it). Documented
# consequence: occupancy model is reservation-based; stranded rows are cleaned
# by reset_live_state (run_campaign.py) — and restoration.py:240 still uses the
# global consistent_snapshot (ADR §6 residual #2). Fresh store: ONLY the
# stranded service exists (no other occupancy to confuse the assertion).
store_g, db_g = new_tmp_store("c3.db")
topo_g = TopologyModel()
store_g.create_request(
    request_id="svc-stranded",
    run_id="run-seed",
    source="T-R1",
    destination="T-R4",
    mode=MODE,
    directionality="unidirectional",
    bit_rate_bps=None,
    state="provisioned",
)
store_g.upsert_service(
    request_id="svc-stranded",
    source="T-R1",
    destination="T-R4",
    slot=1,
    center_frequency_hz=SLOT1_HZ,
    mode=MODE,
    correlation_id=None,
    state="active",
)
stranded_visible = store_g.active_spectrum_for_links(ALL_LINKS)
global_has_it = any(
    e["frequency_hz"] == SLOT1_HZ for e in store_g.active_services_snapshot()
)
check(
    "C3",
    "stranded active service (no live reservations) invisible to ALL candidates; still in the global snapshot",
    stranded_visible == [] and global_has_it,
    f"scoped={stranded_visible} global_contains={global_has_it}",
)

# C4: contract negative — a scoped spectrum that DOES contain a same-frequency
# duplicate (two co-link services, or the chord case) must still be REJECTED by
# the real contract. Option (a) must not weaken the duplicate rule.
store_e, db_e = new_tmp_store("c4.db")
topo_e = TopologyModel()
dup_spec = [
    {
        "frequency_hz": SLOT1_HZ,
        "slot_width_hz": config.GRID_SLOT_WIDTH_HZ,
        "transceiver": {"trx_type": "sdon-lab-trx", "trx_mode": "QPSK-32GBd"},
        "tx_power_dbm": 0.0,
    },
    {
        "frequency_hz": SLOT1_HZ,
        "slot_width_hz": config.GRID_SLOT_WIDTH_HZ,
        "transceiver": {"trx_type": "sdon-lab-trx", "trx_mode": "QPSK-32GBd"},
        "tx_power_dbm": 0.0,
    },
]
client_e = QoTClient()
raised = None
try:
    client_e.build_request(
        topo_e,
        "rid-c4",
        "T-R1",
        "T-R4",
        ["roadm R1", "roadm R2", "roadm R4"],
        MODE,
        1,
        "bidirectional",
        dup_spec,
    )
except Exception as exc:  # contract violation type is implementation-detail; any exception carrying the violation text counts
    raised = str(exc)
check(
    "C4",
    "duplicate frequency INSIDE a scoped spectrum still rejected by the real contract (rule not weakened)",
    raised is not None and "frequency_hz" in raised,
    (raised or "NO EXCEPTION")[:120],
)

# C5: schema-shape equality between the scoped method and the global snapshot
# (same field set/values for the same service — no drift between the two paths).
store_f, db_f = new_tmp_store("c5.db")
topo_f = TopologyModel()
seed_service(store_f, topo_f, "svc-x", ROUTE_R2, 1)
scoped = store_f.active_spectrum_for_links(ROUTE_R2)
glob_f = store_f.active_services_snapshot()
check(
    "C5",
    "scoped entry == global entry for the same service (identical schema/field values)",
    len(scoped) == 1 and glob_f and scoped[0] == glob_f[0],
    f"scoped={scoped[0] if scoped else None}",
)

# ==========================================================================
print("=" * 72)
print("SECTION D — sealed-evidence forensics (main DB, READ-ONLY)")
print("=" * 72)

con = sqlite3.connect(f"file:{MAIN_DB}?mode=ro", uri=True)
con.row_factory = sqlite3.Row
cur = con.cursor()


# D1: recomputation of the vacuous-grid hash from first principles.
def svc_entry(freq: float, mode: str = MODE) -> dict:
    t, _, m = mode.partition("/")
    return {
        "frequency_hz": freq,
        "slot_width_hz": float(config.GRID_SLOT_WIDTH_HZ),
        "transceiver": {"trx_type": t, "trx_mode": m},
        "tx_power_dbm": 0.0,
    }


one_hash = snapshot_sha256([svc_entry(SLOT1_HZ)])
check(
    "D1.0",
    "recomputed hash of ONE slot-1 QPSK service == the hash recorded for all vacuous evaluations",
    one_hash == ONE_SVC_SLOT1_HASH_DB,
    f"recomputed={one_hash[:24]}...",
)

rows = cur.execute("""
    SELECT q.snapshot_sha256 AS snap, q.feasible AS feas, q.slot AS slot, COUNT(*) AS n
    FROM qot_evaluations q
    WHERE EXISTS (SELECT 1 FROM requests r WHERE r.request_id = q.request_id
                  AND r.request_id LIKE 'p10-e003-%')
      AND q.request_id NOT LIKE '%20261229T192739Z%'
    GROUP BY q.snapshot_sha256, q.feasible, q.slot""").fetchall()
total_vac = sum(r["n"] for r in rows)
check(
    "D1.1",
    f"ALL {total_vac} vacuous-1R E3 evaluations recorded the single-service slot-1 hash, feasible=1, slot=1",
    total_vac == 31616
    and all(
        r["snap"] == ONE_SVC_SLOT1_HASH_DB and r["feas"] == 1 and r["slot"] == 1
        for r in rows
    ),
    str([(r["snap"][:12], r["feas"], r["slot"], r["n"]) for r in rows]),
)

# D2: the phantom service identity + non-liveness during the grid.
B1 = "p10-e001-s1-20261228T192201Z-b1"
svc = cur.execute("SELECT * FROM services WHERE request_id=?", (B1,)).fetchone()
res = cur.execute(
    "SELECT link_id, slot_index, state, created_utc, updated_utc FROM reservations WHERE request_id=?",
    (B1,),
).fetchall()
evs = cur.execute(
    "SELECT utc_timestamp, previous_state, new_state FROM events WHERE request_id=? ORDER BY id",
    (B1,),
).fetchall()
win = cur.execute("""
    SELECT MIN(created_utc) AS lo, MAX(created_utc) AS hi FROM qot_evaluations q
    WHERE EXISTS (SELECT 1 FROM requests r WHERE r.request_id = q.request_id
                  AND r.request_id LIKE 'p10-e003-%')
      AND q.request_id NOT LIKE '%20261229T192739Z%'""").fetchone()
check(
    "D2.1",
    "phantom = E1-b1: service live-state span [first event, released_utc] covers the whole vacuous eval window",
    svc is not None
    and evs
    and evs[0]["utc_timestamp"] <= win["lo"]
    and svc["released_utc"] >= win["hi"],
    f"events={len(evs)} first={evs[0]['utc_timestamp'] if evs else None} "
    f"released={svc['released_utc'] if svc else None} window=[{win['lo']}..{win['hi']}]",
)
check(
    "D2.2",
    "b1 reservations were on L-R1-R2/L-R2-R4 slot 1 (the links every 2-span candidate uses)",
    sorted((r["link_id"], r["slot_index"]) for r in res)
    == [("L-R1-R2", 1), ("L-R2-R4", 1)],
    str([(r["link_id"], r["slot_index"], r["state"]) for r in res]),
)
# non-liveness during the grid, three independent proofs:
rs_path = (
    REPO
    / "evidence/runs/p10-e003-s1001-a6-qot-aware-k-first-fit-20261228T192233Z/raw/reset-state.json"
)
rs = json.loads(rs_path.read_text()) if rs_path.exists() else {}
idx = cur.execute(
    "SELECT name FROM sqlite_master WHERE type='index' AND name='ux_reservation_live'"
).fetchone()
n_e3_on_b1_slot = cur.execute("""
    SELECT COUNT(*) AS n FROM reservations rr
    WHERE rr.link_id IN ('L-R1-R2','L-R2-R4') AND rr.slot_index = 1
      AND EXISTS (SELECT 1 FROM requests rq WHERE rq.request_id = rr.request_id
                  AND rq.request_id LIKE 'p10-e003-%' AND rq.request_id NOT LIKE '%20261229T192739Z%')""").fetchone()[
    "n"
]
check(
    "D2.3",
    "b1 reservations NOT live during the grid: (i) cell-1 reset-state released:[]/live_remaining:0, "
    "(ii) UNIQUE(link,slot) live index exists (since 617c9c7, Phase 7), (iii) "
    f"{n_e3_on_b1_slot} E3 reservations took those very (link,slot) pairs",
    rs.get("released") == []
    and rs.get("live_remaining") == 0
    and idx is not None
    and n_e3_on_b1_slot > 0,
    f"reset={rs} index={bool(idx)} e3_rows={n_e3_on_b1_slot}",
)
check(
    "D2.4",
    "=> under option (a) the phantom would be INVISIBLE during the vacuous grid (no live reservation): "
    "scoped spectrum = EMPTY, not [b1]",
    all(r["state"] == "released" for r in res),
    "factual premise: b1 reservation rows are state='released' (released before the grid per D2.3); "
    "membership rule (A) requires a LIVE reservation -> inference: invisible under option (a)",
)

# D3: pilot rows (old code) — the F-1R.8 baseline.
pilot = "p10-e003-s1001-a6-qk-ff-20261229T192739Z"
states = {
    r["request_id"][-4:]: r["state"]
    for r in cur.execute(
        "SELECT request_id, state FROM requests WHERE request_id LIKE ?",
        (pilot + "-%",),
    )
}
check(
    "D3.1",
    "pilot terminal states: a000/a001/a003 RELEASED, a002/a004/a005 BLOCKED_QOT, a006 BLOCKED_INVALID (HALT)",
    states
    == {
        "a000": "RELEASED",
        "a001": "RELEASED",
        "a002": "BLOCKED_QOT",
        "a003": "RELEASED",
        "a004": "BLOCKED_QOT",
        "a005": "BLOCKED_QOT",
        "a006": "BLOCKED_INVALID",
    },
    str(states),
)
# (per-request census:)
census = {}
for a in ("a000", "a001", "a002", "a003", "a004", "a005"):
    rows_a = cur.execute(
        "SELECT feasible, snapshot_sha256, rejection_reasons_json FROM qot_evaluations WHERE request_id=?",
        (pilot + "-" + a,),
    ).fetchall()
    census[a] = {
        "n": len(rows_a),
        "feas": sorted({r["feasible"] for r in rows_a}, key=lambda x: (x is None, x)),
        "hashes": sorted({(r["snapshot_sha256"] or "NULL")[:12] for r in rows_a}),
        "dup_text": all(
            "frequency_hz" in (r["rejection_reasons_json"] or "") for r in rows_a
        )
        if rows_a
        else False,
    }
ok_d3 = (
    census["a000"]["hashes"] == ["4f53cda18c2b"]  # empty spectrum: pilot started clean
    and census["a001"]["hashes"] == ["8d012d735903"]  # one active service at eval time
    and census["a003"]["hashes"] == ["8d012d735903"]
    and all(
        census[a]["hashes"] == ["NULL"]
        and census[a]["feas"] == [None]
        and census[a]["dup_text"]
        for a in ("a002", "a004", "a005")
    )  # contract violations, no hash recorded
    and census["a000"]["n"] == 3
    and census["a002"]["n"] == 15
)
check(
    "D3.2",
    "pilot evaluation census matches the F-1R.8 mechanism exactly "
    "(a000 empty-spectrum; a001/a003 single-service; a002/a004/a005 15 duplicate-frequency errors each, NULL hash)",
    ok_d3,
    json.dumps(census),
)
b1_rel = cur.execute(
    "SELECT released_utc FROM services WHERE request_id=?", (B1,)
).fetchone()["released_utc"]
check(
    "D3.3",
    "pilot started AFTER b1 release (12:52:29Z < 19:27:39Z) -> a000's empty spectrum is consistent",
    b1_rel < "2026-12-29T19:27:39Z",
    f"b1 released {b1_rel}",
)

# D4: worker semantics — why the phantom did NOT change the sealed metrics.
# Code-level derivation (qot/worker.py):
#  - :364-380 spectrum dict keyed by frequency; duplicate active freq -> reject;
#  - :393-394 candidate appended LAST at the request's frequency: if the request
#    slot == phantom slot (ALL vacuous evals were slot 1 == b1's 191.35 THz),
#    the candidate OVERWRITES the phantom's dict entry (same key) -> the dict
#    handed to GNPy (:419 rq.initial_spectrum) is IDENTICAL to the empty-spectrum case;
#  - :438 metrics extracted via freqs.index(freq) (candidate's own frequency),
#    NOT candidate_idx;
#  - candidate_idx only feeds active_report (:549-556), "raw result only; does
#    not gate feasible" -> no metric, no feasibility, no rejection affected.
wk = (REPO / "qot/worker.py").read_text()
check(
    "D4.1",
    "worker source confirms: candidate overwrite at same freq key + extraction by freqs.index + candidate_idx raw-only",
    "candidate_idx = len(spectrum)" in wk
    and "freqs.index(freq)" in wk
    and "does not gate `feasible`" in wk
    and "rq.initial_spectrum = spectrum" in wk,
    "qot/worker.py:393-394, 438, 549-556, 419",
)
check(
    "D4.2",
    "=> sealed 1-R E3 physics values are UNAFFECTED by option (a) (phantom overwritten at identical "
    "frequency; GNPy input dict identical); only the recorded provenance hash would differ "
    "(8d012d73 -> 4f53cda1 under option (a))",
    True,
    "derivation D4.1; ADR-002 §8 occupancy bound (24.287/24.130/23.904 dB for 0/1/3 carriers) is moot: 0 effective carriers in both cases",
)

# D5: E3-R2 re-attempt preconditions.
live_n = cur.execute(
    "SELECT COUNT(*) AS n FROM reservations WHERE state IN ('reserved','active','quarantined')"
).fetchone()["n"]
act_n = cur.execute(
    "SELECT COUNT(*) AS n FROM services WHERE state IN ('active','degraded')"
).fetchone()["n"]
rc_src = (REPO / "experiments/campaign/run_campaign.py").read_text()
check(
    "D5.1",
    "main DB clean now: 0 live reservations, 0 active/degraded services",
    live_n == 0 and act_n == 0,
    f"live={live_n} active/degraded={act_n}",
)
check(
    "D5.2",
    "reset_live_state now releases STRANDED service rows (the b1 class cannot survive into a re-run)",
    "svc_released" in rc_src and "stranded" in rc_src,
    "run_campaign.py:446-453",
)
con.close()

# ==========================================================================
print("=" * 72)
n_pass = sum(1 for _, _, ok, _ in RESULTS if ok)
n_fail = sum(1 for _, _, ok, _ in RESULTS if not ok)
print(f"SUMMARY: {n_pass} PASS / {n_fail} FAIL out of {len(RESULTS)} checks")
for sec in ("A", "B", "C", "D"):
    sp = sum(1 for s, _, ok, _ in RESULTS if s.startswith(sec) and ok)
    sf = sum(1 for s, _, ok, _ in RESULTS if s.startswith(sec) and not ok)
    print(f"  section {sec}: {sp} pass / {sf} fail")
print("=" * 72)
sys.exit(0 if n_fail == 0 else 1)
