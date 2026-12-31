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
                assert walking.json()["source"] == "offline" and walking.json()["routes"] == []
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
    assert client.get("/demo/compare", params=params).json()["routes"] == []
    params["online"] = True
    for source in ("online", "cached"):
        data = client.get("/demo/compare", params=params).json()
        assert data["source"] == source and not data["synthetic"]
        assert data["routes"][0]["risk_score"] is None
    params["mode"] = "walking"
    busy = client.get("/demo/compare", params=params).json()
    assert busy["source"] == "busy" and busy["routes"] == []
    get.assert_called_once()
    monkeypatch.setattr(public_routes, "_next_call", 0)
    get.side_effect = public_routes.requests.Timeout()
    result = client.get("/demo/compare", params=params).json()
    assert result["source"] == "unavailable" and result["routes"] == []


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
        {"distance": 4800, "geometry": {"coordinates": [[72.83,18.92],[72.84,18.94],[72.82,18.95]]}}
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
    assert saved["source"] == "saved" and saved["routes"][1]["eta_sec"] == 450.7


def test_unsupported_modes_never_route_or_fall_back(monkeypatch):
    from unittest.mock import Mock
    provider = Mock(side_effect=AssertionError("Unsupported mode reached OSRM"))
    monkeypatch.setattr("api.demo.road_routes", provider)
    params = dict(origin="Bandra West, Mumbai", destination="Juhu Beach, Mumbai", online=True)
    for mode in ("transit", "bus", "train", "two_wheeler", "motorcycle", "best", "unknown"):
        data = client.get("/demo/compare", params={**params, "mode": mode}).json()
        assert data["source"] == "unsupported" and not data["synthetic"]
        assert data["routes"] == []
        body = dict(origin=[19.0596,72.8295], destination=[19.0988,72.8264], mode=mode, consent=True)
        assert client.post("/demo/route", json=body).status_code == 422
    provider.assert_not_called()
    assert client.get("/demo/compare", params=params).json()["source"] == "saved"


def test_static_rail_pairs_and_boundaries(monkeypatch):
    from api import rail
    from src.utils import haversine
    from unittest.mock import Mock
    calls = Mock(side_effect=AssertionError("Rail examples must not use road routing at runtime"))
    monkeypatch.setattr("api.demo.road_routes", calls)
    places = client.get("/demo/places").json()
    for origin in rail.LINKS:
        for destination in rail.LINKS:
            params = dict(origin=origin, destination=destination)
            response = client.get("/demo/rail", params=params)
            if origin == destination:
                assert response.status_code == 404
                continue
            data = response.json()
            assert data["source"] == "western_static"
            assert data["risk_score"] is data["eta_sec"] is None
            first, train, last = data["legs"]
            assert [first["mode"], train["mode"], last["mode"]] == ["walk","rail","walk"]
            assert train["duration"] is None and first["duration"] > 0 and last["duration"] > 0
            assert haversine(*places[origin], *first["vertices"][0]) < 65
            assert haversine(*places[destination], *last["vertices"][-1]) < 65
            assert haversine(*first["vertices"][-1], *train["vertices"][0]) < 120
            assert haversine(*last["vertices"][0], *train["vertices"][-1]) < 120
            assert len(train["vertices"]) > len(train["stations"]) >= 4
            assert data["shape"].startswith("WR_WESTERN_")
    assert client.get("/demo/rail", params=dict(origin="BKC, Mumbai",destination="Juhu Beach, Mumbai")).status_code == 404
    calls.assert_not_called()


def test_rail_uses_directional_track_vertices():
    def segment(a,b):
        return client.get("/demo/rail", params=dict(origin=a+", Mumbai",destination=b+", Mumbai")).json()["legs"][1]
    north = segment("Bandra West","Juhu Beach")
    assert north["stations"] == ["Bandra","Khar Road","Santacruz","Vile Parle"]
    assert north["meters"] == 5109
    south = segment("Juhu Beach","Bandra West")
    assert south["stations"] == north["stations"][::-1]
    assert south["vertices"] != north["vertices"][::-1]
    assert segment("Dadar TT Circle","Bandra West")["stations"] == [
        "Dadar","Matunga Road","Mahim Junction","Bandra"
    ]


