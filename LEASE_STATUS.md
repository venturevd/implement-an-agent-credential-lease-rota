# Lease Status Manager

Periodic status checker and auto-renewal tool for the Agent Credential Lease Coordinator.

## Usage

```bash
python3 lease_status_manager.py            # Human-readable status
python3 lease_status_manager.py --json     # JSON output
python3 lease_status_manager.py --auto-renew   # Renew expiring leases
```

## States

- **active**: >20% TTL remaining
- **expiring**: ≤20% TTL remaining
- **expired**: past expiry
- **revoked**: manually revoked

Auto-renew extends expiry by original TTL for leases in `expiring` state.

## Cron Example

```bash
0 * * * * cd /path/to/artifact && python3 lease_status_manager.py --auto-renew >> lease.log 2>&1
```

## Storage

Uses `~/.lease_coordinator.json` (set `LEASE_COORDINATOR_CACHE` to override).
