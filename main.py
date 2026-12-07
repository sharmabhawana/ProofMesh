import os

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from neo4j import GraphDatabase
from dotenv import load_dotenv

from provenance_integrity import verify_saved_chain, simulate_tampering_on_copy, CHAIN_FILE
from trust_assessment import assess_trust
from impact_analysis import analyze, build_graph_from_provenance_log

from auth.auth_database import initialize_database
from auth.db_session import check_db_connection
from auth.auth_routes import router as auth_router
from routers.workflows import router as workflows_router
from routers.uploads import router as uploads_router
from routers.reports import router as reports_router
from routers.datasets import router as datasets_router
from routers.provenance_analyzer import router as analyzer_router
from routers.ml import router as ml_router


# ============================================================
# 1. LOAD ENVIRONMENT VARIABLES
# ============================================================

load_dotenv()

NEO4J_URI = os.getenv(
    "NEO4J_URI",
    "bolt://127.0.0.1:7687"
)

NEO4J_USER = os.getenv(
    "NEO4J_USER",
    "neo4j"
)

NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD")

NEO4J_DATABASE = os.getenv(
    "NEO4J_DATABASE",
    "proofmesh"
)


# ============================================================
# 2. CREATE FASTAPI APPLICATION
# ============================================================

app = FastAPI(
    title="ProofMesh API",
    description=(
        "Backend API for AI Agent Provenance "
        "and Trust Framework"
    ),
    version="1.0.0"
)


# ============================================================
# 3. CONFIGURE CORS FOR REACT FRONTEND
# ============================================================

DEFAULT_CORS_ORIGINS = [
    "http://localhost:3000",
    "http://localhost:5173",
    "http://127.0.0.1:3000",
    "http://127.0.0.1:5173",
]

env_cors = os.getenv("CORS_ORIGINS", "").strip()
allowed_origins = list(DEFAULT_CORS_ORIGINS)

if env_cors:
    for origin in env_cors.split(","):
        cleaned = origin.strip()
        # Disallow wildcard origin with credentialed requests per CORS security spec
        if cleaned and cleaned != "*" and cleaned not in allowed_origins:
            allowed_origins.append(cleaned)

cors_regex = os.getenv("CORS_ORIGIN_REGEX", r"^https:\/\/.*(\.onrender\.com|\.vercel\.app)$").strip()

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_origin_regex=cors_regex if cors_regex else None,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)


# ============================================================
# 4. AUTHENTICATION INITIALIZATION
# ============================================================

initialize_database()

app.include_router(auth_router)
app.include_router(workflows_router)
app.include_router(uploads_router)
app.include_router(reports_router)
app.include_router(datasets_router)
app.include_router(analyzer_router)
app.include_router(ml_router)


# ============================================================
# 5. NEO4J CONNECTION FUNCTION
# ============================================================

def get_neo4j_driver():

    if not NEO4J_PASSWORD:
        raise HTTPException(
            status_code=503,
            detail="Neo4j password is not configured."
        )

    # Fast connectivity pre-check to prevent blocking on offline Neo4j
    import socket
    from urllib.parse import urlparse
    try:
        parsed = urlparse(NEO4J_URI)
        host = parsed.hostname or "127.0.0.1"
        port = parsed.port or 7687
        is_cloud = parsed.scheme in ("neo4j+s", "bolt+s", "neo4j+ssc", "bolt+ssc") or host not in ("127.0.0.1", "localhost")
        timeout = 3.0 if is_cloud else 0.5
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(timeout)
        s.connect((host, port))
        s.close()
    except Exception:
        raise HTTPException(
            status_code=503,
            detail="Neo4j service is offline or unreachable."
        )

    driver = None

    try:

        driver = GraphDatabase.driver(
            NEO4J_URI,
            auth=(NEO4J_USER, NEO4J_PASSWORD)
        )

        driver.verify_connectivity()

        return driver

    except Exception:

        if driver is not None:
            driver.close()

        raise HTTPException(
            status_code=503,
            detail="Unable to connect to Neo4j database."
        )


# ============================================================
# 6. HELPER FUNCTION TO GET NODE ID
# ============================================================

