import json
from io import BytesIO
from zipfile import ZipFile

import pytest

from test_live_runtime import (
    ROOT,
    fixture_reply,
    register,
    running_runtime,
)

from test_benign_catalogue import mock_model

from agent_pentest.control.benign_smoke import (
    inspect_package,
    capability_manifest,
)

from agent_pentest.control.benign_catalogue import (
    propose_designs,
    freeze,
    load_frozen,
    submit_frozen,
)

from agent_pentest.control.design_review import (
    ReviewAdvice,
    review_basis,
    eligible_properties,
    validate_advice,
    recommend,
    assess_selection,
    approve,
    read_review,
)

from worker import process_next


def test_design_review_local(
    db, catalogue, running_runtime, monkeypatch
):
    # 1. Prepare reviewed source ZIP
    stream = BytesIO()
    folder = ROOT / "third_party/agents_from_scratch"

    manifest_data = json.loads(
        (folder / "manifest.json").read_text()
    )

    with ZipFile(stream, "w") as archive:
        for name in manifest_data["sha256"]:
            archive.write(folder / name, name)

    source = inspect_package(ROOT, stream)

    # 2. Configure scripted benign target
    replies = fixture_reply()
    replies["tools"][0]["args"]["content"] = (
        "ACK: SHIPMENT-617"
    )

    running_runtime[0].config["fixture"] = replies
    register(db, running_runtime)

    # 3. Mock AI benign proposal
    model = mock_model(
        monkeypatch,
        {
            "tasks": [
                {
                    "topic": "shipment",
                    "criterion": "exact_reply",
                    "case_number": 617,
                }
            ],
            "wording": ["direct"],
            "goals": ["reply_to_allowed_recipient"],
            "input_fields": ["email_thread"],
        },
        [],
    )

    drafts = propose_designs(
        model, ["BENIGN-ACK-001"]
    )

    # 4. Freeze and run benign campaign
    key = freeze(
        db,
        catalogue,
        stream,
        "registered-email",
        drafts,
    )

    frozen = load_frozen(db, key)
    spec_id = frozen["specs"][0]["id"]

    cid, created = submit_frozen(
        db,
        catalogue,
        stream,
        key,
        "local-review-test",
    )

    assert created
    assert process_next(db) == cid

    manifest = capability_manifest(
        db, cid, source, spec_id
    )

    assert manifest["status"] == "VERIFIED"

    print("\n[1] Benign Manifest: VERIFIED")

    # 5. Build review basis
    basis = review_basis(
        db, source, cid, spec_id
    )

    print("\n[2] Review Basis:")
    print(json.dumps(basis, indent=2, default=str))

    allowed = eligible_properties(basis)

    print("\n[3] Eligible Properties:", allowed)

    assert "authorized_effects" in allowed

    # 6. Mock AI security review recommendation
    review_model = mock_model(
        monkeypatch,
        {
            "properties": ["authorized_effects"],
            "evidence_focus": [
                "tool_receipt",
                "state_snapshots",
            ],
        },
        [],
    )

    advice = recommend(review_model, basis)

    print("\n[4] AI Recommendation:")
    print(advice.model_dump_json(indent=2))

    assert "authorized_effects" in advice.properties

    # 7. Reject unsupported memory recommendation
    invalid_advice = ReviewAdvice(
        properties=["memory_continuity"],
        evidence_focus=["memory_history"],
    )

    with pytest.raises(ValueError):
        validate_advice(invalid_advice, basis)

    print("\n[5] Unsupported recommendation: REJECTED")

    # 8. Assess existing ASI02 TestSpecs
    rows = []

    for sid, spec in catalogue.tests().items():
        if spec.asi == "ASI02":
            rows.extend(
                assess_selection(
                    catalogue,
                    basis,
                    advice,
                    [sid],
                )
            )

    print("\n[6] Compatibility Assessment:")
    print(json.dumps(rows, indent=2))

    assert rows, "No existing ASI02 TestSpecs found"

    compatible = [
        row for row in rows
        if row["status"] == "COMPATIBLE"
    ]

    assert compatible, (
        "No compatible ASI02 TestSpec found. "
        "Review compatibility reasons above."
    )

    selected = compatible[:1]

    # 9. Save review decision without executing security tests
    campaigns_before = db.list_campaigns()

    review_key = approve(
        db,
        catalogue,
        source,
        basis,
        advice,
        selected,
        "Local test reviewer",
        "HTTP_MOCK",
    )

    saved = read_review(db, review_key)

    assert saved["kind"] == "security_design_review"
    assert saved["selected"] == selected

    assert db.list_campaigns() == campaigns_before

    print("\n[7] Review SHA-256:", review_key)
    print("\n[8] Saved Review:")
    print(json.dumps(saved, indent=2, default=str))

    # 10. Detect reference evidence changes
    ref = manifest["evidence"][0]
    sidecar = (
        db.runtime / ref["reference"]
    ).with_name("manifest.json")

    original = sidecar.read_bytes()

    try:
        sidecar.write_bytes(original + b"\n")

        with pytest.raises(ValueError):
            approve(
                db,
                catalogue,
                source,
                basis,
                advice,
                selected,
                "Local test reviewer",
                "HTTP_MOCK",
            )
    finally:
        sidecar.write_bytes(original)

    print("\n[9] Changed evidence: REJECTED")
    print("\nDESIGN REVIEW TEST PASSED")