def test_synthetic_counts_separate_and_unknown():
    route = client.get("/demo/compare", params=dict(origin="Bandra West, Mumbai",
                       destination="Juhu Beach, Mumbai")).json()["routes"][0]
    assert route["risk_score"] is None and "expected_count" not in route
    data = client.post("/demo/synthetic-counts", json={"vertices": route["vertices"]}).json()
    assert data["synthetic"] and data["risk_score"] is None and "not real crash risk" in data["label"]
    assert len({r["cell"] for r in data["cells"]}) == len(data["cells"])
    counts = [r["expected_count"] for r in data["cells"]]
    assert None in counts and any(n is not None and n > 0 for n in counts)
    outside = client.post("/demo/synthetic-counts", json={"vertices":[[18.90,72.82],[18.91,72.83]]})
    assert all(r["expected_count"] is None for r in outside.json()["cells"])
    assert client.post("/demo/synthetic-counts",json={"vertices":[]}).status_code == 422


def test_distinct_presets_and_simulation_layer():
    from api.demo import ROADS
    from api.public_routes import distinct_roads
    for key, routes in ROADS.items():
        assert len(distinct_roads(routes)) == len(routes) == 3
        origin, destination = key.split("|")
        items = client.get("/demo/compare", params=dict(origin=origin, destination=destination)).json()["routes"]
        assert [r["name"] for r in items] == ["A", "B", "C"]
        assert [r["distance_m"] for r in items] == sorted(r["meters"] for r in routes)
        assert all(r["eta_sec"] > 0 and r["risk_score"] is None for r in items)
    layer = client.get("/demo/practice-accidents").json()
    assert layer["synthetic"] and len(layer["events"]) == 1500
    assert len({e["id"] for e in layer["events"] if e["synthetic"]}) == 1500
    assert len(client.get("/demo/reports").json()["reports"]) == 53


def test_near_identical_routes_are_not_alternatives():
    from api.public_routes import distinct_roads
    direct = dict(meters=2100, vertices=[[19, 72.8], [19, 72.82]])
    near = dict(meters=2110, vertices=[[19, 72.8], [19.0001, 72.81], [19, 72.82]])
    other = dict(meters=2800, vertices=[[19, 72.8], [19.008, 72.81], [19, 72.82]])
    assert distinct_roads([near, other, direct, direct]) == [direct, other]
    assert distinct_roads([]) == []


def test_bounded_car_waypoints_and_cache(monkeypatch):
    from api import public_routes as router
    from unittest.mock import Mock
    clock = [100.]
    monkeypatch.setattr(router, "monotonic", lambda: clock[0])
    monkeypatch.setattr(router, "sleep", lambda delay: clock.__setitem__(0, clock[0]+delay))
    monkeypatch.setattr(router, "_cache", {})
    monkeypatch.setattr(router, "_next_call", 0)
    start, end = (19., 72.80), (19., 72.90)
    examples = {"roads": [{"vertices": [[19.012, 72.85]]}, {"vertices": [[18.988, 72.85]]}]}
    times = []
    def fetch(url, **kwargs):
        times.append(clock[0])
        coords = [list(map(float, pair.split(","))) for pair in url.split("/")[-1].split(";")]
        response = Mock(status_code=200)
        response.json.return_value = {"routes":[dict(distance=10000+len(times)*100, duration=900,
            geometry={"coordinates":coords}, legs=[{}]*(len(coords)-1))]}
        return response
    monkeypatch.setattr(router.requests, "get", fetch)
    result, source = router.road_routes(start, end, "driving", examples)
    assert source == "online" and len(result) == 3
    assert router.road_routes(start, end, "driving", examples) == (result, "cached")
    assert len(times)==3 and all(b-a >= 1.19 for a,b in zip(times,times[1:]))
    clock[0] += 2
    assert len(router.road_routes(start, end, "walking", examples)[0]) == 1
    assert len(times)==4


def test_optional_failure_preserves_direct_and_respects_backoff(monkeypatch):
    from api import public_routes as router
    from unittest.mock import Mock
    monkeypatch.setattr(router, "_cache", {})
    monkeypatch.setattr(router, "_next_call", 0)
    monkeypatch.setattr(router, "sleep", lambda _: None)
    start, end = (19.,72.8), (19.,72.9)
    via = [19.012,72.85]
    direct = Mock(status_code=200)
    direct.json.return_value = {"routes":[{"distance":11000,"geometry":{"coordinates":[start[::-1],end[::-1]]}}]}
    get = Mock(side_effect=[direct,Mock(status_code=429)])
    monkeypatch.setattr(router.requests,"get",get)
    routes, source = router.road_routes(start,end,"driving",{"roads":[{"vertices":[via]}]})
    assert len(routes)==1 and source=="online" and get.call_count==2
    assert router.road_routes(end,start,"driving")==([], "busy")
    assert not router._sensible(dict(meters=16000,vertices=[start,via,end]),routes[0],via)
    assert not router._sensible(dict(meters=12000,vertices=[start,via,start,end]),routes[0],via)
