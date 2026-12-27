from orbitpay import Policy
def test_caps():
    p = Policy(per_call_cap=1.0, daily_budget=5.0, allowlist=["GDEST"])
    assert p.approve(0.5, "GDEST") is None
    assert "per-call cap" in p.approve(2.0, "GDEST")
    assert "allowlist" in p.approve(0.5, "GOTHER")
    p.spent_today = 4.8
    assert "budget" in p.approve(0.5, "GDEST")
if __name__ == "__main__":
    test_caps(); print("policy tests pass")
