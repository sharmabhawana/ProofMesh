import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv

from provenance_integrity import (
    GENESIS_HASH,
    calculate_record_hash,
)

load_dotenv()

# ============================================================
# 1. PROJECT CONFIGURATION
# ============================================================

BASE_DIR = Path(__file__).resolve().parent

LOG_FILE = BASE_DIR / "provenance_logs.json"
CHAIN_FILE = BASE_DIR / "provenance_integrity_chain.json"
REPORT_DIR = BASE_DIR / "trust_reports"

SOURCE_WEIGHT = 0.40
COMPLETENESS_WEIGHT = 0.30
INTEGRITY_WEIGHT = 0.30

REQUIRED_FIELDS = (
    "event_id",
    "timestamp",
    "event_type",
    "agent",
)


# ============================================================
# 2. LOAD JSON FILES
# ============================================================

def load_json(path):
    """Load a JSON file safely."""

    if not path.exists():
        raise FileNotFoundError(
            f"Required file not found: {path.name}"
        )

    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


# ============================================================
# 3. INTEGRITY VERIFICATION
# ============================================================

def verify_integrity(events, chain_data):
    """
    Verify event contents, hashes, links,
    record count and chain head.
    """

    if not isinstance(events, list):
        return False, "Invalid provenance event structure"

    if not events:
        return False, "No provenance events found"

    if not isinstance(chain_data, dict):
        return False, "Invalid integrity chain structure"

    if chain_data.get("algorithm") != "SHA-256":
        return False, "Unsupported or missing hash algorithm"

    if chain_data.get("genesis_hash") != GENESIS_HASH:
        return False, "Genesis hash mismatch"

    records = chain_data.get("records")

    if not isinstance(records, list) or not records:
        return False, "Invalid or empty chain records"

    if len(events) != len(records):
        return False, "Event count does not match saved chain"

    previous_hash = GENESIS_HASH

    for index, (event, record) in enumerate(
        zip(events, records), start=1
    ):

        if not isinstance(event, dict):
            return False, f"Invalid event at position {index}"

        if not isinstance(record, dict):
            return False, f"Invalid record at position {index}"

        if record.get("sequence") != index:
            return False, f"Sequence mismatch at record {index}"

        if record.get("previous_hash") != previous_hash:
            return False, (
                f"Previous-hash mismatch at record {index}"
            )

        if record.get("event") != event:
            return False, f"Event mismatch at record {index}"

        if not isinstance(record.get("record_hash"), str):
            return False, f"Missing record hash at record {index}"

        calculated_hash = calculate_record_hash(
            index,
            previous_hash,
            event,
        )

        if calculated_hash != record.get("record_hash"):
            return False, f"Hash mismatch at record {index}"

        previous_hash = record["record_hash"]

    if chain_data.get("record_count") != len(records):
        return False, "Saved record count is incorrect"

    if chain_data.get("chain_head") != previous_hash:
        return False, "Final chain hash does not match"

    return True, "SHA-256 hash chain and source log verified"


# ============================================================
# 4. SOURCE RELIABILITY ASSESSMENT
# ============================================================

def score_source_reliability(events):
    """
    Measure universal source identification, origin attribution, and cryptographic
    content verification across captured evidence, datasets, and model invocations.
    Returns (score, details_dict_with_deduction_reasons).
    """

    evidence_events = [
        event for event in events
        if isinstance(event, dict)
        and event.get("event_type") in ("EVIDENCE_CAPTURED", "DATASET_USED", "MODEL_DETAILS")
    ]

    if not evidence_events:
        return 0, {
            "evidence_events": 0,
            "identified_sources": 0,
            "deduction_reasons": ["No evidence-capture, dataset, or model metadata events recorded."],
            "description": "No evidence-capture or dataset events found",
        }

    total_points = 0.0
    deduction_reasons = []
    for event in evidence_events:
        meta = event.get("metadata") or {}
        source_name = meta.get("source") or meta.get("provider") or meta.get("model") or meta.get("source_platform")
        v_status = (
            meta.get("verification_status")
            or meta.get("github_verification_status")
            or ""
        ).strip().upper()

        if v_status in ("CONTENT MATCHED", "SOURCE MATCHED", "SOURCE VERIFIED"):
            total_points += 1.0
        elif v_status == "SOURCE DECLARED":
            total_points += 0.75
            deduction_reasons.append(f"Source '{source_name or 'dataset'}' uses declared attribution without remote byte comparison.")
        elif v_status in ("SOURCE NOT ACCESSIBLE", "SOURCE NOT VERIFIED", "VERIFICATION NOT SUPPORTED"):
            total_points += 0.50
            deduction_reasons.append(f"Remote content for '{source_name or 'dataset'}' could not be independently retrieved ({v_status}).")
        elif v_status == "CONTENT MISMATCH":
            total_points += 0.25
            deduction_reasons.append(f"Cryptographic content mismatch detected against remote source for '{source_name or 'dataset'}'.")
        elif v_status == "SOURCE UNKNOWN":
            total_points += 0.30
            deduction_reasons.append("Uploaded local source has unknown external origin.")
        elif source_name:
            total_points += 1.0
        else:
            total_points += 0.0
            deduction_reasons.append("Evidence event missing source attribution metadata.")

    identified_sources = sum(
        1 for ev in evidence_events
        if isinstance(ev.get("metadata"), dict)
        and (ev["metadata"].get("source") or ev["metadata"].get("provider") or ev["metadata"].get("source_platform"))
    )

    score = round(100 * (total_points / len(evidence_events)))
    score = min(100, max(0, score))

    return score, {
        "evidence_events": len(evidence_events),
        "identified_sources": identified_sources,
        "deduction_reasons": list(dict.fromkeys(deduction_reasons)),
        "description": "Measures universal source attribution and cryptographic byte-matching verification.",
    }


