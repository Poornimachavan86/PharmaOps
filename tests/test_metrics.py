def test_metrics(client):
    assert b"pharmaops_up 1" in client.get("/metrics").data
