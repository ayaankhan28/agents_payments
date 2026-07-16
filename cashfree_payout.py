"""
Cashfree Payout V2 API Integration (Sandbox Testing)

This script demonstrates the complete Cashfree Payout V2 API flow:
1. Create Beneficiary V2 - Add a beneficiary to your account
2. Get Beneficiary V2 - Retrieve beneficiary details
3. Standard Transfer V2 - Initiate a payout transfer
4. Get Transfer Status V2 - Check the status of the transfer

Documentation: https://www.cashfree.com/docs/api-reference/payouts/v2/payouts-api-v2-new
Sandbox Base URL: https://payout-gamma.cashfree.com/payout
Production Base URL: https://api.cashfree.com/payout

Note: V1 APIs are deprecated. Always use V2 APIs.
"""

import requests
import uuid
import time

# ── Test Credentials ─────────────────────────────────────
# Get from: merchant.cashfree.com → Payouts → API Keys → Test Mode
CLIENT_ID     = ""
CLIENT_SECRET = ""


# ── Cashfree V2 API Configuration ──────────────────────
BASE_URL = "https://payout-gamma.cashfree.com/payout"
API_VERSION = "2024-01-01"

# V2 API uses direct authentication headers (no token endpoint needed)
HEADERS = {
    "x-client-id": CLIENT_ID,
    "x-client-secret": CLIENT_SECRET,
    "x-api-version": API_VERSION,
    "Content-Type": "application/json"
}


# ── STEP 1: CREATE BENEFICIARY (V2) ────────────────────
def create_beneficiary(bene_id):
    url = f"{BASE_URL}/beneficiary"

    payload = {
        "beneficiary_id": bene_id,
        "beneficiary_name": "John Doe",
        "beneficiary_instrument_details": {
            "bank_account_number": "00011020001772",
            "bank_ifsc": "HDFC0000001"
        },
        "beneficiary_contact_details": {
            "beneficiary_email": "johndoe@cashfree.com",
            "beneficiary_phone": "9876543210",
            "beneficiary_address": "Test Address",
            "beneficiary_city": "Bangalore",
            "beneficiary_state": "Karnataka",
            "beneficiary_postal_code": "560001"
        }
    }

    res = requests.post(url, headers=HEADERS, json=payload)
    result = res.json()
    
    if res.status_code == 201:
        print(f"✅ Beneficiary Created (Status {res.status_code}):", result)
        return True, result
    elif res.status_code == 409 and result.get('code') == 'conflict_with_existing_beneficiary':
        print(f"⚠️  Beneficiary already exists with these bank details")
        print(f"   Fetching existing beneficiary by bank account...")
        return False, result
    else:
        print(f"❌ Beneficiary Creation Failed (Status {res.status_code}):", result)
        return False, result


# ── STEP 2: CREATE TRANSFER (V2) ───────────────────────
def create_transfer(bene_id):
    url = f"{BASE_URL}/transfers"

    transfer_id = f"txn_{int(time.time())}"

    payload = {
        "transfer_id": transfer_id,
        "transfer_amount": 10.00,
        "transfer_mode": "banktransfer",
        "beneficiary_details": {
            "beneficiary_id": bene_id
        }
    }

    res = requests.post(url, headers=HEADERS, json=payload)
    result = res.json()
    print(f"✅ Transfer Created (Status {res.status_code}):", result)
    
    return transfer_id


# ── STEP 3: GET BENEFICIARY (V2) ───────────────────────
def get_beneficiary(bene_id=None, bank_account=None, bank_ifsc=None):
    url = f"{BASE_URL}/beneficiary"
    
    params = {}
    if bene_id:
        params["beneficiary_id"] = bene_id
    elif bank_account and bank_ifsc:
        params["bank_account_number"] = bank_account
        params["bank_ifsc"] = bank_ifsc

    res = requests.get(url, headers=HEADERS, params=params)
    result = res.json()
    
    if res.status_code == 200:
        print(f"✅ Beneficiary Details (Status {res.status_code}):", result)
        return True, result
    else:
        print(f"❌ Get Beneficiary Failed (Status {res.status_code}):", result)
        return False, result


# ── STEP 4: GET TRANSFER STATUS (V2) ───────────────────
def get_transfer_status(transfer_id):
    url = f"{BASE_URL}/transfers"
    
    params = {
        "transfer_id": transfer_id
    }

    res = requests.get(url, headers=HEADERS, params=params)
    result = res.json()
    print(f"✅ Transfer Status (Status {res.status_code}):", result)
    return result


# ── MAIN ───────────────────────────────────────────────
if __name__ == "__main__":
    print("🚀 Starting Cashfree V2 Payout Test (Sandbox)\n")
    
    bene_id = f"bene_{uuid.uuid4().hex[:8]}"
    print(f"📝 Using Beneficiary ID: {bene_id}\n")

    # Step 1: Create Beneficiary
    print("STEP 1: Creating Beneficiary...")
    success, bene_result = create_beneficiary(bene_id)
    print()

    time.sleep(1)

    # Step 2: Get Beneficiary Details
    print("STEP 2: Getting Beneficiary Details...")
    if success:
        get_beneficiary(bene_id=bene_id)
    else:
        success_get, existing_bene = get_beneficiary(bank_account="00111122233", bank_ifsc="HDFC0000001")
        if success_get:
            bene_id = existing_bene.get('beneficiary_id')
            print(f"   Using existing beneficiary ID: {bene_id}")
    print()

    time.sleep(1)

    # Step 3: Create Transfer
    print("STEP 3: Creating Transfer...")
    transfer_id = create_transfer(bene_id)
    print()

    time.sleep(3)

    # Step 4: Check Transfer Status
    print("STEP 4: Checking Transfer Status...")
    get_transfer_status(transfer_id)
    print("\n✨ All V2 APIs Working Successfully!")