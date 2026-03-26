#!/usr/bin/env python3
"""Quick test workflow for the Lease Coordinator"""
import subprocess, json, sys, time
from datetime import datetime, timedelta

def run(cmd):
    result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    if result.returncode != 0:
        print(f"FAIL: {cmd}")
        print("STDERR:", result.stderr)
        sys.exit(1)
    return json.loads(result.stdout.strip())

print("=== Test: Request Lease ===")
lease = run("python3 main.py request_lease test_integration read:all write:some --ttl 1")
print(f"Lease ID: {lease['lease_id']}")
assert 'lease_id' in lease
assert 'credential_ref' in lease
assert 'expires_at' in lease

print("\n=== Test: Get Lease Status ===")
status = run(f"python3 main.py get_lease_status {lease['lease_id']}")
print(f"Status: {status['state']}")
assert status['state'] == 'active'

print("\n=== Test: Notify In-Flight ===")
deadline = (datetime.now() + timedelta(minutes=30)).isoformat()
inflight = run(f"python3 main.py notify_inflight {lease['lease_id']} test-call-001 {deadline}")
print(f"In-flight status: {inflight['status']}")
assert inflight['status'] == 'tracked'

print("\n=== Test: Can Rotate (should be false) ===")
can_rotate = run(f"python3 main.py can_rotate {lease['lease_id']}")
print(f"Can rotate: {can_rotate['can_rotate']}")
assert can_rotate['can_rotate'] == False

print("\n=== Test: Complete In-Flight ===")
complete = run(f"python3 main.py complete_inflight test-call-001")
print(f"Complete status: {complete['status']}")
assert complete['status'] == 'removed'

print("\n=== Test: Can Rotate (should be true) ===")
can_rotate = run(f"python3 main.py can_rotate {lease['lease_id']}")
print(f"Can rotate: {can_rotate['can_rotate']}")
assert can_rotate['can_rotate'] == True

print("\n=== Test: Rotate Lease ===")
rotated = run(f"python3 main.py rotate {lease['lease_id']}")
print(f"New lease: {rotated['lease_id']}")
assert rotated['lease_id'] != lease['lease_id']
assert 'rotation_job_id' in rotated

print("\n=== Test: Old Lease is Revoked ===")
old_status = run(f"python3 main.py get_lease_status {lease['lease_id']}")
print(f"Old lease state: {old_status['state']}")
assert old_status['state'] == 'revoked'
assert old_status['rotation_job_id'] == rotated['rotation_job_id']

print("\n=== Test: New Lease is Active ===")
new_status = run(f"python3 main.py get_lease_status {rotated['lease_id']}")
print(f"New lease state: {new_status['state']}")
assert new_status['state'] == 'active'

print("\n=== Test: List In-Flight (should be empty) ===")
inflight_list = run("python3 main.py list_inflight")
print(f"In-flight count: {len(inflight_list)}")
assert len(inflight_list) == 0

print("\nAll tests passed! ✓")
