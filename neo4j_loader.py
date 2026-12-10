import json
import os
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from neo4j import GraphDatabase


# ============================================================
# Load environment variables
# ============================================================

load_dotenv()

URI = os.getenv(
    "NEO4J_URI",
    "bolt://127.0.0.1:7687"
)

USERNAME = os.getenv(
    "NEO4J_USER",
    "neo4j"
)

PASSWORD = os.getenv("NEO4J_PASSWORD")

DATABASE = os.getenv(
    "NEO4J_DATABASE",
    "proofmesh"
)

LOG_FILE = Path("provenance_logs.json")


# ============================================================
# Neo4j Provenance Loader
# ============================================================

class Neo4jProvenanceLoader:

    def __init__(self, uri=None, username=None, password=None, database=None):
        self.uri = uri or URI
        self.username = username or USERNAME
        self.password = password or PASSWORD
        self.database = database or DATABASE

        if not self.password:
            raise ValueError(
                "NEO4J_PASSWORD is missing. "
                "Add your Neo4j password to the .env file."
            )

        self.driver = GraphDatabase.driver(
            self.uri,
            auth=(self.username, self.password)
        )

    def get_session(self):
        """Return a session configured cleanly for cloud AuraDB or local Neo4j."""
        from urllib.parse import urlparse
        parsed = urlparse(self.uri)
        is_cloud = parsed.scheme in ("neo4j+s", "bolt+s", "neo4j+ssc", "bolt+ssc") or (
            parsed.hostname and "databases.neo4j.io" in parsed.hostname
        )
        clean_db = (self.database or "").strip()
        if is_cloud:
            if clean_db and clean_db.lower() != "proofmesh":
                return self.driver.session(database=clean_db)
            return self.driver.session()
        if clean_db:
            return self.driver.session(database=clean_db)
        return self.driver.session()

    # --------------------------------------------------------
    # Connection
    # --------------------------------------------------------

    def verify_connection(self):

        self.driver.verify_connectivity()

        print("Neo4j connection: OK")

    def ensure_constraints(self):
        """Ensure required uniqueness constraints exist in Neo4j (compatible with AuraDB & local)."""
        constraints = [
            "CREATE CONSTRAINT agent_id_unique IF NOT EXISTS FOR (a:Agent) REQUIRE a.agent_id IS UNIQUE",
            "CREATE CONSTRAINT tool_id_unique IF NOT EXISTS FOR (t:Tool) REQUIRE t.tool_id IS UNIQUE",
            "CREATE CONSTRAINT source_id_unique IF NOT EXISTS FOR (s:DataSource) REQUIRE s.source_id IS UNIQUE",
            "CREATE CONSTRAINT dataset_id_unique IF NOT EXISTS FOR (d:Dataset) REQUIRE d.dataset_id IS UNIQUE",
            "CREATE CONSTRAINT decision_id_unique IF NOT EXISTS FOR (d:Decision) REQUIRE d.decision_id IS UNIQUE",
            "CREATE CONSTRAINT workflow_id_unique IF NOT EXISTS FOR (w:Workflow) REQUIRE w.workflow_id IS UNIQUE",
            "CREATE CONSTRAINT request_id_unique IF NOT EXISTS FOR (u:UserRequest) REQUIRE u.request_id IS UNIQUE",
            "CREATE CONSTRAINT model_name_unique IF NOT EXISTS FOR (m:Model) REQUIRE m.model_name IS UNIQUE",
            "CREATE CONSTRAINT evidence_id_unique IF NOT EXISTS FOR (e:Evidence) REQUIRE e.evidence_id IS UNIQUE",
            "CREATE CONSTRAINT event_id_unique IF NOT EXISTS FOR (p:ProvenanceEvent) REQUIRE p.event_id IS UNIQUE",
            "CREATE CONSTRAINT file_id_unique IF NOT EXISTS FOR (f:DatasetFile) REQUIRE f.file_id IS UNIQUE",
            "CREATE CONSTRAINT hash_id_unique IF NOT EXISTS FOR (h:SHA256Hash) REQUIRE h.hash_id IS UNIQUE",
            "CREATE CONSTRAINT ver_event_id_unique IF NOT EXISTS FOR (v:VerificationEvent) REQUIRE v.event_id IS UNIQUE",
            "CREATE CONSTRAINT run_id_unique IF NOT EXISTS FOR (tr:TrainingRun) REQUIRE tr.run_id IS UNIQUE",
            "CREATE CONSTRAINT model_ver_id_unique IF NOT EXISTS FOR (mv:ModelVersion) REQUIRE mv.model_version_id IS UNIQUE",
            "CREATE CONSTRAINT pred_id_unique IF NOT EXISTS FOR (pr:Prediction) REQUIRE pr.prediction_id IS UNIQUE",
        ]
        try:
            with self.get_session() as session:
                for query in constraints:
                    try:
                        session.run(query)
                    except Exception:
                        pass
        except Exception:
            pass

    # --------------------------------------------------------
    # Load provenance JSON
    # --------------------------------------------------------

    def load_events(self):

        if not LOG_FILE.exists():

            raise FileNotFoundError(
                f"{LOG_FILE} was not found."
            )

        with open(
            LOG_FILE,
            "r",
            encoding="utf-8"
        ) as file:

            events = json.load(file)

        if not isinstance(events, list):

            raise ValueError(
                "provenance_logs.json must contain a JSON list."
            )

        print(
            f"Loaded {len(events)} provenance events."
        )

        return events

    # ========================================================
    # CREATE NODES
    # ========================================================

    def create_agent(
        self,
        agent_id,
        model
    ):

        query = """
        MERGE (a:Agent {agent_id: $agent_id})
        SET a.model = $model
        RETURN a
        """

        with self.get_session() as session:

            session.run(
                query,
                agent_id=agent_id,
                model=model
            )

    # --------------------------------------------------------

    def create_tool(
        self,
        tool_id,
        name
    ):

        query = """
        MERGE (t:Tool {tool_id: $tool_id})
        SET t.name = $name
        RETURN t
        """

        with self.get_session() as session:

            session.run(
                query,
                tool_id=tool_id,
                name=name
            )

    # --------------------------------------------------------

    def create_source(
        self,
        source_id,
        name,
        user_id=None,
    ):

        query = """
        MERGE (s:DataSource {source_id: $source_id})
        SET s.name = $name,
            s.user_id = COALESCE($user_id, s.user_id)
        RETURN s
        """

        with self.get_session() as session:

            session.run(
                query,
                source_id=source_id,
                name=name,
                user_id=user_id,
            )

    # --------------------------------------------------------

    def create_decision(
        self,
        decision_id,
        description,
        status,
        event_id=None,
        user_id=None,
    ):

        query = """
        MERGE (d:Decision {decision_id: $decision_id})
        SET d.description = $description,
            d.status = $status,
            d.event_id = $event_id,
            d.user_id = COALESCE($user_id, d.user_id)
        RETURN d
        """

        with self.get_session() as session:

            session.run(
                query,
                decision_id=decision_id,
                description=description,
                status=status,
                event_id=event_id,
                user_id=user_id,
            )

    def create_workflow(self, workflow_id, name, status="completed", user_id=None):
        query = """
        MERGE (w:Workflow {workflow_id: $workflow_id})
        SET w.name = $name,
            w.status = $status,
            w.user_id = COALESCE($user_id, w.user_id)
        RETURN w
        """
        with self.get_session() as session:
            session.run(query, workflow_id=workflow_id, name=name, status=status, user_id=user_id)

    def create_user_request(self, request_id, query_text, timestamp=None, user_id=None):
        query = """
        MERGE (u:UserRequest {request_id: $request_id})
        SET u.query = $query,
            u.timestamp = $timestamp,
            u.user_id = COALESCE($user_id, u.user_id)
        RETURN u
        """
        with self.get_session() as session:
            session.run(query, request_id=request_id, query=query_text, timestamp=timestamp, user_id=user_id)

    def create_dataset(self, dataset_id, name, sha256=None, verification_status="UNVERIFIED", user_id=None):
        query = """
        MERGE (d:Dataset {dataset_id: $dataset_id})
        SET d.name = $name,
            d.sha256 = COALESCE($sha256, d.sha256),
            d.verification_status = COALESCE($verification_status, d.verification_status),
            d.user_id = COALESCE($user_id, d.user_id)
        RETURN d
        """
        with self.get_session() as session:
            session.run(query, dataset_id=dataset_id, name=name, sha256=sha256, verification_status=verification_status, user_id=user_id)

    def create_model(self, model_name, provider="Google Gemini"):
        query = """
        MERGE (m:Model {model_name: $model_name})
        SET m.provider = $provider
        RETURN m
        """
        with self.get_session() as session:
            session.run(query, model_name=model_name, provider=provider)

    def create_evidence(self, evidence_id, content, source_id=None, user_id=None):
        query = """
        MERGE (e:Evidence {evidence_id: $evidence_id})
        SET e.content = $content,
            e.source_id = $source_id,
            e.user_id = COALESCE($user_id, e.user_id)
        RETURN e
        """
        with self.get_session() as session:
            session.run(query, evidence_id=evidence_id, content=str(content)[:250], source_id=source_id, user_id=user_id)

    def create_provenance_event(self, event_id, sequence, event_type, timestamp=None, user_id=None):
        query = """
        MERGE (p:ProvenanceEvent {event_id: $event_id})
        SET p.sequence = $sequence,
            p.event_type = $event_type,
            p.timestamp = $timestamp,
            p.user_id = COALESCE($user_id, p.user_id)
        RETURN p
        """
        with self.get_session() as session:
            session.run(query, event_id=event_id, sequence=sequence, event_type=event_type, timestamp=timestamp, user_id=user_id)

    # ========================================================
    # CREATE RELATIONSHIPS
    # ========================================================

    def connect_user_request_workflow(self, request_id, workflow_id):
        query = """
        MATCH (u:UserRequest {request_id: $request_id})
        MATCH (w:Workflow {workflow_id: $workflow_id})
        MERGE (u)-[:SUBMITTED]->(w)
        """
        with self.get_session() as session:
            session.run(query, request_id=request_id, workflow_id=workflow_id)

    def connect_workflow_agent(self, workflow_id, agent_id):
        query = """
        MATCH (w:Workflow {workflow_id: $workflow_id})
        MATCH (a:Agent {agent_id: $agent_id})
        MERGE (w)-[:EXECUTED]->(a)
        """
        with self.get_session() as session:
            session.run(query, workflow_id=workflow_id, agent_id=agent_id)

    def connect_agent_dataset(self, agent_id, dataset_id):
        query = """
        MATCH (a:Agent {agent_id: $agent_id})
        MATCH (d:Dataset {dataset_id: $dataset_id})
        MERGE (a)-[:USED_DATASET]->(d)
        """
        with self.get_session() as session:
            session.run(query, agent_id=agent_id, dataset_id=dataset_id)

    def connect_dataset_source(self, dataset_id, source_id):
        query = """
        MATCH (d:Dataset {dataset_id: $dataset_id})
        MATCH (s:DataSource {source_id: $source_id})
        MERGE (d)-[:PROVIDED_BY]->(s)
        """
        with self.get_session() as session:
            session.run(query, dataset_id=dataset_id, source_id=source_id)

    def connect_tool_evidence(self, tool_id, evidence_id):
        query = """
        MATCH (t:Tool {tool_id: $tool_id})
        MATCH (e:Evidence {evidence_id: $evidence_id})
        MERGE (t)-[:GENERATED_EVIDENCE]->(e)
        """
        with self.get_session() as session:
            session.run(query, tool_id=tool_id, evidence_id=evidence_id)

    def connect_evidence_decision(self, evidence_id, decision_id):
        query = """
        MATCH (e:Evidence {evidence_id: $evidence_id})
        MATCH (d:Decision {decision_id: $decision_id})
        MERGE (e)-[:INFLUENCED]->(d)
        """
        with self.get_session() as session:
            session.run(query, evidence_id=evidence_id, decision_id=decision_id)

    def connect_event_sequence(self, prev_event_id, next_event_id):
        query = """
        MATCH (p1:ProvenanceEvent {event_id: $prev_event_id})
        MATCH (p2:ProvenanceEvent {event_id: $next_event_id})
        MERGE (p1)-[:FOLLOWED_BY]->(p2)
        """
        with self.get_session() as session:
            session.run(query, prev_event_id=prev_event_id, next_event_id=next_event_id)

    def connect_agent_tool(
        self,
        agent_id,
        tool_id
    ):

        query = """
        MATCH (a:Agent {agent_id: $agent_id})
        MATCH (t:Tool {tool_id: $tool_id})

        MERGE (a)-[:USED_TOOL]->(t)
        """

        with self.get_session() as session:

            session.run(
                query,
                agent_id=agent_id,
                tool_id=tool_id
            )

    # --------------------------------------------------------

    def connect_tool_source(
        self,
        tool_id,
        source_id
    ):

        query = """
        MATCH (t:Tool {tool_id: $tool_id})
        MATCH (s:DataSource {source_id: $source_id})

        MERGE (t)-[:RETRIEVED_FROM]->(s)
        """

        with self.get_session() as session:

            session.run(
                query,
                tool_id=tool_id,
                source_id=source_id
            )

    # --------------------------------------------------------

    def connect_source_decision(
        self,
        source_id,
        decision_id
    ):

        query = """
        MATCH (s:DataSource {source_id: $source_id})
        MATCH (d:Decision {decision_id: $decision_id})

        MERGE (s)-[:INFLUENCED]->(d)
        """

        with self.get_session() as session:

            session.run(
                query,
                source_id=source_id,
                decision_id=decision_id
            )

    # --------------------------------------------------------

    def connect_agent_decision(
        self,
        agent_id,
        decision_id
    ):

        query = """
        MATCH (a:Agent {agent_id: $agent_id})
        MATCH (d:Decision {decision_id: $decision_id})

        MERGE (a)-[:MADE_DECISION]->(d)
        """

        with self.get_session() as session:

            session.run(
                query,
                agent_id=agent_id,
                decision_id=decision_id
            )

    def link_dataset_workflow_decision(
        self,
        dataset_id: str,
        workflow_id: str,
        workflow_name: str,
        tool_id: str,
        evidence_summary: str,
        decision_summary: str,
        owner_user_id: Optional[int] = None,
        agent_id: str = "ProofMesh-Agent",
        model_name: str = "Google Gemini",
    ):
        """
        Connect DataSource <- Dataset -> Workflow -> Tool -> Evidence -> Decision
        and Agent -> USED_TOOL / MADE_DECISION / RETRIEVED_FROM / INFLUENCED in Neo4j.
        """
        evidence_id = f"ev_{workflow_id}"
        decision_id = f"decision_{workflow_id}"
        source_id = f"src_{dataset_id}"
        query = """
        MERGE (d:Dataset {dataset_id: $dataset_id})
        SET d.user_id = COALESCE($user_id, d.user_id)
        MERGE (s:DataSource {source_id: $source_id})
        SET s.user_id = COALESCE($user_id, s.user_id)
        MERGE (a:Agent {agent_id: $agent_id})
        SET a.model = COALESCE($model_name, a.model)
        MERGE (w:Workflow {workflow_id: $workflow_id})
        SET w.name = $workflow_name,
            w.status = 'completed',
            w.user_id = COALESCE($user_id, w.user_id)
        MERGE (t:Tool {tool_id: $tool_id})
        SET t.name = $tool_id
        MERGE (e:Evidence {evidence_id: $evidence_id})
        SET e.content = $evidence_summary,
            e.user_id = COALESCE($user_id, e.user_id)
        MERGE (dec:Decision {decision_id: $decision_id})
        SET dec.description = $decision_summary,
            dec.status = 'RECORDED',
            dec.user_id = COALESCE($user_id, dec.user_id)

        MERGE (d)-[:USED_IN_WORKFLOW]->(w)
        MERGE (w)-[:USED_DATASET]->(d)
        MERGE (w)-[:EXECUTED]->(a)
        MERGE (a)-[:USED_TOOL]->(t)
        MERGE (a)-[:MADE_DECISION]->(dec)
        MERGE (w)-[:INVOKED_TOOL]->(t)
        MERGE (t)-[:RETRIEVED_FROM]->(s)
        MERGE (t)-[:CAPTURED_EVIDENCE]->(e)
        MERGE (e)-[:SUPPORTED_DECISION]->(dec)
        MERGE (d)-[:INFLUENCED]->(dec)
        MERGE (s)-[:INFLUENCED]->(dec)
        """
        with self.get_session() as session:
            session.run(
                query,
                dataset_id=dataset_id,
                source_id=source_id,
                agent_id=agent_id,
                model_name=model_name,
                workflow_id=workflow_id,
                workflow_name=workflow_name,
                tool_id=tool_id,
                evidence_id=evidence_id,
                evidence_summary=str(evidence_summary or "")[:300],
                decision_id=decision_id,
                decision_summary=str(decision_summary or "")[:300],
                user_id=owner_user_id,
            )

    # ========================================================
    # PROCESS EVENTS
    # ========================================================

    def process_events(self, events):

        agent_cache = set()
        tool_cache = set()
        source_cache = set()

        for event in events:
            ev_id = str(event.get("event_id") or "")
            ev_type = event.get("event_type", "EVENT")
            ev_seq = event.get("sequence", 0)
            ev_ts = event.get("timestamp")
            ev_meta = event.get("metadata") or {}
            ev_uid = ev_meta.get("user_id") if isinstance(ev_meta, dict) else None
            if ev_id:
                try:
                    self.create_provenance_event(ev_id, ev_seq, ev_type, ev_ts, user_id=ev_uid)
                except Exception:
                    pass

        # ----------------------------------------------------
        # Connect sequential events
        # ----------------------------------------------------
        for i in range(len(events) - 1):
            e1 = str(events[i].get("event_id") or "")
            e2 = str(events[i + 1].get("event_id") or "")
            if e1 and e2:
                try:
                    self.connect_event_sequence(e1, e2)
                except Exception:
                    pass

        # ----------------------------------------------------
        # PASS 1
        # Create Workflow, UserRequest, Agent, Tool, Evidence and DataSource nodes
        # ----------------------------------------------------

        for event in events:

            event_type = event.get(
                "event_type"
            )

            agent_name = event.get(
                "agent",
                "ProofMesh-Agent"
            )

            model_name = event.get(
                "model"
            )

            tool_name = event.get(
                "tool"
            )

            metadata = event.get(
                "metadata",
                {}
            ) or {}
            meta_uid = metadata.get("user_id") if isinstance(metadata, dict) else None
            workflow_id = metadata.get("workflow_id")
            if workflow_id:
                try:
                    self.create_workflow(workflow_id, name=f"Workflow-{workflow_id}", user_id=meta_uid)
                    self.connect_workflow_agent(workflow_id, agent_name)
                except Exception:
                    pass

            if event_type == "DATASET_USED":
                ds_id = metadata.get("dataset_id")
                ds_name = metadata.get("dataset_name") or ds_id
                ds_hash = metadata.get("dataset_hash")
                if ds_id:
                    try:
                        self.create_dataset(
                            ds_id,
                            ds_name,
                            sha256=ds_hash,
                            verification_status=metadata.get("verification_status", "UNVERIFIED"),
                            user_id=meta_uid,
                        )
                        self.connect_agent_dataset(agent_name, ds_id)
                    except Exception:
                        pass

            if event_type == "USER_REQUEST":
                req_id = f"req_{event.get('event_id', workflow_id or '0')}"
                query_txt = str(event.get("input") or "")
                try:
                    self.create_user_request(req_id, query_txt, event.get("timestamp"), user_id=meta_uid)
                    if workflow_id:
                        self.connect_user_request_workflow(req_id, workflow_id)
                except Exception:
                    pass

            # =================================================
            # AGENT
            # =================================================

            agent_id = agent_name

            if agent_id not in agent_cache:

                self.create_agent(
                    agent_id=agent_id,
                    model=model_name or "Unknown-Model"
                )

                agent_cache.add(
                    agent_id
                )

            # =================================================
            # TOOL
            # =================================================

            if tool_name:

                tool_id = tool_name

                if tool_id not in tool_cache:

                    self.create_tool(
                        tool_id=tool_id,
                        name=tool_name
                    )

                    tool_cache.add(
                        tool_id
                    )

                self.connect_agent_tool(
                    agent_id,
                    tool_id
                )

            # =================================================
            # DATA SOURCE
            #
            # IMPORTANT:
            # Only EVIDENCE_CAPTURED creates a DataSource.
            # There is NO fallback source.
            # =================================================

            if event_type == "EVIDENCE_CAPTURED":

                source_name = metadata.get(
                    "source"
                )

                if source_name:

                    source_id = (
                        f"src_{metadata['dataset_id']}"
                        if metadata.get("dataset_id")
                        else source_name.strip().lower().replace(" ", "_")
                    )

                    if source_id not in source_cache:

                        self.create_source(
                            source_id=source_id,
                            name=source_name,
                            user_id=meta_uid,
                        )

                        source_cache.add(
                            source_id
                        )

                    if tool_name:

                        self.connect_tool_source(
                            tool_id=tool_name,
                            source_id=source_id
                        )

                    evidence_id = f"ev_{event.get('event_id', source_id)}"
                    out_content = event.get("output", "")
                    try:
                        self.create_evidence(evidence_id, out_content, source_id, user_id=meta_uid)
                        if tool_name:
                            self.connect_tool_evidence(tool_name, evidence_id)
                    except Exception:
                        pass

        # ----------------------------------------------------
        # PASS 2
        # Create Decision and connect source → decision
        # ----------------------------------------------------

        for event in events:

            event_type = event.get(
                "event_type"
            )

            if event_type != "DECISION":
                continue

            agent_name = event.get(
                "agent",
                "ProofMesh-Agent"
            )

            metadata = event.get(
                "metadata",
                {}
            ) or {}
            meta_uid = metadata.get("user_id") if isinstance(metadata, dict) else None

            input_value = event.get(
                "input",
                ""
            )

            output_value = event.get(
                "output",
                ""
            )

            decision_id = (
                f"decision_"
                f"{event.get('event_id')}"
            )

            description = (
                f"Input: {input_value} | "
                f"Output: {output_value}"
            )

            status = metadata.get(
                "status",
                "RECORDED"
            )

            # ----------------------------------------------
            # Create Decision
            # ----------------------------------------------

            self.create_decision(
                decision_id=decision_id,
                description=description,
                status=status,
                event_id=event.get(
                    "event_id"
                ),
                user_id=meta_uid,
            )

            # ----------------------------------------------
            # Agent → Decision
            # ----------------------------------------------

            self.connect_agent_decision(
                agent_id=agent_name,
                decision_id=decision_id
            )

            # ----------------------------------------------
            # Find the actual evidence source
            # ----------------------------------------------

            for evidence_event in events:

                if (
                    evidence_event.get(
                        "event_type"
                    )
                    != "EVIDENCE_CAPTURED"
                ):
                    continue

                evidence_metadata = (
                    evidence_event.get(
                        "metadata",
                        {}
                    )
                )

                source_name = (
                    evidence_metadata.get(
                        "source"
                    )
                )

                if not source_name:
                    continue

                source_id = (
                    f"src_{evidence_metadata['dataset_id']}"
                    if evidence_metadata.get("dataset_id")
                    else source_name.strip().lower().replace(" ", "_")
                )

                # ------------------------------------------
                # Source → Decision
                # ------------------------------------------

                self.connect_source_decision(
                    source_id=source_id,
                    decision_id=decision_id
                )

            print(
                f"Imported decision: "
                f"{decision_id}"
            )

    # ========================================================
    # RUN
    # ========================================================

    def run(self, events=None):
        """
        Verify connection, ensure schema constraints, load events if not provided, and process into Neo4j graph.
        """
        self.verify_connection()
        self.ensure_constraints()
        if events is None:
            events = self.load_events()
        self.process_events(events)
        self.close()

    # ========================================================
    # CLOSE
    # ========================================================

    def close(self):

        self.driver.close()


# ============================================================
# MAIN
# ============================================================

def main():

    loader = Neo4jProvenanceLoader()

    try:

        print("=" * 60)
        print(
            "ProofMesh - Week 3 "
            "Neo4j Provenance Import"
        )
        print("=" * 60)

        print(
            f"Database: {DATABASE}"
        )

        print()

        # 1. Verify connection
        loader.verify_connection()

        # 2. Load provenance events
        events = loader.load_events()

        # 3. Create graph
        loader.process_events(
            events
        )

        print()
        print("=" * 60)
        print(
            "PROVENANCE GRAPH IMPORT COMPLETED"
        )
        print("=" * 60)

    finally:

        loader.close()


# ============================================================
# RUN
# ============================================================

if __name__ == "__main__":
    main()