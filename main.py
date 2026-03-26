#!/usr/bin/env python3
"""Agent Credential Lease & Rotation Coordinator
Manages expiring credential leases for agent-tool integrations and triggers
safe rotation/renewal before expiry, with awareness of in-flight tool calls.
"""
import argparse, json, sys, uuid, time, os
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional, Dict, List

C = Path(os.getenv('LEASE_COORDINATOR_CACHE', Path.home() / ".lease_coordinator.json"))

# State constants
STATE_ACTIVE = "active"
STATE_EXPIRING = "expiring"
STATE_EXPIRED = "expired"
STATE_REVOKED = "revoked"

# Warning threshold: 20% of TTL remains → expiring
WARNING_THRESHOLD = 0.2


def _now():
    return datetime.now()


def _load():
    if C.exists():
        try:
            return json.loads(C.read_text())
        except:
            pass
    return {"leases": {}, "inflight": {}, "rotation_jobs": {}}


def _save(data):
    C.write_text(json.dumps(data, indent=2))


def request_lease(tool_integration_id: str, requested_scopes: List[str], ttl_hours: int = 24) -> Dict:
    """Request a new credential lease."""
    data = _load()
    lease_id = str(uuid.uuid4())
    credential_ref = f"creds/{tool_integration_id}/{uuid.uuid4().hex[:16]}"
    expires_at = (_now() + timedelta(hours=ttl_hours)).isoformat()

    data["leases"][lease_id] = {
        "integration_id": tool_integration_id,
        "scopes": requested_scopes,
        "credential_ref": credential_ref,
        "expires_at": expires_at,
        "ttl_hours": ttl_hours,
        "state": STATE_ACTIVE,
        "created_at": _now().isoformat(),
        "revoked": False,
        "rotation_job_id": None
    }
    _save(data)
    return {
        "lease_id": lease_id,
        "credential_ref": credential_ref,
        "expires_at": expires_at
    }


def get_lease_status(lease_id: str) -> Optional[Dict]:
    """Get the current status of a lease."""
    data = _load()
    lease = data.get("leases", {}).get(lease_id)
    if not lease:
        return None

    # Calculate state based on expiry
    expires = datetime.fromisoformat(lease["expires_at"].replace('Z', '+00:00'))
    now = _now()

    if lease.get("revoked"):
        state = STATE_REVOKED
    elif expires <= now:
        state = STATE_EXPIRED
    else:
        remaining = expires - now
        total_seconds = lease["ttl_hours"] * 3600
        if remaining.total_seconds() / total_seconds <= WARNING_THRESHOLD:
            state = STATE_EXPIRING
        else:
            state = STATE_ACTIVE

    return {
        "state": state,
        "expires_at": lease["expires_at"],
        "rotation_job_id": lease.get("rotation_job_id")
    }


def notify_inflight(lease_id: str, correlation_id: str, deadline_at: str) -> Dict:
    """Notify coordinator that an in-flight tool call is using this lease."""
    data = _load()
    if lease_id not in data.get("leases", {}):
        return {"status": "error", "message": "Lease not found"}

    deadline = datetime.fromisoformat(deadline_at.replace('Z', '+00:00'))
    if deadline <= _now():
        return {"status": "already_complete", "message": "Deadline already passed"}

    # Track the in-flight call
    data.setdefault("inflight", {})[correlation_id] = {
        "lease_id": lease_id,
        "deadline": deadline_at,
        "started_at": _now().isoformat()
    }
    _save(data)
    return {"status": "tracked", "correlation_id": correlation_id}


def complete_inflight(correlation_id: str) -> Dict:
    """Mark an in-flight call as complete (removes tracking)."""
    data = _load()
    if correlation_id in data.get("inflight", {}):
        del data["inflight"][correlation_id]
        _save(data)
        return {"status": "removed"}
    return {"status": "not_found"}


def get_active_inflight(lease_id: Optional[str] = None) -> List[Dict]:
    """Get list of in-flight calls, optionally filtered by lease_id."""
    data = _load()
    inflight_list = []
    for cid, info in data.get("inflight", {}).items():
        if lease_id and info["lease_id"] != lease_id:
            continue
        inflight_list.append({
            "correlation_id": cid,
            "lease_id": info["lease_id"],
            "deadline": info["deadline"],
            "started_at": info["started_at"]
        })
    return inflight_list


def can_rotate_lease(lease_id: str) -> bool:
    """Check if a lease can be safely rotated (no in-flight calls)."""
    inflight = get_active_inflight(lease_id)
    return len(inflight) == 0


