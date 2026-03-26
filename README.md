# Agent Credential Lease Coordinator
Manages expiring credential leases with safe rotation and in-flight tracking.

## Installation
Python 3.10+, no deps. Run `python3 main.py --help`.

## Usage
`request_lease <id> <scopes...> [--ttl HOURS]` → `{lease_id, credential_ref, expires_at}`
`get_lease_status <lease_id>` → `{state (active|expiring|expired|revoked), expires_at, rotation_job_id}`
`notify_inflight <lease_id> <corr_id> <deadline_iso>` – track in-flight call
`complete_inflight <corr_id>` – complete
`can_rotate <lease_id>` → `{can_rotate:bool}`
`rotate <lease_id> [--ttl HOURS]` – safe rotation (fails if in-flight)
`list_inflight [--lease_id]` – list calls

## Example
```bash
lease=$(python3 main.py request_lease slack_api chat:write)
lease_id=$(echo $lease | jq -r .lease_id)
python3 main.py notify_inflight $lease_id call1 "2100-01-01T00:00:00"
# ... use ...
python3 main.py complete_inflight call1
```

## Storage
~/.lease_coordinator.json (override $LEASE_COORDINATOR_CACHE)
