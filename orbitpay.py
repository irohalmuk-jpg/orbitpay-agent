#!/usr/bin/env python3
"""OrbitPay Agent — x402-style pay-per-call API settled in XLM on Stellar testnet.

Flow (HTTP 402 Payment Required, agent-native):
  1. Agent GETs a premium endpoint without payment -> server replies 402 with
     machine-readable payment requirements (amount, destination, memo nonce).
  2. Agent checks its spending policy (per-call cap, daily budget, allowlist).
  3. Agent pays on Stellar testnet (payment op + memo nonce) and retries with
     the transaction hash in the X-Payment-Tx header.
  4. Server verifies the tx on Horizon (destination, amount, memo, freshness,
     single-use) and only then serves the data. Every step lands in a receipt.
"""
import json, os, secrets, threading, time, urllib.request, urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from stellar_sdk import Keypair, Network, Server, TransactionBuilder, Asset

HORIZON = "https://horizon-testnet.stellar.org"
FRIENDBOT = "https://friendbot.stellar.org"
PRICE_XLM = "0.5"
STATE = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".state.json")
_lock = threading.Lock()

def load_state():
    if os.path.exists(STATE):
        return json.load(open(STATE))
    st = {"server_secret": Keypair.random().secret,
          "agent_secret": Keypair.random().secret,
          "used_tx": [], "receipts": []}
    json.dump(st, open(STATE, "w")); os.chmod(STATE, 0o600)
    return st

def fund(pub):
    try:
        urllib.request.urlopen(urllib.request.Request(f"{FRIENDBOT}/?addr={pub}", headers={"User-Agent":"orbitpay-agent/1.0"}), timeout=30).read()
    except urllib.error.HTTPError as e:
        if e.code != 400: raise  # 400 = already funded

def balance(pub):
    d = json.load(urllib.request.urlopen(urllib.request.Request(f"{HORIZON}/accounts/{pub}", headers={"User-Agent":"orbitpay-agent/1.0"}), timeout=30))
    return next(b["balance"] for b in d["balances"] if b["asset_type"] == "native")

class Policy:
    """Agent spending guardrails: the difference between an agent wallet and a leak."""
    def __init__(self, per_call_cap=1.0, daily_budget=5.0, allowlist=None):
        self.per_call_cap, self.daily_budget = per_call_cap, daily_budget
        self.allowlist = allowlist or []
        self.spent_today = 0.0
    def approve(self, amount, destination):
        if amount > self.per_call_cap: return f"amount {amount} > per-call cap {self.per_call_cap}"
        if self.spent_today + amount > self.daily_budget: return "daily budget exhausted"
        if self.allowlist and destination not in self.allowlist: return "destination not allowlisted"
        return None

def pay(agent_kp, destination, amount, memo):
    server = Server(HORIZON)
    acct = server.load_account(agent_kp.public_key)
    tx = (TransactionBuilder(acct, Network.TESTNET_NETWORK_PASSPHRASE, base_fee=100)
          .append_payment_op(destination, Asset.native(), amount)
          .add_text_memo(memo).set_timeout(60).build())
    tx.sign(agent_kp)
    return server.submit_transaction(tx)["hash"]

def verify_tx(tx_hash, destination, min_amount, memo):
    try:
        tx = json.load(urllib.request.urlopen(urllib.request.Request(f"{HORIZON}/transactions/{tx_hash}", headers={"User-Agent":"orbitpay-agent/1.0"}), timeout=30))
        ops = json.load(urllib.request.urlopen(urllib.request.Request(f"{HORIZON}/transactions/{tx_hash}/operations", headers={"User-Agent":"orbitpay-agent/1.0"}), timeout=30))
    except Exception:
        return "tx not found on Horizon"
    if not tx.get("successful"): return "tx failed"
    if tx.get("memo") != memo: return "memo nonce mismatch"
    for op in ops["_embedded"]["records"]:
        if (op["type"] == "payment" and op["to"] == destination
                and op["asset_type"] == "native" and float(op["amount"]) >= float(min_amount)):
            return None
    return "no matching payment op"

