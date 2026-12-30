from fastapi.testclient import TestClient
from api.demo import app

client = TestClient(app)


def test_home():
    page = client.get("/").text
    assert page == client.get("/index.html").text
    assert "maps.googleapis.com" not in page
    for asset in ("css/style.css", "js/map.js", "js/ui.js", "js/offline.js", "vendor/leaflet/leaflet.js", "vendor/leaflet/leaflet.css"):
        assert asset in page and client.get("/" + asset).status_code == 200
    assert "Synthetic routes" in client.get("/demo").text


def test_original_presets():
    places = list(client.get("/demo/places").json())
    assert len(places) == 8
    for a, b in zip(places[::2], places[1::2]):
        for origin, destination in ((a, b), (b, a)):
            result = client.get("/demo/compare", params=dict(origin=origin, destination=destination))
            assert not result.json()["synthetic"]
            if origin == a:
                assert len(result.json()["routes"][0]["vertices"]) > 50
                walking = client.get("/demo/compare", params=dict(origin=a, destination=b, mode="walking"))
                assert walking.json()["synthetic"]
            for route in result.json()["routes"]:
                assert route["risk_score"] is None and route["data_coverage"] == 0
    assert client.get("/demo/compare?origin=x&destination=y").status_code == 422


def test_fixtures():
    for trip, destination in [("bandra", "Andheri"), ("dadar", "Kurla")]:
        data = client.get("/demo/routes", params={"trip": trip}).json()
        assert data["synthetic"] and data["destination"] == destination
        a, b = data["routes"]
        assert a["vertices"] != b["vertices"]
        for route in (a, b):
            assert route["samples"] > route["cells"] > 1
            assert route["km"] > 0
            assert route["risk_score"] is None
            assert route["risk_level"] == "unknown"
            assert route["data_coverage"] == 0
    assert client.get("/demo/routes?trip=other").status_code == 422


def test_missing_lookup_and_public_routing(monkeypatch):
    from api import public_routes
    from unittest.mock import Mock
    assert client.get("/health").json()["risk_lookup_loaded"] is False
    get = Mock()
    get.return_value.json.return_value = {"routes": [
        {"distance": 7400, "geometry": {"coordinates": [[72.8295, 19.0596], [72.906, 19.1176]]}}
    ]}
    monkeypatch.setattr(public_routes.requests, "get", get)
    monkeypatch.setattr(public_routes, "_cache", {})
    monkeypatch.setattr(public_routes, "_next_call", 0)
    params = dict(origin="Bandra West, Mumbai", destination="Powai Hiranandani, Mumbai")
    assert client.get("/demo/compare", params=params).json()["synthetic"]
    params["online"] = True
    for source in ("online", "cached"):
        data = client.get("/demo/compare", params=params).json()
        assert data["source"] == source and not data["synthetic"]
        assert data["routes"][0]["risk_score"] is None
    params["mode"] = "walking"
    assert client.get("/demo/compare", params=params).json()["fallback"] == "busy"
    get.assert_called_once()
    monkeypatch.setattr(public_routes, "_next_call", 0)
    get.side_effect = public_routes.requests.Timeout()
    result = client.get("/demo/compare", params=params).json()
    assert result["synthetic"] and result["fallback"] == "unavailable"
    assert result["routes"][0]["risk_level"] == "unknown"


def test_reports_are_separate_from_scores():
    data = client.get("/demo/reports").json()
    assert data["doi"] == "10.17632/bc5sv6wnd9.7"
    reports = data["reports"]
    assert len(reports) == len({r["id"] for r in reports}) == 53
    assert sum(r["city"] == "Mumbai" for r in reports) == 50
    assert all(18.89 <= r["latitude"] <= 19.275 and 72.75 <= r["longitude"] <= 73.05
               and r["date"] and "risk_score" not in r for r in reports)


def test_explicit_bounded_search(monkeypatch):
    from api import place_search
    from unittest.mock import Mock
    get = Mock()
    get.return_value.json.return_value = {"features": [
        {"geometry": {"coordinates": [72.83, 18.92]}, "properties": {"name": "Gateway of India"}},
        {"geometry": {"coordinates": [73.9, 18.92]}, "properties": {"name": "Outside"}},
    ]}
    monkeypatch.setattr(place_search.requests, "get", get)
    monkeypatch.setattr(place_search, "_cache", {})
    monkeypatch.setattr(place_search, "_next_call", 0)
    for body in ({"query":"Gateway"}, {"query":"Gateway", "consent":False},
                 {"query":"19.05, 72.83", "consent":True}):
        assert client.post("/demo/search", json=body).status_code == 422
    get.assert_not_called()
    assert client.get("/demo/search").status_code == 405
    def lookup(name):
        return client.post("/demo/search", json={"query":name,"consent":True}).json()
    first = lookup("Gateway")
    assert first["provider"] == "Photon" and first["status"] == "online"
    assert len(first["results"]) == 1 and first["results"][0]["lat"] == 18.92
    assert lookup("gateway")["status"] == "cached"
    assert lookup("Marine Drive")["status"] == "busy"
    get.assert_called_once()
    monkeypatch.setattr(place_search, "_next_call", 0)
    get.side_effect = place_search.requests.Timeout()
    assert lookup("Marine Drive")["status"] == "unavailable"


def test_custom_coordinates_and_estimate(monkeypatch):
    from api import public_routes
    from unittest.mock import Mock
    get = Mock()
    get.return_value.json.return_value = {"routes": [
        {"distance": 4200, "duration": 735, "geometry": {"coordinates": [[72.83,18.92],[72.82,18.95]]}},
        {"distance": 4800, "geometry": {"coordinates": [[72.83,18.92],[72.82,18.95]]}}
    ]}
    monkeypatch.setattr(public_routes.requests,"get",get)
    monkeypatch.setattr(public_routes,"_cache",{})
    monkeypatch.setattr(public_routes,"_next_call",0)
    body = dict(origin=[18.92,72.83],destination=[18.95,72.82],mode="driving")
    assert client.post("/demo/route",json=body).status_code == 422
    body["consent"] = True
    for change in (dict(consent=False),dict(destination=[19,74]),dict(origin=body["destination"]),dict(mode="transit")):
        assert client.post("/demo/route",json={**body, **change}).status_code == 422
    get.assert_not_called()
    result = client.post("/demo/route",json=body).json()
    assert result["source"] == "online" and not result["synthetic"]
    a,b = result["routes"]
    assert a["eta_sec"] == 735 and a["distance_m"] == 4200 and a["risk_score"] is None
    assert b["eta_sec"] is None
    assert client.post("/demo/route",json=body).json()["source"] == "cached"
    monkeypatch.setattr(public_routes,"_next_call",0)
    get.side_effect = public_routes.requests.Timeout()
    body["mode"] = "walking"
    failure = client.post("/demo/route",json=body).json()
    assert failure["source"] == "unavailable" and failure["routes"] == []


def test_snapshot_and_fixture_labels():
    params = dict(origin="Bandra West, Mumbai", destination="Juhu Beach, Mumbai")
    saved = client.get("/demo/compare",params=params).json()
    assert saved["source"] == "saved" and saved["routes"][0]["eta_sec"] == 450.7
    params["mode"] = "transit"
    preview = client.get("/demo/compare",params=params).json()
    assert preview["source"] == "synthetic"
    assert all(r["eta_sec"] is None for r in preview["routes"])
