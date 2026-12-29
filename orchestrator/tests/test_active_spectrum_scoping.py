"""ADR-004 option (a): per-link/per-route active_spectrum scoping.

F-1R.8 (Campaign 1-R2 / E3-R2 pilot): with real spectrum concurrency, two
services on the reference-diamond's DISJOINT routes (R1-R2-R4 and R1-R3-R4)
both take slot 1 (191.35 THz) — the link-level allocator correctly allows this
(no shared link). But the QoT request's active_spectrum was a FLAT list of all
active services keyed only by frequency, so two same-frequency actives tripped
the contract duplicate-check (qot/contract.py) and the worker's frequency-keyed
spectrum model (qot/worker.py) could not represent them either -> SystematicQoT
Error HALT.

Option (a) fix: the active_spectrum sent for a candidate carries ONLY the active
services whose reservations overlap THAT candidate's links (crosstalk is a
per-link phenomenon; two services on disjoint fibres do not interfere). The
snapshot hash is computed over the filtered spectrum (worker recomputes over
what it receives — ADR-002 §14.2 consistency preserved).

These tests reproduce the pilot state offline (NO lab): the admission pipeline
runs in-process through its injection seams with the REAL QoTClient.build_request
(the REAL contract check), exactly as test_admission_hard_guard.py does.
"""

from __future__ import annotations

import contextlib

import pytest

from orchestrator import config
from orchestrator.admission import AdmissionPipeline, ServiceRequest
from orchestrator.qot_client import QoTClient
from orchestrator.store import Store
from orchestrator.topology_model import TopologyModel

# The diamond's two disjoint 2-span R1->R4 routes (topology_model.candidate_paths).
ROUTE_R2 = ["L-R1-R2", "L-R2-R4"]  # R1-R2-R4
ROUTE_R3 = ["L-R1-R3", "L-R3-R4"]  # R1-R3-R4
SLOT1_HZ = 191350000000000.0  # slot 1 = 191.35 THz (topo.slot_frequency_hz(1))
MODE = "sdon-lab-trx/QPSK-32GBd"


class OfflineQoT:
    """Real QoTClient.build_request (the REAL contract check, incl. the
    duplicate-frequency rule) + an offline feasible evaluate. verify_worker
    identity is a stub (not under test)."""

    def __init__(self):
        self.client = QoTClient()
        # (candidate_path, active_spectrum) per build_request call. The pipeline
        # calls build_request POSITIONALLY, so active_spectrum is args[8] and
        # candidate_path is args[4] (topo, rid, src, dst, candidate_path, mode,
        # slot, directionality, active_spectrum).
        self.sent: list[tuple[list[str], list[dict]]] = []

    def verify_worker_identity(self):
        return True, "stub (offline scoping tests — no lab)"

    def build_request(self, *args, **kwargs):
        spec = args[8] if len(args) > 8 else kwargs.get("active_spectrum", [])
        self.sent.append((list(args[4]), list(spec)))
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


def _seed_active_service(
    store: Store, topo: TopologyModel, rid: str, links: list[str], slot: int
):
    """Put a service into the state the E3-R2 pilot produced: an ACTIVE service
    row + its per-link reservations, at the given slot. This is what
    consistent_snapshot reads to build the active_spectrum. (reservations and
    services both FK-reference requests.request_id, so the request row must
    exist first.)"""
    freq = topo.slot_frequency_hz(slot)
    store.create_request(
        request_id=rid,
        run_id="run-seed",
        source="T-R1",
        destination="T-R4",
        mode=MODE,
        directionality="unidirectional",
        bit_rate_bps=None,
        state="provisioned",
    )
    store.reserve_slots(rid, links, slot, freq, MODE)
    store.upsert_service(
        request_id=rid,
        source="T-R1",
        destination="T-R4",
        slot=slot,
        center_frequency_hz=freq,
        mode=MODE,
        correlation_id=None,
        state="active",
    )


def test_disjoint_same_frequency_services_do_not_pollute_each_others_spectrum(tmp_path):
    """THE F-1R.8 REGRESSION. Two ACTIVE services on the diamond's disjoint
    routes, both at slot 1 (191.35 THz) — the exact pilot state. A third
    request must NOT be rejected by the duplicate-frequency contract check:
    for a candidate on route R2, the active_spectrum carries only the R2-route
    service (if any overlaps), never the disjoint R3-route service at the same
    frequency."""
    topo = TopologyModel()
    store = Store(tmp_path / "scope.db")
    qot = OfflineQoT()
    pipe = AdmissionPipeline(store, qot=qot, adapter=StubAdapter())

    # The pilot state: a000 on R1-R2-R4 slot 1, a001 on R1-R3-R4 slot 1, both
    # active at 191.35 THz (disjoint links, same frequency).
    _seed_active_service(store, topo, "svc-r2", ROUTE_R2, slot=1)
    _seed_active_service(store, topo, "svc-r3", ROUTE_R3, slot=1)

    # Sanity: the global snapshot DOES contain the duplicate (the old bug's
    # precondition) — two active services at 191.35 THz.
    snap, _res = store.consistent_snapshot()
    freqs = [a["frequency_hz"] for a in snap]
    assert sorted(freqs) == [SLOT1_HZ, SLOT1_HZ], (
        "test precondition: two active services at slot 1 (the F-1R.8 state)"
    )

    # A third request. Under the OLD flat-spectrum behaviour its candidate QoT
    # build_request raises the duplicate-frequency contract violation for EVERY
    # candidate (recorded as qot_error; the request ends BLOCKED_QOT). Under
    # option (a) it must NOT: each candidate's active_spectrum is scoped to its
    # own links, so no candidate sees the disjoint same-frequency service.
    req = ServiceRequest(source="T-R1", destination="T-R4", request_id="req-scoped-1")
    r = pipe.run(req)

    # (1) The request is ADMITTED (ACTIVE). Under the OLD flat-spectrum
    #     behaviour EVERY candidate hit the duplicate-frequency violation and
    #     the request ended BLOCKED_QOT; option (a) scopes the spectrum per
    #     candidate so the 2-span candidates evaluate cleanly and the request
    #     is provisioned. This is the F-1R.8 fix.
    assert r.final_state == "ACTIVE", (
        f"F-1R.8 not fixed: request not admitted; state={r.final_state} "
        f"reason={r.reason!r}"
    )
    # (2) The 2-span candidates — the case F-1R.8 broke (disjoint routes both
    #     reusing slot 1) — get duplicate-free spectra carrying ONLY their own
    #     route's service. (A 3-span candidate that traverses BOTH disjoint
    #     routes still sees two same-frequency services on different spans;
    #     that is a residual limitation of the worker's frequency-keyed
    #     spectrum model, out of scope for option (a). It does NOT block the
    #     request, because the 2-span candidates succeed.)
    two_span = [(cp, spec) for cp, spec in qot.sent if len(cp) == 3]
    assert two_span, "test expected 2-span candidates to be evaluated"
    for cp, spec in two_span:
        fs = [a["frequency_hz"] for a in spec]
        assert len(fs) == len(set(fs)), (
            f"2-span candidate {cp} spectrum has a duplicate frequency: {fs}"
        )
        assert len(spec) == 1, (
            f"2-span candidate {cp} must see only its own route's service "
            f"(the disjoint same-frequency service scoped out), got {len(spec)}"
        )


