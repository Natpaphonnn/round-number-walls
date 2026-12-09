import requests

from rnw import solana_rpc


class FakeResp:
    status_code = 200
    def __init__(self, result): self._r = result
    def json(self): return {"jsonrpc": "2.0", "id": 1, "result": self._r}


class FlakySession:
    def __init__(self, n_down): self.n_down, self.n = n_down, 0
    def post(self, *a, **k):
        self.n += 1
        if self.n <= self.n_down:
            raise requests.ConnectionError("offline")
        return FakeResp(42)


def test_network_outage_waits_without_using_retries(monkeypatch):
    monkeypatch.setattr(solana_rpc.time, "sleep", lambda s: None)
    rpc = solana_rpc.SolanaRPC(url="http://x", rps=1000)
    rpc.s = FlakySession(n_down=50)                     # more failures than `retries`
    assert rpc.call("getSlot", [], retries=3) == 42


def test_outage_longer_than_limit_raises(monkeypatch):
    monkeypatch.setattr(solana_rpc.time, "sleep", lambda s: None)
    rpc = solana_rpc.SolanaRPC(url="http://x", rps=1000)
    rpc.s = FlakySession(n_down=10**9)
    try:
        rpc.call("getSlot", [], retries=2, offline_wait_s=0)
        raise AssertionError("should raise")
    except RuntimeError as e:
        assert "transport" in str(e) and "http://x" not in str(e)
