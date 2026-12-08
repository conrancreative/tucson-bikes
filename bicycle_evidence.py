"""Source precedence for matched draft edges, not full legal access or stress.

Callers must supply agency matches for the actual edge, not nearby facilities.
No location-specific overrides are applied here.
"""

AGENCY_FACILITIES = {
    "Bike Boulevard", "Bike Lane", "Bike Lane - Frontage Road", "Bike Route",
    "Enhanced Bike Route", "Separated Bike Lane", "Shared-Use Path",
}


def pag_continuation_over_turn_restriction(arriving, leaving, tags, rule):
    """Existing PAG continuity outranks a generic OSM no-straight-on rule.

    Both arms must match the same actual agency feature. A nearby route, a
    different feature, conditional access, U-turn or bicycle-specific rule is
    not equivalent evidence for this movement.
    """
    if (rule != 'no_straight_on' or 'restriction:bicycle' in tags
            or any('conditional' in key for key in tags)
            or arriving['from'] == leaving['to']):
        return False
    def ids(edge):
        return {m['objectid'] for m in edge.get('agency_matches',[])
                if m.get('facility_type') in AGENCY_FACILITIES}
    return bool(ids(arriving) & ids(leaving))


def bicycle_evidence(tags, agency_matches, osm_routes=()):
    matches = [m for m in agency_matches if m.get("facility_type") in AGENCY_FACILITIES]
    sidewalk = tags.get("highway") == "footway" or tags.get("footway") == "sidewalk"
    # Actual aligned PAG bicycle connections take precedence over OSM sidewalk
    # labels and bicycle permission. Unmatched sidewalks still require review.
    if matches:
        return {"source": "pag", "facility_types": sorted({m["facility_type"] for m in matches}),
                "bicycle_candidate": True, "reason": "matched_agency_bicycle_facility"}
    if sidewalk:
        return {"source": None, "facility_types": [], "bicycle_candidate": False,
                "reason": "shared_use_evidence_required"}
    cycle_values = {v for k, v in tags.items() if k == "cycleway" or k.startswith("cycleway:")}
    infrastructure = bool(osm_routes) or tags.get("lcn") == "yes" or tags.get("rcn") == "yes" or tags.get("route") == "bicycle" or tags.get("highway") == "cycleway" or bool(cycle_values & {
        "lane", "opposite_lane", "track", "opposite_track", "shared_lane", "share_busway",
    }) or tags.get("bicycle_road") == "yes" or tags.get("cyclestreet") == "yes"
    bicycle = tags.get("bicycle")
    # Dismount does not erase separately mapped bicycle infrastructure. It is
    # retained in raw tags; it does not itself establish a facility or low stress.
    candidate = bicycle != "no" and (bicycle in ("yes", "designated", "permissive")
                                     or infrastructure and bicycle in (None, "dismount"))
    return {"source": "osm" if candidate else None, "facility_types": [],
            "bicycle_candidate": candidate,
            "reason": "osm_bicycle_infrastructure" if candidate and infrastructure else
                      "osm_bicycle_permission" if candidate else "bicycle_evidence_unresolved"}
