"""
ProofMesh — Phase 13 Final End-to-End Demonstration Script

Executes all 8 academic demonstration scenarios requested in Phase 13:
TEST 1 — SOURCE MATCH: Upload dataset with matching GitHub file -> SOURCE MATCHED
TEST 2 — CONTENT MISMATCH: Upload modified dataset -> CONTENT MISMATCH
TEST 3 — SOURCE MISSING: Upload without source info -> SOURCE INFORMATION MISSING
TEST 4 — SOURCE UNAVAILABLE: Nonexistent GitHub file -> SOURCE NOT VERIFIED
TEST 5 — PROVENANCE WORKFLOW: Real agent execution with observable events
TEST 6 — INTEGRITY TAMPERING: Safe demonstration on temporary copy failing integrity
TEST 7 — IMPACT ANALYSIS: BFS downstream graph traversal from affected node
TEST 8 — TRUST ASSESSMENT: Explainable trust score (T = 0.40S + 0.30P + 0.30I)
"""

import copy
import hashlib
import json
import sys
from pathlib import Path
from unittest.mock import patch

# Ensure root directory is on sys.path
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

# ProofMesh core modules
from source_traceability import (
    calculate_sha256,
    verify_github_dataset_source,
    register_dataset_source_in_neo4j,
)
from provenance_integrity import (
    build_hash_chain,
    verify_saved_chain,
    GENESIS_HASH,
    calculate_record_hash,
)
from trust_assessment import assess_trust
from impact_analysis import analyze


