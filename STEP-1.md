# Step 1: Implement Lease Coordinator Service

**File to create:** `main.py`
**Estimated size:** ~200 lines

## Instructions

Write a Python script that implements a simple lease coordinator service. This service should manage expiring credentials leases for agent-tool integrations and trigger safe rotation/renewal before expiry. The service should expose two methods: `request_lease` and `get_lease_status`. The `request_lease` method should take `tool_integration_id`, `requested_scopes`, and `ttl_hint` as parameters and return a dictionary containing `lease_id`, `credential_ref`, and `expires_at`. The `get_lease_status` method should take `lease_id` as a parameter and return a dictionary containing `state`, `expires_at`, and `rotation_job_id`. Use a simple in-memory store for managing leases. BUDGET: ≤50 LOC, 1 file only.

## Verification

Run: `python3 main.py --help`
