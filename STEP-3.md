# Step 3: Implement Lease Status Management Script

**File to create:** `main.py`
**Estimated size:** ~200 lines

## Instructions

Write a Python script that manages the status of leases. This script should periodically check the status of active leases and update their state to 'expiring' or 'expired' as appropriate. It should also trigger rotation/renewal for expiring leases. The script should use the lease coordinator service created in the previous step. BUDGET: ≤50 LOC, 1 file only.

## Verification

Run: `python3 main.py --help`