def test_per_candidate_scoping_excludes_disjoint_service(tmp_path):
    """Direct check of the scoping rule: for a candidate on route R2
    (links L-R1-R2, L-R2-R4), the active_spectrum carries the R2-route service
    (overlaps) but NOT the R3-route service (disjoint), even though both are
    active at the same frequency."""
    topo = TopologyModel()
    store = Store(tmp_path / "scope2.db")

    _seed_active_service(store, topo, "svc-r2", ROUTE_R2, slot=1)
    _seed_active_service(store, topo, "svc-r3", ROUTE_R3, slot=1)

    # The store's per-link scoping (the mechanism option (a) adds).
    r2_spec = store.active_spectrum_for_links(ROUTE_R2)
    r3_spec = store.active_spectrum_for_links(ROUTE_R3)
    both_spec = store.active_spectrum_for_links(ROUTE_R2 + ROUTE_R3)

    r2_freqs = [a["frequency_hz"] for a in r2_spec]
    r3_freqs = [a["frequency_hz"] for a in r3_spec]

    # R2 candidate sees ONLY the R2 service (disjoint R3 service excluded).
    assert r2_freqs == [SLOT1_HZ], (
        f"R2 spectrum must carry only the R2 service: {r2_freqs}"
    )
    # R3 candidate sees ONLY the R3 service.
    assert r3_freqs == [SLOT1_HZ], (
        f"R3 spectrum must carry only the R3 service: {r3_freqs}"
    )
    # A candidate spanning BOTH link sets sees both (still one per frequency here
    # because they are the SAME frequency on disjoint links — but a real shared
    # link would dedup; this asserts the overlap union is correct).
    assert sorted(a["frequency_hz"] for a in both_spec) == [SLOT1_HZ, SLOT1_HZ]


def test_scoping_only_removes_disjoint_services(tmp_path):
    """Safety: the scoping filter removes ONLY services whose links are
    disjoint from the candidate's links — it never removes a service that
    shares a link with the candidate (that service genuinely co-propagates and
    must stay visible to the QoT model / contract check). This proves option
    (a) does not weaken the contract by hiding real co-link interferers."""
    topo = TopologyModel()
    store = Store(tmp_path / "scope3.db")

    # svc-shared shares link L-R1-R2 with the candidate's route R2 (R1-R2-R4);
    # svc-disjoint is on the disjoint R3 route. Both active at slot 1.
    _seed_active_service(store, topo, "svc-shared", ["L-R1-R2", "L-R2-R3"], slot=1)
    _seed_active_service(store, topo, "svc-disjoint", ROUTE_R3, slot=1)

    # Candidate route R2 = {L-R1-R2, L-R2-R4}: shares L-R1-R2 with svc-shared,
    # disjoint from svc-disjoint.
    spec = store.active_spectrum_for_links(["L-R1-R2", "L-R2-R4"])
    # The co-link service (svc-shared) MUST remain; the disjoint one MUST be out.
    # (Both are at 191.35 THz here, so we distinguish by which is present at
    # all: the filter keeps svc-shared because it overlaps the candidate.)
    assert len(spec) == 1, (
        f"only the co-link service must remain for an R2 candidate; got {spec}"
    )
    # And a candidate spanning a link NEITHER service uses sees neither.
    none_spec = store.active_spectrum_for_links(["L-R2-R3"])  # svc-shared has L-R2-R3
    assert len(none_spec) == 1, "svc-shared overlaps L-R2-R3 and must be kept"


def test_empty_link_set_fails_fast(tmp_path):
    """LOW-1 (TASK-LE-IV-ADR004 finding): an empty link set must fail fast
    rather than silently return the GLOBAL (duplicate-prone) snapshot the old
    fallback used. No production caller passes an empty link set (every
    CandidatePath has >=2 links; cmd_probe passes [] directly to
    build_request, not through this method)."""
    store = Store(tmp_path / "scope4.db")
    with pytest.raises(ValueError, match="non-empty link set"):
        store.active_spectrum_for_links([])