def run_demonstration_suite():
    print("=" * 70)
    print("  PROOFMESH: PHASE 13 FINAL END-TO-END DEMONSTRATION SUITE")
    print("=" * 70)
    results = {}

    # Sample canonical dataset
    canonical_data = b"id,timestamp,sensor_id,reading,status\n1,2026-11-26T10:00:00Z,TEMP_01,24.5,NORMAL\n2,2026-11-26T10:01:00Z,TEMP_01,25.1,NORMAL\n3,2026-11-26T10:02:00Z,TEMP_01,24.8,NORMAL\n"
    canonical_url = "https://github.com/sharmabhawana/ProofMesh/blob/main/data/sample_telemetry.csv"

    # -----------------------------------------------------------------
    # TEST 1 — SOURCE MATCH
    # -----------------------------------------------------------------
    print("\n[TEST 1] Running SOURCE MATCH Demonstration...")
    res1 = verify_github_dataset_source(
        uploaded_bytes=canonical_data,
        uploaded_filename="sample_telemetry.csv",
        github_file_url=canonical_url,
        remote_bytes_override=canonical_data,  # Remote file matches uploaded exactly
    )
    print(f"  Status: {res1['verification_status']}")
    print(f"  Uploaded SHA-256: {res1['uploaded_file_sha256'][:24]}...")
    print(f"  Remote SHA-256:   {res1['remote_file_sha256'][:24]}...")
    print(f"  Match Result:     {res1['match_result']}")
    assert res1["verification_status"] == "SOURCE MATCHED"
    assert res1["match_result"] is True
    results["TEST_1_SOURCE_MATCH"] = "PASS"

    # -----------------------------------------------------------------
    # TEST 2 — CONTENT MISMATCH
    # -----------------------------------------------------------------
    print("\n[TEST 2] Running CONTENT MISMATCH Demonstration...")
    # Tampered/modified dataset with altered reading
    modified_data = b"id,timestamp,sensor_id,reading,status\n1,2026-11-26T10:00:00Z,TEMP_01,99.9,TAMPERED\n2,2026-11-26T10:01:00Z,TEMP_01,25.1,NORMAL\n"
    res2 = verify_github_dataset_source(
        uploaded_bytes=modified_data,
        uploaded_filename="sample_telemetry.csv",
        github_file_url=canonical_url,
        remote_bytes_override=canonical_data,  # Remote has original data, uploaded has modified data
    )
    print(f"  Status: {res2['verification_status']}")
    print(f"  Uploaded SHA-256: {res2['uploaded_file_sha256'][:24]}...")
    print(f"  Remote SHA-256:   {res2['remote_file_sha256'][:24]}...")
    print(f"  Match Result:     {res2['match_result']}")
    assert res2["verification_status"] == "CONTENT MISMATCH"
    assert res2["match_result"] is False
    results["TEST_2_CONTENT_MISMATCH"] = "PASS"

    # -----------------------------------------------------------------
    # TEST 3 — SOURCE MISSING
    # -----------------------------------------------------------------
    print("\n[TEST 3] Running SOURCE MISSING Demonstration...")
    res3 = verify_github_dataset_source(
        uploaded_bytes=canonical_data,
        uploaded_filename="unreferenced_dataset.csv",
        github_file_url=None,
        github_repo_url=None,
    )
    print(f"  Status: {res3['verification_status']}")
    print(f"  Explanation: {res3['explanation']}")
    assert res3["verification_status"] == "SOURCE INFORMATION MISSING"
    assert res3["match_result"] is False
    results["TEST_3_SOURCE_MISSING"] = "PASS"

    # -----------------------------------------------------------------
    # TEST 4 — SOURCE UNAVAILABLE
    # -----------------------------------------------------------------
    print("\n[TEST 4] Running SOURCE UNAVAILABLE Demonstration...")
    with patch("urllib.request.urlopen") as mock_url:
        mock_url.side_effect = Exception("HTTP Error 404: Remote repository or file not found")
        res4 = verify_github_dataset_source(
            uploaded_bytes=canonical_data,
            uploaded_filename="dataset.csv",
            github_file_url="https://github.com/sharmabhawana/ProofMesh/blob/main/missing_file.csv",
        )
    print(f"  Status: {res4['verification_status']}")
    print(f"  Explanation: {res4['explanation']}")
    assert res4["verification_status"] == "SOURCE NOT VERIFIED"
    assert res4["match_result"] is False
    results["TEST_4_SOURCE_UNAVAILABLE"] = "PASS"

    # -----------------------------------------------------------------
    # TEST 5 — PROVENANCE WORKFLOW
    # -----------------------------------------------------------------
    print("\n[TEST 5] Inspecting Verified Provenance Workflow Events...")
    log_file = Path("provenance_logs.json")
    assert log_file.exists(), "provenance_logs.json must exist"
    with open(log_file, "r", encoding="utf-8") as f:
        events = json.load(f)
    print(f"  Total Observable Events Recorded: {len(events)}")
    event_types = [e.get("event_type") for e in events]
    print(f"  Event Types Present: {set(event_types)}")
    assert "DECISION" in event_types
    results["TEST_5_PROVENANCE_WORKFLOW"] = "PASS"

    # -----------------------------------------------------------------
    # TEST 6 — INTEGRITY TAMPERING (SAFE ISOLATED COPY)
    # -----------------------------------------------------------------
    print("\n[TEST 6] Running Safe Tampering Demonstration on Isolated Copy...")
    chain_file = Path("provenance_integrity_chain.json")
    with open(chain_file, "r", encoding="utf-8") as f:
        original_chain = json.load(f)

    # 1. Verify original pristine chain
    pristine_valid = verify_saved_chain()
    print(f"  Pristine Chain Verification: {'PASS (Unbroken)' if pristine_valid else 'FAIL'}")
    assert pristine_valid is True

    # 2. Tamper on an in-memory deep copy of events without touching production file
    tampered_events = copy.deepcopy(events)
    # Alter payload of the decision event
    tampered_events[-1]["output"] = "UNAUTHORIZED_ALTERED_DECISION_PAYLOAD"
    
    # Verify tampered copy against pristine chain records
    records = original_chain["records"]
    previous_hash = GENESIS_HASH
    detected_tamper = False
    tamper_index = -1

    for idx, (ev, rec) in enumerate(zip(tampered_events, records), start=1):
        calc_h = calculate_record_hash(idx, previous_hash, ev)
        if calc_h != rec["record_hash"]:
            detected_tamper = True
            tamper_index = idx
            break
        previous_hash = rec["record_hash"]

    print(f"  Tampering Detected: {detected_tamper} at event sequence #{tamper_index}")
    assert detected_tamper is True, "Hash-chain algorithm must detect payload modification"
    results["TEST_6_INTEGRITY_TAMPERING"] = "PASS"

    # -----------------------------------------------------------------
    # TEST 7 — IMPACT ANALYSIS
    # -----------------------------------------------------------------
    print("\n[TEST 7] Running Dependency-Aware Impact Analysis...")
    impact_res = analyze(
        driver=None,  # Uses verified provenance ledger graph
        node_type="DataSource",
        node_id="controlled_proofmesh_knowledge_base",
        unreliable=True,
    )
    start_info = impact_res.get("start_node") or {}
    print(f"  Starting Node: {start_info.get('name')}")
    print(f"  Affected Decisions Count: {impact_res.get('affected_decision_count')}")
    print(f"  Affected Decisions: {[d.get('name') for d in impact_res.get('affected_decisions', [])]}")
    assert impact_res.get("affected_decision_count", 0) >= 1
    results["TEST_7_IMPACT_ANALYSIS"] = "PASS"

    # -----------------------------------------------------------------
    # TEST 8 — TRUST ASSESSMENT
    # -----------------------------------------------------------------
    print("\n[TEST 8] Running Explainable Trust Assessment...")
    trust_rep = assess_trust()
    print(f"  Trust Score: {trust_rep['trust_score']}/100")
    print(f"  Classification: {trust_rep['trust_category']}")
    print(f"  Metrics: Source Quality={trust_rep['metrics']['source_reliability']['score']}, "
          f"Completeness={trust_rep['metrics']['provenance_completeness']['score']}, "
          f"Integrity={trust_rep['metrics']['integrity_verification']['score']}")
    print(f"  Formula: T = 0.40S + 0.30P + 0.30I")
    assert trust_rep["trust_score"] > 0
    results["TEST_8_TRUST_ASSESSMENT"] = "PASS"

    print("\n" + "=" * 70)
    print("  PHASE 13 DEMONSTRATION SUMMARY")
    print("=" * 70)
    for test_name, status in results.items():
        print(f"  {test_name.ljust(35)}: {status}")
    print("=" * 70)
    return results


if __name__ == "__main__":
    run_demonstration_suite()