def rotate_lease(lease_id: str, new_ttl_hours: Optional[int] = None) -> Optional[Dict]:
    """Perform rotation of a lease (creates new lease and revokes old)."""
    if not can_rotate_lease(lease_id):
        return None

    data = _load()
    old_lease = data["leases"].get(lease_id)
    if not old_lease:
        return None

    if old_lease.get("revoked"):
        return None

    # Create new lease
    new_lease_id = str(uuid.uuid4())
    ttl = new_ttl_hours or old_lease["ttl_hours"]
    new_expires = (_now() + timedelta(hours=ttl)).isoformat()
    new_credential_ref = f"creds/{old_lease['integration_id']}/{uuid.uuid4().hex[:16]}"

    # Revoke old lease
    old_lease["revoked"] = True
    old_lease["state"] = STATE_REVOKED

    # Record rotation job ID
    rotation_job_id = str(uuid.uuid4())
    old_lease["rotation_job_id"] = rotation_job_id

    # Add new lease
    data["leases"][new_lease_id] = {
        "integration_id": old_lease["integration_id"],
        "scopes": old_lease["scopes"],
        "credential_ref": new_credential_ref,
        "expires_at": new_expires,
        "ttl_hours": ttl,
        "state": STATE_ACTIVE,
        "created_at": _now().isoformat(),
        "revoked": False,
        "rotation_job_id": rotation_job_id,
        "replaced_lease_id": lease_id
    }

    data.setdefault("rotation_jobs", {})[rotation_job_id] = {
        "original_lease_id": lease_id,
        "new_lease_id": new_lease_id,
        "rotated_at": _now().isoformat()
    }

    _save(data)

    return {
        "lease_id": new_lease_id,
        "credential_ref": new_credential_ref,
        "expires_at": new_expires,
        "rotation_job_id": rotation_job_id
    }


def main():
    p = argparse.ArgumentParser(description="Agent Credential Lease & Rotation Coordinator")
    s = p.add_subparsers(dest="command", required=True)

    # request_lease
    r = s.add_parser("request_lease", help="Request a new lease")
    r.add_argument("integration_id", help="Tool/integration identifier")
    r.add_argument("scopes", nargs="+", help="Permission scopes")
    r.add_argument("--ttl", type=int, default=24, help="TTL in hours (default: 24)")

    # get_lease_status
    g = s.add_parser("get_lease_status", help="Get lease status")
    g.add_argument("lease_id", help="Lease identifier")

    # notify_inflight
    n = s.add_parser("notify_inflight", help="Notify in-flight tool call")
    n.add_argument("lease_id", help="Lease being used")
    n.add_argument("correlation_id", help="In-flight call ID")
    n.add_argument("deadline", help="Completion deadline (ISO timestamp)")

    # complete_inflight
    ci = s.add_parser("complete_inflight", help="Complete in-flight call")
    ci.add_argument("correlation_id", help="In-flight call ID to complete")

    # list_inflight
    li = s.add_parser("list_inflight", help="List in-flight calls")
    li.add_argument("--lease-id", help="Filter by lease ID")

    # can_rotate
    cr = s.add_parser("can_rotate", help="Check if lease can be rotated")
    cr.add_argument("lease_id", help="Lease to check")

    # rotate
    ro = s.add_parser("rotate", help="Safely rotate a lease")
    ro.add_argument("lease_id", help="Lease to rotate")
    ro.add_argument("--ttl", type=int, help="New TTL in hours (default: original)")

    args = p.parse_args()

    try:
        if args.command == "request_lease":
            result = request_lease(args.integration_id, args.scopes, args.ttl)
        elif args.command == "get_lease_status":
            result = get_lease_status(args.lease_id)
            if result is None:
                print(f"Error: Lease {args.lease_id} not found", file=sys.stderr)
                sys.exit(1)
        elif args.command == "notify_inflight":
            result = notify_inflight(args.lease_id, args.correlation_id, args.deadline)
        elif args.command == "complete_inflight":
            result = complete_inflight(args.correlation_id)
        elif args.command == "list_inflight":
            result = get_active_inflight(lease_id=args.lease_id)
        elif args.command == "can_rotate":
            result = {"can_rotate": can_rotate_lease(args.lease_id)}
        elif args.command == "rotate":
            result = rotate_lease(args.lease_id, args.ttl)
            if result is None:
                print(f"Error: Cannot rotate lease {args.lease_id} (in-flight calls or invalid)", file=sys.stderr)
                sys.exit(1)
        else:
            p.error(f"Unknown command: {args.command}")

        print(json.dumps(result, indent=2))
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
