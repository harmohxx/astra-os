"""Local ASTRA operational-record service using only the Python standard library.

This is a backend service library, not a dashboard mockup. It stores local case,
evidence, geographic, emergency, identity, and audit records in SQLite.
"""
import hashlib
import json
import mimetypes
import os
import secrets
import shutil
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path

ROLES = {
    "system-administrator", "security-administrator", "intelligence-analyst",
    "investigator", "digital-forensics-officer", "geospatial-analyst",
    "emergency-operations-officer", "auditor", "read-only-user",
}
# Application-level sensitivity labels (Bell-LaPadula-style read-down / no-read-up).
# NOTE: This is NOT a certified or accredited military Multi-Level Security (MLS) kernel.
CLASSIFICATION_LEVELS = {
    "UNCLASSIFIED": 0,
    "INTERNAL": 1,
    "RESTRICTED": 2,
    "SENSITIVE": 3,
}
PASSWORD_ITERATIONS = int(os.getenv("ASTRA_PASSWORD_ITERATIONS", "200000"))


def now():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


class AstraStore:
    def __init__(self, root):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.evidence_root = self.root / "evidence" / "originals"
        self.evidence_root.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.db = sqlite3.connect(self.root / "astra.db", check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys=ON")

    def initialize(self):
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS users (
              username TEXT PRIMARY KEY, role TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1,
              created_at TEXT NOT NULL, password_salt TEXT, password_hash TEXT,
              clearance TEXT NOT NULL DEFAULT 'UNCLASSIFIED'
            );
            CREATE TABLE IF NOT EXISTS sessions (
              session_id TEXT PRIMARY KEY, username TEXT NOT NULL REFERENCES users(username),
              expires_at TEXT NOT NULL, created_at TEXT NOT NULL, revoked INTEGER NOT NULL DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS cases (
              case_id TEXT PRIMARY KEY, title TEXT NOT NULL, scope TEXT NOT NULL,
              status TEXT NOT NULL, created_by TEXT NOT NULL, created_at TEXT NOT NULL,
              classification TEXT NOT NULL DEFAULT 'UNCLASSIFIED'
            );
            CREATE TABLE IF NOT EXISTS evidence (
              evidence_id TEXT PRIMARY KEY, case_id TEXT NOT NULL REFERENCES cases(case_id),
              original_name TEXT NOT NULL, stored_path TEXT NOT NULL UNIQUE, sha256 TEXT NOT NULL,
              size_bytes INTEGER NOT NULL, metadata_json TEXT NOT NULL DEFAULT '{}', added_by TEXT NOT NULL, added_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS geo_records (
              record_id TEXT PRIMARY KEY, latitude REAL NOT NULL, longitude REAL NOT NULL,
              category TEXT NOT NULL, description TEXT NOT NULL, source TEXT NOT NULL,
              occurred_at TEXT NOT NULL, confidence TEXT NOT NULL, verification_status TEXT NOT NULL,
              updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS emergency_incidents (
              incident_id TEXT PRIMARY KEY, title TEXT NOT NULL, category TEXT NOT NULL,
              severity TEXT NOT NULL, status TEXT NOT NULL, latitude REAL, longitude REAL,
              source TEXT NOT NULL, created_by TEXT NOT NULL, created_at TEXT NOT NULL,
              updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS entities (
              entity_id TEXT PRIMARY KEY, entity_type TEXT NOT NULL, name TEXT NOT NULL,
              source TEXT NOT NULL, verification_status TEXT NOT NULL, created_by TEXT NOT NULL, created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS relationships (
              relationship_id TEXT PRIMARY KEY, source_entity_id TEXT NOT NULL REFERENCES entities(entity_id),
              target_entity_id TEXT NOT NULL REFERENCES entities(entity_id), relation_type TEXT NOT NULL,
              source_reference TEXT NOT NULL, verification_status TEXT NOT NULL, created_by TEXT NOT NULL, created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS timeline_events (
              event_id TEXT PRIMARY KEY, case_id TEXT REFERENCES cases(case_id), occurred_at TEXT NOT NULL,
              description TEXT NOT NULL, source_reference TEXT NOT NULL, confidence TEXT NOT NULL,
              created_by TEXT NOT NULL, created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS audit_log (
              sequence INTEGER PRIMARY KEY AUTOINCREMENT, occurred_at TEXT NOT NULL,
              actor TEXT NOT NULL, action TEXT NOT NULL, object_type TEXT NOT NULL,
              object_id TEXT NOT NULL, details TEXT NOT NULL, previous_hash TEXT NOT NULL,
              entry_hash TEXT NOT NULL UNIQUE
            );
            CREATE TABLE IF NOT EXISTS collections (
              collection_id TEXT PRIMARY KEY, source_json TEXT NOT NULL,
              collected_at TEXT NOT NULL, record_count INTEGER NOT NULL,
              payload_sha256 TEXT NOT NULL, payload_json TEXT NOT NULL,
              collected_by TEXT NOT NULL, created_at TEXT NOT NULL
            );
        """)
        columns = {row[1] for row in self.db.execute("PRAGMA table_info(evidence)")}
        if "metadata_json" not in columns:
            self.db.execute("ALTER TABLE evidence ADD COLUMN metadata_json TEXT NOT NULL DEFAULT '{}'")
        user_columns = {row[1] for row in self.db.execute("PRAGMA table_info(users)")}
        for column in ("password_salt", "password_hash"):
            if column not in user_columns:
                self.db.execute(f"ALTER TABLE users ADD COLUMN {column} TEXT")
        if "clearance" not in user_columns:
            self.db.execute("ALTER TABLE users ADD COLUMN clearance TEXT NOT NULL DEFAULT 'UNCLASSIFIED'")
        case_columns = {row[1] for row in self.db.execute("PRAGMA table_info(cases)")}
        if "classification" not in case_columns:
            self.db.execute("ALTER TABLE cases ADD COLUMN classification TEXT NOT NULL DEFAULT 'UNCLASSIFIED'")
        self.db.commit()

    def close(self):
        """Release the SQLite file explicitly (required for Windows cleanup)."""
        self.db.close()

    def _require_role(self, actor, permitted):
        record = self.db.execute("SELECT role, active FROM users WHERE username=?", (actor,)).fetchone()
        if not record or not record["active"] or record["role"] not in permitted:
            raise PermissionError(f"{actor} lacks required role")

    def audit(self, actor, action, object_type, object_id, details):
        previous = self.db.execute("SELECT entry_hash FROM audit_log ORDER BY sequence DESC LIMIT 1").fetchone()
        previous_hash = previous[0] if previous else "0" * 64
        occurred_at = now()
        serialized = json.dumps(details, sort_keys=True, separators=(",", ":"))
        payload = "|".join((occurred_at, actor, action, object_type, object_id, serialized, previous_hash))
        entry_hash = hashlib.sha256(payload.encode()).hexdigest()
        self.db.execute("""INSERT INTO audit_log
            (occurred_at, actor, action, object_type, object_id, details, previous_hash, entry_hash)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (occurred_at, actor, action, object_type, object_id, serialized, previous_hash, entry_hash))
        self.db.commit()

    @staticmethod
    def _password_hash(password, salt):
        if len(password) < 12:
            raise ValueError("password must contain at least 12 characters")
        return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt), PASSWORD_ITERATIONS).hex()

    def _require_clearance(self, actor, label):
        norm = str(label).upper()
        if norm not in CLASSIFICATION_LEVELS:
            raise ValueError(f"unknown classification label: {label}")
        record = self.db.execute("SELECT clearance, active FROM users WHERE username=?", (actor,)).fetchone()
        if not record or not record["active"]:
            raise PermissionError(f"{actor} is inactive or unknown")
        actor_clearance = str(record["clearance"] or "UNCLASSIFIED").upper()
        if CLASSIFICATION_LEVELS.get(actor_clearance, 0) < CLASSIFICATION_LEVELS[norm]:
            raise PermissionError(f"{actor} clearance ({actor_clearance}) is below required label ({norm})")

    def add_user(self, actor, username, role, password=None, clearance="UNCLASSIFIED"):
        if role not in ROLES:
            raise ValueError("unknown role")
        norm_clearance = str(clearance).upper()
        if norm_clearance not in CLASSIFICATION_LEVELS:
            raise ValueError(f"unknown clearance: {clearance}")
        existing = self.db.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        if existing:
            self._require_role(actor, {"system-administrator"})
        salt = secrets.token_hex(16) if password else None
        digest = self._password_hash(password, salt) if password else None
        self.db.execute(
            "INSERT INTO users (username, role, active, created_at, password_salt, password_hash, clearance) VALUES (?, ?, 1, ?, ?, ?, ?)",
            (username, role, now(), salt, digest, norm_clearance),
        )
        self.db.commit()
        self.audit(actor, "user.add", "user", username, {"role": role, "clearance": norm_clearance})

    def authenticate(self, username, password, session_hours=8):
        from datetime import timedelta
        user = self.db.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
        if not user or not user["active"] or not user["password_salt"]:
            raise PermissionError("authentication failed")
        proposed = self._password_hash(password, user["password_salt"])
        if not secrets.compare_digest(proposed, user["password_hash"]):
            raise PermissionError("authentication failed")
        created = datetime.now(timezone.utc).replace(microsecond=0)
        session_id = secrets.token_urlsafe(32)
        expires = created + timedelta(hours=session_hours)
        self.db.execute("INSERT INTO sessions VALUES (?, ?, ?, ?, 0)",
                        (session_id, username, expires.isoformat(), created.isoformat()))
        self.db.commit()
        self.audit(username, "session.create", "session", session_id, {"expires_at": expires.isoformat()})
        return session_id

    def actor_for_session(self, session_id):
        session = self.db.execute("SELECT username, expires_at, revoked FROM sessions WHERE session_id=?", (session_id,)).fetchone()
        if not session or session["revoked"] or datetime.fromisoformat(session["expires_at"]) <= datetime.now(timezone.utc):
            raise PermissionError("session is invalid or expired")
        return session["username"]

    def revoke_session(self, session_id):
        session = self.db.execute("SELECT username FROM sessions WHERE session_id=?", (session_id,)).fetchone()
        if not session:
            raise PermissionError("session is invalid or expired")
        self.db.execute("UPDATE sessions SET revoked=1 WHERE session_id=?", (session_id,))
        self.db.commit()
        self.audit(session["username"], "session.revoke", "session", session_id, {})

    def list_cases(self, actor):
        self._require_role(actor, ROLES)
        user = self.db.execute("SELECT clearance FROM users WHERE username=?", (actor,)).fetchone()
        max_level = CLASSIFICATION_LEVELS.get(str(user["clearance"] or "UNCLASSIFIED").upper(), 0)
        rows = self.db.execute("SELECT * FROM cases ORDER BY created_at DESC").fetchall()
        return [
            dict(row) for row in rows
            if CLASSIFICATION_LEVELS.get(str(row["classification"] or "UNCLASSIFIED").upper(), 0) <= max_level
        ]

    def get_case(self, actor, case_id):
        self._require_role(actor, ROLES)
        case = self.db.execute("SELECT * FROM cases WHERE case_id=?", (case_id,)).fetchone()
        if not case:
            raise ValueError("unknown case")
        self._require_clearance(actor, case["classification"] or "UNCLASSIFIED")
        evidence = [dict(r) for r in self.db.execute("SELECT * FROM evidence WHERE case_id=? ORDER BY added_at DESC", (case_id,))]
        timeline = [dict(r) for r in self.db.execute("SELECT * FROM timeline_events WHERE case_id=? ORDER BY occurred_at DESC", (case_id,))]
        return {"case": dict(case), "evidence": evidence, "timeline": timeline}

    def list_incidents(self, actor):
        self._require_role(actor, ROLES)
        return [dict(r) for r in self.db.execute("SELECT * FROM emergency_incidents ORDER BY created_at DESC")]

    def list_entities(self, actor):
        self._require_role(actor, ROLES)
        return [dict(r) for r in self.db.execute("SELECT * FROM entities ORDER BY created_at DESC")]

    def list_collections(self, actor):
        self._require_role(actor, ROLES)
        rows = self.db.execute(
            "SELECT collection_id, source_json, collected_at, record_count, payload_sha256, collected_by, created_at "
            "FROM collections ORDER BY created_at DESC"
        ).fetchall()
        result = []
        for row in rows:
            item = dict(row)
            item["sources"] = json.loads(item.pop("source_json"))
            result.append(item)
        return result

    def geo_feature_collection(self, actor):
        self._require_role(actor, ROLES)
        features = []
        for row in self.db.execute("SELECT * FROM geo_records ORDER BY updated_at DESC"):
            features.append({
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [row["longitude"], row["latitude"]]},
                "properties": {
                    "id": row["record_id"],
                    "kind": "geo_record",
                    "category": row["category"],
                    "description": row["description"],
                    "source": row["source"],
                    "occurred_at": row["occurred_at"],
                    "confidence": row["confidence"],
                    "verification_status": row["verification_status"],
                },
            })
        for row in self.db.execute("SELECT * FROM emergency_incidents WHERE latitude IS NOT NULL AND longitude IS NOT NULL"):
            features.append({
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [row["longitude"], row["latitude"]]},
                "properties": {
                    "id": row["incident_id"],
                    "kind": "incident",
                    "title": row["title"],
                    "category": row["category"],
                    "severity": row["severity"],
                    "status": row["status"],
                    "source": row["source"],
                    "occurred_at": row["created_at"],
                },
            })
        return {"type": "FeatureCollection", "features": features}

    def list_audit_entries(self, actor, limit=100):
        self._require_role(actor, {"auditor", "security-administrator", "system-administrator"})
        bounded = max(1, min(int(limit), 500))
        rows = self.db.execute("SELECT * FROM audit_log ORDER BY sequence DESC LIMIT ?", (bounded,)).fetchall()
        return [dict(r) for r in rows]

    def summary_counts(self):
        counts = {}
        for table in ("users", "cases", "evidence", "geo_records", "emergency_incidents", "entities", "collections", "audit_log"):
            counts[table] = self.db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        return counts

    def create_case(self, actor, title, scope, classification="UNCLASSIFIED"):
        self._require_role(actor, {"investigator", "digital-forensics-officer", "intelligence-analyst", "system-administrator"})
        norm_label = str(classification).upper()
        if norm_label not in CLASSIFICATION_LEVELS:
            raise ValueError(f"unknown classification label: {classification}")
        self._require_clearance(actor, norm_label)
        case_id = "CASE-" + secrets.token_hex(6).upper()
        self.db.execute(
            "INSERT INTO cases (case_id, title, scope, status, created_by, created_at, classification) VALUES (?, ?, ?, 'open', ?, ?, ?)",
            (case_id, title, scope, actor, now(), norm_label),
        )
        self.db.commit()
        self.audit(actor, "case.create", "case", case_id, {"title": title, "scope": scope, "classification": norm_label})
        return case_id

    def add_evidence(self, actor, case_id, source_path):
        self._require_role(actor, {"digital-forensics-officer", "system-administrator"})
        case_row = self.db.execute("SELECT classification FROM cases WHERE case_id=?", (case_id,)).fetchone()
        if not case_row:
            raise ValueError("unknown case")
        self._require_clearance(actor, case_row["classification"] or "UNCLASSIFIED")
        source = Path(source_path)
        if not source.is_file():
            raise ValueError("evidence source is not a file")
        digest = sha256_file(source)
        stat = source.stat()
        metadata = {
            "mime_type": mimetypes.guess_type(source.name)[0] or "application/octet-stream",
            "size_bytes": stat.st_size,
            "source_modified_at": datetime.fromtimestamp(stat.st_mtime, timezone.utc).replace(microsecond=0).isoformat(),
        }
        evidence_id = "EVID-" + secrets.token_hex(6).upper()
        destination = self.evidence_root / digest
        if not destination.exists():
            shutil.copy2(source, destination)
            os.chmod(destination, 0o444)
        self.db.execute("""INSERT INTO evidence
            (evidence_id, case_id, original_name, stored_path, sha256, size_bytes, metadata_json, added_by, added_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (evidence_id, case_id, source.name, str(destination.relative_to(self.root)), digest,
             destination.stat().st_size, json.dumps(metadata, sort_keys=True), actor, now()))
        self.db.commit()
        self.audit(actor, "evidence.add", "evidence", evidence_id, {"case_id": case_id, "sha256": digest})
        return evidence_id, digest

    def case_report(self, actor, case_id, destination_path):
        self._require_role(actor, {"investigator", "digital-forensics-officer", "auditor", "system-administrator"})
        case = self.db.execute("SELECT * FROM cases WHERE case_id=?", (case_id,)).fetchone()
        if not case:
            raise ValueError("unknown case")
        self._require_clearance(actor, case["classification"] or "UNCLASSIFIED")
        evidence = [dict(row) for row in self.db.execute("SELECT * FROM evidence WHERE case_id=? ORDER BY added_at", (case_id,))]
        report = {
            "report_type": "ASTRA case report",
            "generated_at": now(),
            "generated_by": actor,
            "case": dict(case),
            "evidence": evidence,
            "limitations": ["Report reflects locally stored records only.", "Unverified source claims are not conclusions."],
        }
        target = Path(destination_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        self.audit(actor, "case.report", "case", case_id, {"path": str(target), "evidence_count": len(evidence)})
        return target

    def add_entity(self, actor, entity_type, name, source, verification_status="unverified"):
        self._require_role(actor, {"investigator", "intelligence-analyst", "geospatial-analyst", "system-administrator"})
        entity_id = "ENT-" + secrets.token_hex(6).upper()
        self.db.execute("INSERT INTO entities VALUES (?, ?, ?, ?, ?, ?, ?)",
                        (entity_id, entity_type, name, source, verification_status, actor, now()))
        self.db.commit(); self.audit(actor, "entity.create", "entity", entity_id, {"type": entity_type, "source": source})
        return entity_id

    def relate_entities(self, actor, source_entity_id, target_entity_id, relation_type, source_reference, verification_status="unverified"):
        self._require_role(actor, {"investigator", "intelligence-analyst", "system-administrator"})
        relation_id = "REL-" + secrets.token_hex(6).upper()
        self.db.execute("INSERT INTO relationships VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                        (relation_id, source_entity_id, target_entity_id, relation_type, source_reference, verification_status, actor, now()))
        self.db.commit(); self.audit(actor, "relationship.create", "relationship", relation_id, {"source_reference": source_reference})
        return relation_id

    def add_timeline_event(self, actor, case_id, occurred_at, description, source_reference, confidence="unassessed"):
        self._require_role(actor, {"investigator", "digital-forensics-officer", "intelligence-analyst", "system-administrator"})
        event_id = "EVT-" + secrets.token_hex(6).upper()
        self.db.execute("INSERT INTO timeline_events VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                        (event_id, case_id, occurred_at, description, source_reference, confidence, actor, now()))
        self.db.commit(); self.audit(actor, "timeline.create", "timeline", event_id, {"case_id": case_id, "source_reference": source_reference})
        return event_id

    def verify_evidence(self, actor, evidence_id):
        self._require_role(actor, ROLES)
        record = self.db.execute("SELECT * FROM evidence WHERE evidence_id=?", (evidence_id,)).fetchone()
        if not record:
            raise ValueError("unknown evidence")
        actual = sha256_file(self.root / record["stored_path"])
        verified = secrets.compare_digest(actual, record["sha256"])
        self.audit(actor, "evidence.verify", "evidence", evidence_id, {"verified": verified, "sha256": actual})
        return verified

    def import_geojson(self, actor, source_path):
        self._require_role(actor, {"geospatial-analyst", "intelligence-analyst", "emergency-operations-officer", "system-administrator"})
        document = json.loads(Path(source_path).read_text(encoding="utf-8"))
        features = document.get("features", []) if document.get("type") == "FeatureCollection" else [document]
        imported = 0
        for feature in features:
            geometry, properties = feature.get("geometry", {}), feature.get("properties", {})
            if geometry.get("type") != "Point" or len(geometry.get("coordinates", [])) < 2:
                continue
            longitude, latitude = geometry["coordinates"][:2]
            if not -90 <= latitude <= 90 or not -180 <= longitude <= 180:
                continue
            record_id = "GEO-" + secrets.token_hex(6).upper()
            self.db.execute("INSERT INTO geo_records VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (record_id, latitude, longitude, str(properties.get("category", "uncategorized")),
                 str(properties.get("description", "")), str(properties.get("source", "import")),
                 str(properties.get("occurred_at", now())), str(properties.get("confidence", "unassessed")),
                 str(properties.get("verification_status", "unverified")), now()))
            imported += 1
        self.db.commit()
        self.audit(actor, "geo.import", "geo", str(source_path), {"records": imported})
        return imported

    def record_collection(self, actor, sources, records, collected_at=None):
        """Persist a hashed source snapshot and map-ready position records.

        Feed data remains unverified unless an operator independently verifies
        it.  The hash and audit entry make subsequent collection review and
        export possible; they do not make an upstream feed authoritative.
        """
        self._require_role(actor, {"intelligence-analyst", "geospatial-analyst", "investigator", "system-administrator"})
        if not isinstance(sources, list) or not isinstance(records, list):
            raise ValueError("sources and records must be lists")
        captured = collected_at or now()
        payload = {"sources": sources, "records": records, "collected_at": captured}
        serialized = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        digest = hashlib.sha256(serialized.encode("utf-8")).hexdigest()
        collection_id = "COL-" + secrets.token_hex(6).upper()
        self.db.execute("""INSERT INTO collections
            (collection_id, source_json, collected_at, record_count, payload_sha256, payload_json, collected_by, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (collection_id, json.dumps(sources, sort_keys=True), captured, len(records), digest, serialized, actor, now()))
        mapped = 0
        for record in records:
            latitude, longitude = record.get("latitude"), record.get("longitude")
            if not isinstance(latitude, (int, float)) or not isinstance(longitude, (int, float)):
                continue
            if not -90 <= latitude <= 90 or not -180 <= longitude <= 180:
                continue
            kind = str(record.get("kind", "observation"))
            label = record.get("callsign") or record.get("name") or record.get("icao24") or record.get("mmsi") or "unidentified"
            record_id = "GEO-" + secrets.token_hex(6).upper()
            self.db.execute("INSERT INTO geo_records VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (record_id, latitude, longitude, kind, f"{kind}: {label} (collection {collection_id})",
                 "ASTRA collection " + collection_id, captured, "unassessed", "unverified", now()))
            mapped += 1
        self.db.commit()
        self.audit(actor, "collection.record", "collection", collection_id,
                   {"payload_sha256": digest, "records": len(records), "mapped_geo_records": mapped})
        return collection_id, digest, mapped

    def export_collection(self, actor, collection_id):
        self._require_role(actor, ROLES)
        record = self.db.execute("SELECT * FROM collections WHERE collection_id=?", (collection_id,)).fetchone()
        if not record:
            raise ValueError("unknown collection")
        actual = hashlib.sha256(record["payload_json"].encode("utf-8")).hexdigest()
        verified = secrets.compare_digest(actual, record["payload_sha256"])
        self.audit(actor, "collection.export", "collection", collection_id, {"verified": verified})
        return json.loads(record["payload_json"]), verified

    def create_incident(self, actor, title, category, severity, source, latitude=None, longitude=None):
        self._require_role(actor, {"emergency-operations-officer", "system-administrator"})
        if latitude is not None and not -90 <= latitude <= 90:
            raise ValueError("invalid latitude")
        if longitude is not None and not -180 <= longitude <= 180:
            raise ValueError("invalid longitude")
        incident_id = "INC-" + secrets.token_hex(6).upper()
        timestamp = now()
        self.db.execute("INSERT INTO emergency_incidents VALUES (?, ?, ?, ?, 'open', ?, ?, ?, ?, ?, ?)",
            (incident_id, title, category, severity, latitude, longitude, source, actor, timestamp, timestamp))
        self.db.commit()
        self.audit(actor, "incident.create", "incident", incident_id, {"category": category, "source": source})
        return incident_id

    def verify_audit(self):
        previous_hash = "0" * 64
        for row in self.db.execute("SELECT * FROM audit_log ORDER BY sequence"):
            payload = "|".join((row["occurred_at"], row["actor"], row["action"], row["object_type"], row["object_id"], row["details"], previous_hash))
            if row["previous_hash"] != previous_hash or not secrets.compare_digest(row["entry_hash"], hashlib.sha256(payload.encode()).hexdigest()):
                return False
            previous_hash = row["entry_hash"]
        return True