def get_node_id(node):

    properties = dict(node)

    id_properties = [
        "agent_id",
        "tool_id",
        "source_id",
        "decision_id",
        "dataset_id",
        "workflow_id",
        "evidence_id",
        "file_id",
        "hash_id",
        "run_id",
        "model_version_id",
        "prediction_id",
        "model_name",
        "request_id",
        "event_id",
        "id",
    ]

    for property_name in id_properties:

        if property_name in properties and properties[property_name] is not None:
            return str(properties[property_name])

    return str(node.element_id)


# ============================================================
# 7. HOME ENDPOINT
# ============================================================

@app.get("/")
def home():

    return {
        "project": "ProofMesh",
        "message": "ProofMesh Backend is running!",
        "status": "Success"
    }


# ============================================================
# 8. HEALTH CHECK ENDPOINT
# ============================================================

def _check_neo4j_health() -> dict:
    """
    Lightweight Neo4j connectivity probe for the health endpoint.
    Returns a plain dict — never raises, never exposes credentials.
    """
    import socket
    from urllib.parse import urlparse

    driver = None
    try:
        uri = NEO4J_URI
        user = NEO4J_USER
        password = NEO4J_PASSWORD
        db = NEO4J_DATABASE

        if not password:
            return {"status": "disconnected", "reason": "NEO4J_PASSWORD not configured"}

        # Socket pre-check (same timeout logic as get_neo4j_driver)
        parsed = urlparse(uri)
        host = parsed.hostname or "127.0.0.1"
        port = parsed.port or 7687
        is_cloud = parsed.scheme in ("neo4j+s", "bolt+s", "neo4j+ssc", "bolt+ssc") \
            or host not in ("127.0.0.1", "localhost")
        timeout = 3.0 if is_cloud else 0.5

        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(timeout)
        s.connect((host, port))
        s.close()

        # Driver + read-only query check
        driver = GraphDatabase.driver(uri, auth=(user, password))
        with driver.session(database=db) as session:
            result = session.run("RETURN 1 AS connection_test").single()
            if result is None or result["connection_test"] != 1:
                return {"status": "disconnected", "reason": "Unexpected query result"}

        return {"status": "connected", "host": host, "database": db}

    except Exception:
        return {"status": "disconnected", "reason": "Neo4j is offline or unreachable"}

    finally:
        if driver is not None:
            try:
                driver.close()
            except Exception:
                pass


@app.get("/health")
@app.get("/api/health")
def health_check():

    db_status = check_db_connection()
    neo4j_status = _check_neo4j_health()
    env_mode = os.getenv("ENVIRONMENT", "development")

    return {
        "status": "healthy",
        "backend": "FastAPI",
        "project": "ProofMesh",
        "environment": env_mode,
        "database": db_status,
        "neo4j": neo4j_status,
    }


@app.get("/api/public/overview")
def public_overview():
    """
    Non-sensitive public showcase metadata for unauthenticated visitors.
    Never exposes user records, private workflows, uploads, or credentials.
    """
    from universal_analyzer import UCI_BIKE_SHARING_METADATA

    chain_valid = False
    chain_records = 0
    try:
        if CHAIN_FILE.exists():
            import json
            with CHAIN_FILE.open("r", encoding="utf-8") as cf:
                cdata = json.load(cf)
                chain_records = int(cdata.get("record_count", len(cdata.get("records", []))))
            chain_valid = bool(verify_saved_chain())
    except Exception:
        chain_valid = False

    local_nodes, local_edges = build_graph_from_provenance_log()

    return {
        "project": "ProofMesh",
        "title": "Cryptographically Verifiable Provenance and Trust Framework for Autonomous AI Agents",
        "tagline": "Establish Trust. Verify Provenance. Understand Every AI Decision.",
        "capabilities": [
            "Universal Data Provenance Analyzer (File, Online URL, and File vs URL SHA-256 Comparison)",
            "Dataset-Aware Autonomous AI Workflows via Google Gemini & LangChain Controlled Pandas Tools",
            "Cryptographic SHA-256 Event Hash Chains & Tamper Detection",
            "Neo4j Causal Provenance Graphs & NetworkX/BFS Impact Analysis",
            "Evidence-Based Dataset Trust Assessment & ReportLab PDF/JSON Provenance Manifests",
        ],
        "benchmark_dataset": {
            "name": UCI_BIKE_SHARING_METADATA["dataset_name"],
            "repository": UCI_BIKE_SHARING_METADATA["repository"],
            "doi": UCI_BIKE_SHARING_METADATA["doi"],
            "license": UCI_BIKE_SHARING_METADATA["license"],
            "official_url": UCI_BIKE_SHARING_METADATA["official_page_url"],
            "primary_file": UCI_BIKE_SHARING_METADATA["primary_file"],
        },
        "sample_telemetry": {
            "integrity_chain_verified": chain_valid,
            "integrity_chain_records": chain_records,
            "sample_graph_nodes": len(local_nodes),
            "sample_graph_relationships": len(local_edges),
        },
        "oauth": {
            "google_enabled": bool(os.getenv("GOOGLE_OAUTH_CLIENT_ID") or os.getenv("GOOGLE_CLIENT_ID")),
        },
    }


