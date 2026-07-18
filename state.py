import json
import threading
from datetime import datetime, timezone

import config

_lock = threading.Lock()


def _now():
    return datetime.now(timezone.utc).isoformat()


def _empty():
    return {"papers": {}}


def load():
    config.STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    if not config.STATE_FILE.exists():
        return _empty()
    with open(config.STATE_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def save(data):
    config.STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = config.STATE_FILE.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    tmp.replace(config.STATE_FILE)


def is_known(openalex_id):
    data = load()
    return openalex_id in data["papers"]


def all_known_ids():
    return set(load()["papers"].keys())


# statuses that permanently take a paper out of the candidate pool. "submit_failed"
# and "harvest_failed" are transient/technical errors, not "we don't want this
# paper" — leave those eligible for retry on the next nightly run.
_BLOCKING_STATUSES = {"pending_review", "review_ready", "done", "no_pdf"}


def blocking_ids():
    return {oid for oid, rec in load()["papers"].items() if rec.get("status") in _BLOCKING_STATUSES}


def add_pending(openalex_id, record):
    with _lock:
        data = load()
        record = dict(record)
        record["status"] = "pending_review"
        record["submitted_at"] = _now()
        data["papers"][openalex_id] = record
        save(data)


def mark_no_pdf(openalex_id, record):
    with _lock:
        data = load()
        record = dict(record)
        record["status"] = "no_pdf"
        record["skipped_at"] = _now()
        data["papers"][openalex_id] = record
        save(data)


def mark_submit_failed(openalex_id, record, error):
    with _lock:
        data = load()
        record = dict(record)
        record["status"] = "submit_failed"
        record["error"] = str(error)
        record["failed_at"] = _now()
        data["papers"][openalex_id] = record
        save(data)


def update_review_ready(openalex_id, review_text):
    with _lock:
        data = load()
        rec = data["papers"][openalex_id]
        rec["status"] = "review_ready"
        rec["review_text"] = review_text
        rec["review_ready_at"] = _now()
        save(data)


def mark_done(openalex_id, doc_link):
    with _lock:
        data = load()
        rec = data["papers"][openalex_id]
        rec["status"] = "done"
        rec["doc_link"] = doc_link
        rec["review_text"] = None  # no need to keep large text around once archived
        rec["done_at"] = _now()
        save(data)


def mark_harvest_failed(openalex_id, error):
    with _lock:
        data = load()
        rec = data["papers"][openalex_id]
        rec["status"] = "harvest_failed"
        rec["harvest_error"] = str(error)
        save(data)


def pending_records():
    data = load()
    return {k: v for k, v in data["papers"].items() if v["status"] == "pending_review"}


def review_ready_records():
    data = load()
    return {k: v for k, v in data["papers"].items() if v["status"] == "review_ready"}


def existing_shortnames():
    data = load()
    return {v["shortname"] for v in data["papers"].values() if "shortname" in v}