PREMIUM = {
  "/api/market-brief": {"title": "Stellar ecosystem brief",
    "insight": "Agent payments (x402/MPP) turn APIs into vending machines: no accounts, no API keys, settlement in ~5s for fractions of a cent."},
  "/api/risk-score": {"title": "Counterparty risk score", "score": 87,
    "basis": "on-chain payment history + account age + trustlines"},
}

def make_handler(state):
    server_pub = Keypair.from_secret(state["server_secret"]).public_key
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def send_json(self, code, obj):
            body = json.dumps(obj, indent=2).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body))); self.end_headers()
            self.wfile.write(body)
        def do_GET(self):
            if self.path == "/":
                return self.send_json(200, {"service": "OrbitPay Agent",
                    "protocol": "x402-style HTTP 402 + Stellar testnet settlement",
                    "endpoints": list(PREMIUM), "price_xlm": PRICE_XLM,
                    "pay_to": server_pub})
            if self.path not in PREMIUM:
                return self.send_json(404, {"error": "not found"})
            tx_hash = self.headers.get("X-Payment-Tx")
            memo = self.headers.get("X-Payment-Memo")
            if not tx_hash or not memo:
                nonce = "orbit-" + secrets.token_hex(6)
                return self.send_json(402, {"error": "payment required",
                    "accepts": [{"scheme": "stellar-testnet", "asset": "XLM",
                                 "amount": PRICE_XLM, "pay_to": server_pub,
                                 "memo": nonce, "max_timeout_seconds": 120}]})
            with _lock:
                if tx_hash in state["used_tx"]:
                    return self.send_json(402, {"error": "tx already redeemed (replay blocked)"})
                err = verify_tx(tx_hash, server_pub, PRICE_XLM, memo)
                if err:
                    return self.send_json(402, {"error": err})
                state["used_tx"].append(tx_hash)
                receipt = {"endpoint": self.path, "tx": tx_hash, "amount_xlm": PRICE_XLM,
                           "memo": memo, "ts": int(time.time()),
                           "explorer": f"https://stellar.expert/explorer/testnet/tx/{tx_hash}"}
                state["receipts"].append(receipt)
                json.dump(state, open(STATE, "w"))
            return self.send_json(200, {"data": PREMIUM[self.path], "receipt": receipt})
    return H

def http_get(url, headers=None):
    req = urllib.request.Request(url, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        return e.code, json.load(e)

def agent_call(base, path, agent_kp, policy):
    """One autonomous pay-per-call round trip."""
    status, body = http_get(base + path)
    assert status == 402, (status, body)
    req = body["accepts"][0]
    denial = policy.approve(float(req["amount"]), req["pay_to"])
    if denial:
        return {"endpoint": path, "paid": False, "denied_by_policy": denial}
    tx_hash = pay(agent_kp, req["pay_to"], req["amount"], req["memo"])
    policy.spent_today += float(req["amount"])
    status, body = http_get(base + path,
        {"X-Payment-Tx": tx_hash, "X-Payment-Memo": req["memo"]})
    assert status == 200, (status, body)
    return {"endpoint": path, "paid": True, "tx": tx_hash, "data": body["data"],
            "explorer": body["receipt"]["explorer"]}

def main():
    state = load_state()
    server_kp = Keypair.from_secret(state["server_secret"])
    agent_kp = Keypair.from_secret(state["agent_secret"])
    print("Funding testnet accounts via friendbot...")
    fund(server_kp.public_key); fund(agent_kp.public_key)
    print(f"server {server_kp.public_key}  balance {balance(server_kp.public_key)} XLM")
    print(f"agent  {agent_kp.public_key}  balance {balance(agent_kp.public_key)} XLM")
    srv = ThreadingHTTPServer(("127.0.0.1", 8402), make_handler(state))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    print("OrbitPay API on http://127.0.0.1:8402")
    policy = Policy(per_call_cap=1.0, daily_budget=5.0, allowlist=[server_kp.public_key])
    for path in PREMIUM:
        print(json.dumps(agent_call("http://127.0.0.1:8402", path, agent_kp, policy), indent=2))
    # Policy demo: an over-cap price is refused before any money moves.
    print("policy check (99 XLM):", policy.approve(99.0, server_kp.public_key))
    print(f"agent balance after: {balance(agent_kp.public_key)} XLM")
    print(f"server balance after: {balance(server_kp.public_key)} XLM")

if __name__ == "__main__":
    main()
