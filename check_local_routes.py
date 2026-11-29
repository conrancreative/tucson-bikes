"""Read-only integration checks against the running localhost routing preview.

Public destination pairs only. Does not alter sources or private commute cases.
"""

import json
from pathlib import Path

import requests

PAIRS = [
    ("hop-shop-cafe-passe", [-110.9135474,32.2658946], [-110.9656672,32.2266999]),
    ("passe-hop-shop", [-110.9656672,32.2266999], [-110.9135474,32.2658946]),
    ("library-campus", [-110.9717,32.2232], [-110.9508,32.2331]),
    ("mercado-mountain", [-110.9852,32.2198], [-110.9522,32.2541]),
]


def main():
    results = {}
    for name, start, finish in PAIRS:
        response = requests.post("http://localhost:8000/api/plan-route", json={"start":start,"finish":finish}, timeout=60)
        data = response.json()
        assert response.status_code == 200, (name, data)
        assert 1 <= len(data['routes']) <= 3
        ranks=[(r['ranking_cost']['ordinary_distance_meters'],r['ranking_cost']['stress_preference_seconds']) for r in data['routes']]
        assert ranks==sorted(ranks)
        assert len({tuple(r['edge_ids']) for r in data['routes']})==len(data['routes'])
        for route in data["routes"]:
            features = route["geojson"]["features"]
            assert len(features) == len(route["edge_ids"])
            for a,b in zip(features,features[1:]):
                assert a["geometry"]["coordinates"][-1] == b["geometry"]["coordinates"][0], name
            assert abs(route["riding_minutes"]-route["distance_meters"]/1609.344/9*60) < .051
            rows=route["calculations"]
            assert abs(sum(row["ranked_ordinary_meters"] for row in rows)-route["ranking_cost"]["ordinary_distance_meters"]) < 1e-6
            assert abs(sum(row["segment_preference_seconds"]+row["crossing_penalty_seconds"] for row in rows)-route["ranking_cost"]["stress_preference_seconds"]) < 1e-6
            assert abs(sum(row["ordinary_meters"]-row["ranked_ordinary_meters"] for row in rows)-route["endpoint_access"]["total_meters"]) < 1e-6
            assert route["stress"]["level"] in ("low","moderate","high")
            breakdown=route['score_breakdown']
            assert abs(breakdown['segment_minutes']+breakdown['crossing_minutes']-breakdown['total_minutes'])<1e-7
            assert 0<=route['shared_with_recommended_percent']<=100
        if name == "hop-shop-cafe-passe":
            assert len(data['routes'])==3, data['alternative_search']
            hawk=[m for m in data['data']['crossing_matches'] if m['id']=='Push Button Crossings:30']
            assert hawk and hawk[0]['method']=='agency_dedicated_crossing_group'
            recommended=data["routes"][0]
            features=recommended["geojson"]["features"]
            # No immediate out-and-back edge may be used to reset turn context.
            for a,b in zip(features,features[1:]):
                assert a['geometry']['coordinates'] != list(reversed(b['geometry']['coordinates']))
        results[name] = {
            "selection_reason": data["selection_reason"],
            "access_meters": [data["start_access_meters"],data["finish_access_meters"]],
            "routes": [{k:r[k] for k in ("label","miles","riding_minutes","preference_minutes",
                       "infrastructure_percent","matched_controlled_junctions","unverified_major_crossings_or_turns","warnings",
                       "ranking_cost","stress","calculations","endpoint_access","score_breakdown","via","shared_with_recommended_percent")}
                       for r in data["routes"]],
        }
        print(name, ", ".join(f"{r['label']}: {r['miles']} mi, {r['riding_minutes']} riding min" for r in data["routes"]))
        route=data["routes"][0]
        print(f"  Rank: ordinary metres {route['ranking_cost']['ordinary_distance_meters']:.3f}, then stress minutes {route['ranking_cost']['stress_preference_seconds']/60:.3f}; stress {route['stress']['level']}")
        if name == "hop-shop-cafe-passe":
            for row in route["calculations"]:
                print(f"  {row['street']} | {row['category']} | {row['meters']:.1f} m | {row['speed_mph']} mph | {row['lanes']} lanes: "
                      f"{row['riding_seconds']/60:.3f} min x {row['factor']:.2f} + {row['crossing_penalty_seconds']/60:.3f} = "
                      f"{(row['segment_preference_seconds']+row['crossing_penalty_seconds'])/60:.3f} preference min; role {row['route_role']}; "
                      f"ordinary {row['ordinary_meters']:.1f} m, ranked main-route ordinary {row['ranked_ordinary_meters']:.1f} m")
    for bad in ({"start":[-.1,51.5],"finish":[-110.96,32.22]},
                {"start":["bad",32.2],"finish":[-110.96,32.22]}, {}):
        response = requests.post("http://localhost:8000/api/plan-route", json=bad, timeout=10)
        assert response.status_code == 400 and "error" in response.json()
    path = Path.home()/".cache/tucson-bikes/automatic-route-checks.json"
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(results,indent=2))
    print(f"Integration checks passed. Saved: {path}")


if __name__ == "__main__":
    main()