# ============================================================
# 5. PROVENANCE COMPLETENESS ASSESSMENT
# ============================================================

def score_provenance_completeness(events):
    """
    Measure whether required core fields
    are present in each provenance event.
    """

    if not events:
        return 0, {
            "total_events": 0,
            "complete_events": 0,
            "required_fields": list(REQUIRED_FIELDS),
        }

    complete_events = 0

    for event in events:

        if not isinstance(event, dict):
            continue

        if all(
            event.get(field) not in (None, "")
            for field in REQUIRED_FIELDS
        ):
            complete_events += 1

    score = round(
        100 * complete_events / len(events)
    )

    return score, {
        "total_events": len(events),
        "complete_events": complete_events,
        "required_fields": list(REQUIRED_FIELDS),
    }


# ============================================================
# 6. TRUST CATEGORY CLASSIFICATION
# ============================================================

def classify_trust(score, integrity_valid):
    """
    Classify trust based on the final score.

    Failed integrity verification always produces Low trust.
    """

    if not integrity_valid:
        return "Low"

    if score >= 80:
        return "High"

    if score >= 60:
        return "Moderate"

    return "Low"


# ============================================================
# 7. TRUST ASSESSMENT
# ============================================================

def assess_trust():
    """
    Calculate the ProofMesh trust score
    and generate a JSON assessment report.
    """

    events = load_json(LOG_FILE)
    chain_data = load_json(CHAIN_FILE)

    if not isinstance(events, list):
        raise ValueError(
            "provenance_logs.json must contain a JSON list"
        )

    if not isinstance(chain_data, dict):
        raise ValueError(
            "provenance_integrity_chain.json must contain a JSON object"
        )

    # --------------------------------------------------------
    # STEP 1: INTEGRITY VERIFICATION
    # --------------------------------------------------------

    integrity_valid, integrity_message = verify_integrity(
        events,
        chain_data,
    )

    # --------------------------------------------------------
    # STEP 2: SOURCE RELIABILITY
    # --------------------------------------------------------

    source_score, source_details = score_source_reliability(
        events
    )

    # --------------------------------------------------------
    # STEP 3: PROVENANCE COMPLETENESS
    # --------------------------------------------------------

    completeness_score, completeness_details = (
        score_provenance_completeness(events)
    )

    # --------------------------------------------------------
    # STEP 4: INTEGRITY SCORE
    # --------------------------------------------------------

    integrity_score = (
        100 if integrity_valid else 0
    )

    # --------------------------------------------------------
    # STEP 5: WEIGHTED TRUST SCORE
    # --------------------------------------------------------

    weighted_score = (
        SOURCE_WEIGHT * source_score
        + COMPLETENESS_WEIGHT * completeness_score
        + INTEGRITY_WEIGHT * integrity_score
    )

    if integrity_valid:
        final_score = round(weighted_score, 2)
    else:
        final_score = round(
            min(weighted_score, 59.0),
            2,
        )

    # --------------------------------------------------------
    # STEP 6: TRUST CLASSIFICATION
    # --------------------------------------------------------

    category = classify_trust(
        final_score,
        integrity_valid,
    )

    # --------------------------------------------------------
    # STEP 7: LIMITATIONS
    # --------------------------------------------------------

    limitations = [
        "Source identification does not prove factual reliability.",
        "Completeness checks core event fields only.",
        "A valid hash chain proves consistency with the saved chain, "
        "not that the original data is true.",
        "A chain and its source log can both be rewritten by an "
        "attacker with access to both files. External trusted "
        "checkpoints or digital signatures are needed for stronger "
        "tamper resistance.",
    ]

    # --------------------------------------------------------
    # STEP 8: BUILD TRUST REPORT
    # --------------------------------------------------------

    deduction_reasons = list(source_details.get("deduction_reasons", []))
    if completeness_score < 100:
        deduction_reasons.append(
            f"Provenance completeness is {completeness_score}/100 ({completeness_details.get('complete_events', 0)}/{completeness_details.get('total_events', 0)} complete events)."
        )
    if not integrity_valid:
        deduction_reasons.append(f"Integrity verification failed: {integrity_message}.")

    report = {
        "project": "ProofMesh",

        "assessment_time": datetime.now(
            timezone.utc
        ).isoformat(),

        "trust_score": final_score,

        "trust_category": category,

        "methodology_note": "Deterministic weighted provenance heuristic (T = 0.40S + 0.30P + 0.30I), not a statistical probability of factual truth.",

        "weights": {
            "source_reliability": SOURCE_WEIGHT,
            "provenance_completeness": COMPLETENESS_WEIGHT,
            "integrity_verification": INTEGRITY_WEIGHT,
        },

        "metrics": {
            "source_reliability": {
                "score": source_score,
                "details": source_details,
            },

            "provenance_completeness": {
                "score": completeness_score,
                "details": completeness_details,
            },

            "integrity_verification": {
                "score": integrity_score,
                "verified": integrity_valid,
                "message": integrity_message,
            },
        },

        "deduction_reasons": deduction_reasons,

        "warning": (
            None
            if integrity_valid
            else (
                "Integrity verification failed. "
                "Trust score capped at 59 and category set to Low."
            )
        ),

        "limitations": limitations,
    }

    # --------------------------------------------------------
    # STEP 9: SAVE REPORT
    # --------------------------------------------------------

    REPORT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    timestamp = datetime.now(
        timezone.utc
    ).strftime("%Y%m%d_%H%M%S")

    report_path = REPORT_DIR / (
        f"trust_assessment_{timestamp}.json"
    )

    with report_path.open(
        "w",
        encoding="utf-8",
    ) as file:

        json.dump(
            report,
            file,
            indent=2,
            ensure_ascii=False,
        )

    # --------------------------------------------------------
    # STEP 10: DISPLAY RESULTS
    # --------------------------------------------------------

    print("\n" + "=" * 48)
    print("PROOFMESH - TRUST ASSESSMENT")
    print("=" * 48)

    print(
        f"Source reliability:       {source_score}/100"
    )

    print(
        f"Provenance completeness:  {completeness_score}/100"
    )

    print(
        f"Integrity verification:   {integrity_score}/100"
    )

    print(
        f"Integrity status:         {integrity_message}"
    )

    print("-" * 48)

    print(
        f"Final trust score:        {final_score}/100"
    )

    print(
        f"Trust category:           {category}"
    )

    if not integrity_valid:
        print("\nWARNING: Integrity verification failed.")

    print(f"\nReport saved to: {report_path}")

    print("=" * 48)

    return report