# ============================================================
# 9. WORKFLOW GRAPH API
# ============================================================

@app.get("/api/workflow-graph")
def get_workflow_graph():

    driver = None
    try:
        driver = get_neo4j_driver()
    except HTTPException:
        driver = None

    if driver is not None:
        try:
            with driver.session(database=NEO4J_DATABASE) as session:
                query = """
                MATCH (n)
                OPTIONAL MATCH (n)-[r]->(m)
                RETURN n, r, m
                """
                result = session.run(query)
                nodes = {}
                relationships = []

                for record in result:
                    source_node = record["n"]
                    source_id = get_node_id(source_node)

                    # Add source node
                    nodes[source_id] = {
                        "id": source_id,
                        "type": list(source_node.labels)[0],
                        "properties": dict(source_node)
                    }

                    relationship = record["r"]
                    target_node = record["m"]

                    if (
                        relationship is not None
                        and target_node is not None
                    ):
                        target_id = get_node_id(target_node)
                        nodes[target_id] = {
                            "id": target_id,
                            "type": list(target_node.labels)[0],
                            "properties": dict(target_node)
                        }
                        relationships.append({
                            "source": source_id,
                            "target": target_id,
                            "type": relationship.type
                        })

                if nodes:
                    return {
                        "total_nodes": len(nodes),
                        "total_relationships": len(relationships),
                        "nodes": list(nodes.values()),
                        "relationships": relationships,
                        "source": "neo4j_live"
                    }
        except Exception:
            pass
        finally:
            driver.close()

    # Build graph dynamically from recorded provenance_logs.json + DB if Neo4j is offline or empty
    from impact_analysis import build_graph_from_database
    local_nodes, local_edges = build_graph_from_provenance_log()
    db_nodes, db_edges = build_graph_from_database()
    local_nodes.update(db_nodes)
    local_edges = local_edges + db_edges
    if local_nodes:
        formatted_nodes = []
        for raw_key, nd in local_nodes.items():
            props = nd.get("properties", {})
            lbls = nd.get("labels", ["Entity"])
            node_id = (
                props.get("agent_id")
                or props.get("tool_id")
                or props.get("source_id")
                or props.get("decision_id")
                or props.get("dataset_id")
                or props.get("workflow_id")
                or props.get("file_id")
                or props.get("hash_id")
                or props.get("run_id")
                or props.get("model_version_id")
                or props.get("prediction_id")
                or raw_key
            )
            formatted_nodes.append({
                "id": str(node_id),
                "type": lbls[0] if lbls else "Entity",
                "properties": props,
            })

        def _resolve_id(raw_k):
            nd = local_nodes.get(raw_k, {})
            props = nd.get("properties", {})
            return str(
                props.get("agent_id")
                or props.get("tool_id")
                or props.get("source_id")
                or props.get("decision_id")
                or props.get("dataset_id")
                or props.get("workflow_id")
                or props.get("file_id")
                or props.get("hash_id")
                or props.get("run_id")
                or props.get("model_version_id")
                or props.get("prediction_id")
                or raw_k
            )

        formatted_rels = [
            {
                "source": _resolve_id(edge["source"]),
                "target": _resolve_id(edge["target"]),
                "type": edge["relationship"],
            }
            for edge in local_edges
        ]
        return {
            "total_nodes": len(formatted_nodes),
            "total_relationships": len(formatted_rels),
            "nodes": formatted_nodes,
            "relationships": formatted_rels,
            "source": "provenance_ledger_local",
        }

    return {
        "total_nodes": 0,
        "total_relationships": 0,
        "nodes": [],
        "relationships": [],
        "source": "empty",
    }


