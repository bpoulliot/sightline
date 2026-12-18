"""Roadmap item 89: the prompt test sets route rows exactly as the batch does.

:func:`sightline.promptset.core.routed_requests` derives the routed rows from the packs and this
build's detectors alone. This checks it against the batch's own path, the projection over a course
handed to the extract stage, on the synthetic sample course. It lives apart from
``test_promptset.py`` and takes a fixture, because it runs every detector: the detector integrity
ledger (item 21) reads a fixture-free test that runs the whole registry as a registry sweep.
"""

from __future__ import annotations

from pathlib import Path

from sightline.acquire.bundle import load_bundle
from sightline.detect.runner import run_detectors
from sightline.promptset.core import PACKS, routed_requests
from sightline.rubric.project import project
from sightline.rubric.routing import manifest, questions_of
from sightline.rubric.shipped import shipped_pack


def test_pack_level_routing_is_the_batch_routing(repo_root: Path) -> None:
    detected = run_detectors(load_bundle(repo_root / "examples" / "sample-course"))
    batch = {}
    for pack_id in PACKS:
        pack = shipped_pack(pack_id)
        # As the batch's projection stage builds it: a row's question checks (item 86), its
        # switched-on guidance (item 87) and its document terms (item 95) ride with its request.
        rows = project(pack, detected).rows
        plan = manifest(
            rows,
            questions=questions_of(pack),
            guidance=pack.sent_guidance(),
            documents=pack.document_terms(),
        )
        for request in plan.requests:
            batch[f"{pack_id}:{request.criterion}"] = request
    assert batch and batch == routed_requests()