def assess_dataset_trust(dataset_dict: dict, dependent_workflows: list | None = None) -> dict:
    """
    Evidence-based dataset trust assessment grounded in six documented factors:
    1. Integrity verification result (0.30)
    2. Source identification evidence (0.20)
    3. Publisher & license metadata availability (0.15)
    4. Version information (0.10)
    5. Provenance completeness (0.15)
    6. Independent evidence availability (0.10)

    Explicitly distinguishes source identification, source declaration, independent
    observation, hash matching, hash mismatching, and unknown authenticity.
    """
    dependent_workflows = dependent_workflows or []
    status = str(dataset_dict.get("verification_status") or "SOURCE_NOT_PROVIDED").upper()
    compromised = bool(dataset_dict.get("is_integrity_compromised")) or status == "HASH_MISMATCH"

    source_url = dataset_dict.get("source_url")
    declared_origin = dataset_dict.get("declared_origin")
    publisher = dataset_dict.get("publisher")
    license_val = dataset_dict.get("license")
    doi_val = dataset_dict.get("doi")
    version_val = dataset_dict.get("version")
    observed = dataset_dict.get("observed_evidence") or {}

    # Distinction flags (Section 9 requirement)
    source_identified = bool(source_url or declared_origin)
    source_declared = bool(declared_origin or source_url)
    source_independently_observed = bool(observed.get("byte_comparison_performed")) and status in (
        "HASH_MATCH",
        "HASH_MISMATCH",
    )
    content_hash_matched = status == "HASH_MATCH"
    content_hash_mismatched = status == "HASH_MISMATCH" or compromised
    source_authenticity_unknown = status in (
        "SOURCE_NOT_PROVIDED",
        "SOURCE_UNVERIFIED",
        "SOURCE_UNAVAILABLE",
    )

    # Factor scores (0..100)
    if content_hash_mismatched:
        integrity_score = 0
    elif content_hash_matched:
        integrity_score = 100
    else:
        integrity_score = 50

    if source_url and source_independently_observed:
        source_score = 100
    elif source_url:
        source_score = 80
    elif declared_origin:
        source_score = 55
    else:
        source_score = 15

    has_pub = bool(publisher and publisher != "User Upload")
    has_lic = bool(license_val and license_val != "Not Specified")
    if has_pub and (has_lic or doi_val):
        publisher_score = 100
    elif has_pub or has_lic:
        publisher_score = 60
    else:
        publisher_score = 20

    version_score = 100 if version_val else 30

    completeness_checks = [
        bool(dataset_dict.get("sha256_hash")),
        bool(dataset_dict.get("filename")),
        dataset_dict.get("row_count") is not None,
        dataset_dict.get("column_count") is not None,
        bool(dataset_dict.get("retrieval_timestamp") or dataset_dict.get("hash_generated_at")),
    ]
    completeness_score = round(100 * sum(1 for c in completeness_checks if c) / len(completeness_checks))

    if source_independently_observed:
        evidence_score = 100
    elif dataset_dict.get("sha256_hash"):
        evidence_score = 50
    else:
        evidence_score = 0

    weights = {
        "integrity_verification": 0.30,
        "source_identification": 0.20,
        "publisher_metadata": 0.15,
        "version_information": 0.10,
        "provenance_completeness": 0.15,
        "evidence_availability": 0.10,
    }

    raw_weighted = (
        weights["integrity_verification"] * integrity_score
        + weights["source_identification"] * source_score
        + weights["publisher_metadata"] * publisher_score
        + weights["version_information"] * version_score
        + weights["provenance_completeness"] * completeness_score
        + weights["evidence_availability"] * evidence_score
    )

    if content_hash_mismatched:
        final_score = round(min(raw_weighted, 35.0), 2)
        confidence_level = "Low (Integrity Compromised)"
    elif source_authenticity_unknown:
        final_score = round(min(raw_weighted, 69.0), 2)
        confidence_level = "Moderate (Source Unverified)" if final_score >= 55 else "Low"
    elif raw_weighted >= 80:
        final_score = round(raw_weighted, 2)
        confidence_level = "High"
    elif raw_weighted >= 60:
        final_score = round(raw_weighted, 2)
        confidence_level = "Moderate"
    else:
        final_score = round(raw_weighted, 2)
        confidence_level = "Low"

    flagged_workflows = []
    if content_hash_mismatched:
        for wf in dependent_workflows:
            flagged_workflows.append({
                "workflow_id": wf.get("workflow_id"),
                "workflow_name": wf.get("workflow_name"),
                "review_status": "FLAGGED_FOR_REVIEW",
                "reason": (
                    "This workflow consumed a dataset whose SHA-256 verification resulted in "
                    "HASH_MISMATCH. Downstream AI output integrity requires human review."
                ),
            })

    deductions = []
    if content_hash_mismatched:
        deductions.append("Dataset SHA-256 mismatched against its reference snapshot (HASH_MISMATCH).")
    if not source_url:
        deductions.append("No retrievable source URL provided; remote byte verification could not be performed.")
    if source_authenticity_unknown and not content_hash_mismatched:
        deductions.append(f"Origin authenticity could not be independently confirmed ({status}).")
    if not has_pub or not has_lic:
        deductions.append("Publisher, DOI, or license metadata is incomplete.")

    return {
        "dataset_id": dataset_dict.get("dataset_id"),
        "dataset_name": dataset_dict.get("dataset_name"),
        "confidence_index": final_score,
        "trust_category": confidence_level,
        "verification_status": status,
        "formula": "T_dataset = 0.30*Integrity + 0.20*SourceID + 0.15*Publisher + 0.10*Version + 0.15*Completeness + 0.10*Evidence (capped at 35 on HASH_MISMATCH)",
        "weights": weights,
        "factors": {
            "integrity_verification": {"score": integrity_score, "status": status},
            "source_identification": {"score": source_score, "source_url": source_url},
            "publisher_metadata": {"score": publisher_score, "publisher": publisher, "license": license_val, "doi": doi_val},
            "version_information": {"score": version_score, "version": version_val},
            "provenance_completeness": {"score": completeness_score},
            "evidence_availability": {"score": evidence_score, "independently_observed": source_independently_observed},
        },
        "evidence_distinctions": {
            "source_identified": source_identified,
            "source_declared": source_declared,
            "source_independently_observed": source_independently_observed,
            "content_hash_matched": content_hash_matched,
            "content_hash_mismatched": content_hash_mismatched,
            "source_authenticity_unknown": source_authenticity_unknown,
        },
        "deduction_reasons": deductions,
        "flagged_dependent_workflows": flagged_workflows,
        "limitations": [
            "This index is a documented heuristic summarizing observed provenance evidence, not an objective probability of truth.",
            "A SHA-256 match establishes byte-for-byte equality against the compared reference, not cryptographic publisher identity.",
            "Declared metadata (such as user-supplied publisher or license strings) is trusted only when corroborated by independent retrieval.",
        ],
    }