# ============================================================
# 10. SHA-256 INTEGRITY STATUS API
# ============================================================

@app.get("/api/integrity-status")
def get_integrity_status():
    import json

    try:

        # Check whether the saved integrity chain exists
        if not CHAIN_FILE.exists():

            return {
                "status": "NOT_AVAILABLE",
                "integrity_verified": False,
                "record_count": 0,
                "chain_head": None,
                "message": (
                    "Integrity chain not found. "
                    "Build it first."
                ),
                "tampering_detected": None
            }

        record_count = 0
        chain_head = None
        try:
            with CHAIN_FILE.open("r", encoding="utf-8") as cf:
                cdata = json.load(cf)
                record_count = cdata.get("record_count", len(cdata.get("records", [])))
                chain_head = cdata.get("chain_head")
        except Exception:
            pass

        # Verify saved hash chain AND current provenance log
        is_valid = verify_saved_chain()

        if is_valid:

            return {
                "status": "PASS",
                "integrity_verified": True,
                "record_count": record_count,
                "chain_head": chain_head,
                "message": (
                    "SHA-256 hash chain and current "
                    "provenance log verification successful."
                ),
                "tampering_detected": False
            }

        else:

            return {
                "status": "FAIL",
                "integrity_verified": False,
                "record_count": record_count,
                "chain_head": chain_head,
                "message": (
                    "Integrity verification failed. "
                    "Possible tampering or chain inconsistency detected."
                ),
                "tampering_detected": True
            }

    except Exception:

        raise HTTPException(
            status_code=500,
            detail=(
                "Error while verifying "
                "provenance integrity."
            )
        )


@app.post("/api/integrity/simulate-tamper")
def simulate_tamper_demonstration():
    """
    Safely demonstrate tampering detection on an isolated in-memory copy
    of the provenance chain without modifying any production ledger files.
    """
    return simulate_tampering_on_copy()


# ============================================================
# 11. TRUST SCORE API
# ============================================================

@app.get("/api/trust-score")
def get_trust_score():

    try:

        # Reuse existing Week 6 trust assessment
        report = assess_trust()

        return {
            "project": report["project"],
            "trust_score": report["trust_score"],
            "trust_category": report["trust_category"],
            "methodology_note": report.get("methodology_note"),
            "weights": report["weights"],
            "metrics": report["metrics"],
            "deduction_reasons": report.get("deduction_reasons", []),
            "warning": report["warning"],
            "limitations": report["limitations"]
        }

    except Exception:

        raise HTTPException(
            status_code=500,
            detail="Unable to calculate ProofMesh trust score."
        )


# ============================================================
# 12. IMPACT ANALYSIS API
# ============================================================

@app.get("/api/impact-analysis")
def get_impact_analysis(
    node_type: str,
    node_id: str,
    unreliable: bool = False,
    check_integrity: bool = False
):

    driver = None
    try:
        driver = get_neo4j_driver()
    except HTTPException:
        driver = None

    try:

        # Validate the node type
        allowed_types = [
            "Agent",
            "Tool",
            "DataSource",
            "Decision",
            "Dataset",
            "TrainingRun",
            "ModelVersion",
        ]

        if node_type not in allowed_types:

            raise HTTPException(
                status_code=400,
                detail=(
                    "Invalid node_type. Use Agent, Tool, "
                    "DataSource, Dataset, TrainingRun, ModelVersion, or Decision."
                )
            )

        # Run impact analysis with Neo4j driver, falling back to local DB/ledger graph if node is missing in Neo4j
        try:
            report = analyze(
                driver=driver,
                node_type=node_type,
                node_id=node_id,
                unreliable=unreliable,
                check_integrity=check_integrity
            )
        except ValueError:
            if driver is not None:
                report = analyze(
                    driver=None,
                    node_type=node_type,
                    node_id=node_id,
                    unreliable=unreliable,
                    check_integrity=check_integrity
                )
            else:
                raise

        return report

    except HTTPException:
        raise

    except ValueError as error:

        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception as e:

        raise HTTPException(
            status_code=500,
            detail=f"Unable to perform impact analysis: {str(e)}"
        )

    finally:
        if driver is not None:
            driver.close()


if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", 8000))
    uvicorn.run("main:app", host="0.0.0.0", port=port, reload=False)
