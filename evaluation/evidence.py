"""Reconcile external host declarations with one independently graded comparison."""
import json
import re
import sys
from pathlib import Path

from boundary import canonical, treatment, unique
from verify import digest, snapshot


CONFIG = {"model", "revision", "scoring", "client", "effort", "sampling", "context",
          "budget", "tool_image", "examiner", "references", "host_revision"}


def fingerprint(config):
    if (not isinstance(config, dict) or config.keys() != CONFIG or
            not all(isinstance(v, str) and v.strip() for v in config.values())):
        raise ValueError("Provide all frozen configuration fields as non-empty strings")
    return digest(canonical(config).encode())


def validate(raw, expected, identity, rows, csv_sha256):
    data = json.loads(raw, object_pairs_hook=unique)
    if (not isinstance(data, dict) or data.keys() != {"config", "attempts", "csv_sha256"}
            or data["csv_sha256"] != csv_sha256):
        raise ValueError("Expected config, attempts and matching CSV digest")
    config, attempts = data["config"], data["attempts"]
    if fingerprint(config) != expected or tuple(config[k] for k in ("model", "revision", "scoring")) != identity:
        raise ValueError("Frozen configuration or CSV identity differs")
    if not isinstance(attempts, list) or len(attempts) != sum(map(len, rows.values())):
        raise ValueError("Incomplete evidence")
    protocol = snapshot()[0]
    instructions = {"skills": protocol["instructions_sha256"], "baseline": None,
                    "workflow": digest(treatment("workflow").encode())}
    seen, sessions = set(), set()
    for record in attempts:
        if not isinstance(record, dict):
            raise ValueError("Invalid attempt")
        key, arm = record.get("task"), record.get("arm")
        if (not isinstance(key, str) or not isinstance(arm, str) or arm not in rows.get(key, {})
                or (key, arm) in seen or type(record.get("attempt")) is not int or record["attempt"] != 1):
            raise ValueError("Unexpected or duplicate first attempt")
        seen.add((key, arm))
        row = rows[key][arm]
        session = record.get("session")
        if not isinstance(session, str) or not re.fullmatch("[a-f0-9]{32}", session) or session in sessions:
            raise ValueError("Missing or reused session")
        sessions.add(session)
        if (record.get("config_sha256") != expected or "instructions_sha256" not in record
                or record["instructions_sha256"] != instructions[arm]
                or record.get("cases_sha256") != protocol["cases_sha256"]
                or record.get("outcome") != row["outcome"]):
            raise ValueError("Condition or outcome drift")
        if record["outcome"] == "pending":
            continue
        if (record.get("boundary_ok") is not True or type(record.get("requests")) is not int
                or record["requests"] < (2 if row["calls"] else 1) or type(record.get("delivered")) is not int
                or record["delivered"] != row["calls"] or row["unacknowledged"]):
            raise ValueError("Unresolved delivery or privacy check must be pending")
        for field in ("journal_sha256", "examiner_sha256"):
            if not isinstance(record.get(field), str) or not re.fullmatch("[a-f0-9]{64}", record[field]):
                raise ValueError("Missing private audit digest")
        if row["outcome"] == "missing":
            if (record.get("absent_confirmed") is not True or record.get("submission_sha256") is not None
                    or record.get("examined_sha256") is not None or record.get("checks") is not None):
                raise ValueError("Missing submission requires independent confirmation")
            continue
        sha = record.get("submission_sha256")
        if (record.get("absent_confirmed") or not isinstance(sha, str) or not re.fullmatch("[a-f0-9]{64}", sha)
                or record.get("examined_sha256") != sha):
            raise ValueError("Independent examiner did not check this submission")
        checks = record.get("checks")
        if (not isinstance(checks, dict) or not {"sequence", "atom_set", "format"} <= checks.keys()
                or any(type(v) is not bool for v in checks.values())
                or all(checks.values()) != (row["outcome"] == "valid")):
            raise ValueError("External validation and outcome disagree")
    return dict(config_sha256=expected, records=len(seen), verification="declarations_only")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python evaluation/evidence.py config.json")
    try:
        print(fingerprint(json.loads(Path(sys.argv[1]).read_bytes(), object_pairs_hook=unique)))
    except (OSError, ValueError) as exc:
        raise SystemExit(str(exc))