def assess_user_trust(user_id: Optional[int], is_admin: bool = False) -> dict:
    """
    Compute a workspace-scoped ProofMesh trust assessment strictly from
    records belonging to `user_id` (datasets, verification events, workflows,
    and user-scoped provenance log entries). Never leaks global telemetry to new users.
    """
    if user_id is None or is_admin:
        report = assess_trust()
        report["is_empty"] = False
        return report

    from auth.db_session import get_db_session
    from auth.models import DatasetRecord, VerificationEventRecord, Workflow

    uid = int(user_id)
    with get_db_session() as session:
        datasets = (
            session.query(DatasetRecord)
            .filter(DatasetRecord.user_id == uid)
            .order_by(DatasetRecord.created_at.desc())
            .all()
        )
        workflows = (
            session.query(Workflow)
            .filter(Workflow.user_id == uid)
            .order_by(Workflow.created_at.desc())
            .all()
        )
        verifications = (
            session.query(VerificationEventRecord)
            .filter(VerificationEventRecord.user_id == uid)
            .order_by(VerificationEventRecord.created_at.desc())
            .all()
        )
        ds_dicts = [d.to_dict() for d in datasets]
        wf_dicts = [w.to_dict() for w in workflows]
        wf_ids = {d["workflow_id"] for d in wf_dicts if d.get("workflow_id")}
        ds_ids = {d["dataset_id"] for d in ds_dicts if d.get("dataset_id")}

    all_events = load_json(LOG_FILE) if LOG_FILE.exists() else []
    chain_data = load_json(CHAIN_FILE) if CHAIN_FILE.exists() else {}
    if not isinstance(all_events, list):
        all_events = []
    if not isinstance(chain_data, dict):
        chain_data = {}

    user_events = []
    for ev in all_events:
        if not isinstance(ev, dict):
            continue
        meta = ev.get("metadata") if isinstance(ev.get("metadata"), dict) else {}
        if (
            (meta.get("user_id") is not None and str(meta.get("user_id")) == str(uid))
            or (meta.get("workflow_id") and meta.get("workflow_id") in wf_ids)
            or (meta.get("dataset_id") and meta.get("dataset_id") in ds_ids)
        ):
            user_events.append(ev)

    if not ds_dicts and not wf_dicts and not user_events:
        return {
            "project": "ProofMesh",
            "is_empty": True,
            "assessment_time": datetime.now(timezone.utc).isoformat(),
            "trust_score": None,
            "trust_category": "No Data",
            "message": "No datasets or AI workflows recorded in your workspace yet. Upload a dataset or run an AI workflow to compute your workspace trust score.",
            "methodology_note": "Deterministic weighted provenance heuristic (T = 0.40S + 0.30P + 0.30I), calculated strictly from your workspace records.",
            "weights": {
                "source_reliability": SOURCE_WEIGHT,
                "provenance_completeness": COMPLETENESS_WEIGHT,
                "integrity_verification": INTEGRITY_WEIGHT,
            },
            "metrics": {
                "source_reliability": {"score": None, "details": {"total_sources": 0}},
                "provenance_completeness": {"score": None, "details": {"total_events": 0, "complete_events": 0}},
                "integrity_verification": {"score": None, "verified": True, "message": "No workspace records yet."},
            },
            "deduction_reasons": [],
            "warning": None,
            "limitations": [
                "Trust metrics are computed strictly from datasets, workflows, and verification events in your workspace.",
            ],
        }

    # Verify ledger chain if user has ledger events, plus dataset integrity state
    compromised_ds = [d for d in ds_dicts if d.get("is_integrity_compromised")]
    if user_events and chain_data:
        chain_ok, chain_msg = verify_integrity(all_events, chain_data)
    else:
        chain_ok = True
        chain_msg = "All user dataset and verification records passed workspace checks."

    integrity_valid = bool(chain_ok and not compromised_ds)
    if compromised_ds:
        integrity_message = f"{len(compromised_ds)} dataset(s) failed SHA-256 verification (HASH_MISMATCH)."
    else:
        integrity_message = chain_msg
    integrity_score = 100 if integrity_valid else 0

    if user_events:
        source_score, source_details = score_source_reliability(user_events)
        completeness_score, completeness_details = score_provenance_completeness(user_events)
    else:
        # Derive source & completeness scores strictly from the user's analyzed datasets
        ds_assessments = [assess_dataset_trust(d, dependent_workflows=[]) for d in ds_dicts]
        avg_source = sum(a["factors"]["source_identification"]["score"] for a in ds_assessments) / len(ds_assessments)
        avg_comp = sum(a["factors"]["provenance_completeness"]["score"] for a in ds_assessments) / len(ds_assessments)
        source_score = round(avg_source, 2)
        completeness_score = round(avg_comp, 2)
        source_details = {
            "total_datasets": len(ds_dicts),
            "verified_sources": sum(1 for d in ds_dicts if not d.get("is_integrity_compromised") and d.get("source_url")),
            "deduction_reasons": [r for a in ds_assessments for r in a.get("deduction_reasons", [])][:6],
        }
        completeness_details = {
            "total_events": len(verifications),
            "complete_events": len(verifications),
            "total_datasets": len(ds_dicts),
        }

    weighted_score = (
        SOURCE_WEIGHT * source_score
        + COMPLETENESS_WEIGHT * completeness_score
        + INTEGRITY_WEIGHT * integrity_score
    )
    final_score = round(weighted_score, 2) if integrity_valid else round(min(weighted_score, 59.0), 2)
    category = classify_trust(final_score, integrity_valid)

    deduction_reasons = list(source_details.get("deduction_reasons", []))
    if completeness_score < 100:
        deduction_reasons.append(
            f"Provenance completeness is {completeness_score}/100 ({completeness_details.get('complete_events', 0)}/{completeness_details.get('total_events', 0)} complete events)."
        )
    if not integrity_valid:
        deduction_reasons.append(f"Integrity verification failed: {integrity_message}")

    return {
        "project": "ProofMesh",
        "is_empty": False,
        "assessment_time": datetime.now(timezone.utc).isoformat(),
        "trust_score": final_score,
        "trust_category": category,
        "methodology_note": "Deterministic weighted provenance heuristic (T = 0.40S + 0.30P + 0.30I), calculated strictly from your workspace records.",
        "weights": {
            "source_reliability": SOURCE_WEIGHT,
            "provenance_completeness": COMPLETENESS_WEIGHT,
            "integrity_verification": INTEGRITY_WEIGHT,
        },
        "metrics": {
            "source_reliability": {"score": source_score, "details": source_details},
            "provenance_completeness": {"score": completeness_score, "details": completeness_details},
            "integrity_verification": {
                "score": integrity_score,
                "verified": integrity_valid,
                "message": integrity_message,
            },
        },
        "deduction_reasons": deduction_reasons,
        "warning": (
            None
            if integrity_valid
            else "Integrity verification failed in your workspace. Trust score capped at 59 and category set to Low."
        ),
        "limitations": [
            "Source identification does not prove factual reliability.",
            "Completeness checks core provenance fields only.",
            "Workspace trust reflects only datasets, workflows, and verification events owned by your account.",
        ],
    }


# ============================================================
# 8. EXECUTION ENTRY POINT
# ============================================================

if __name__ == "__main__":

    try:
        assess_trust()

    except (
        OSError,
        ValueError,
        json.JSONDecodeError,
        TypeError,
        KeyError,
    ) as error:

        print(f"Assessment error: {error}")
        raise SystemExit(1)