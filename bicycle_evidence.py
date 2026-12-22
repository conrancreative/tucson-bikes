"""Source precedence for matched draft edges, not full legal access or stress.

Callers must supply agency matches for the actual edge, not nearby facilities.
No location-specific overrides are applied here.
"""

import re


UNAVAILABLE = {'unbuilt_alignment','superseded_alignment','construction_closure',
               'restricted_access','not_open','planned','proposed','unbuilt'}


def agency_status(properties):
    fields = ('BIKERTE_DS', 'Display', 'STATUS', 'BUILD_STATUS', 'PROJECT_STATUS',
              'CONSTRUCTION_STATUS', 'Verify', 'NAME_BKWY')
    text = ' '.join(str(properties.get(k) or '') for k in fields).lower().replace('_', ' ')
    if re.search(r'\b(construction|closed|not open)\b', text):
        return 'construction'
    if re.search(r'\b(planned|proposed|unbuilt|future|not built|planning)\b', text):
        return 'planned'
    return 'existing_source_record'


def spatial_candidate(tags):
    """A 2D agency line supplies neither vertical alignment nor access rights."""
    return (tags.get('highway') not in ('steps', 'construction', 'proposed')
            and (tags.get('highway') not in ('footway','pedestrian') or tags.get('bicycle') == 'yes')
            and tags.get('bicycle') not in ('no','private','dismount','use_sidepath','customers','destination','permit')
            and tags.get('access') not in ('no','private','customers','destination','permit','delivery')
            and tags.get('vehicle') not in ('no','private') and tags.get('motorroad') != 'yes'
            and all(tags.get(k) in (None,'no') for k in ('bridge','tunnel','construction','proposed','abandoned','disused'))
            and all(tags.get(k) in (None,'0') for k in ('level','layer'))
            and not any('conditional' in key for key in tags))


def pag_path_exception(tags):
    """Only a PAG shared-use match can activate these two way-level exceptions."""
    if tags.get('highway') == 'footway' and 'bicycle' not in tags:
        if spatial_candidate({**tags, 'bicycle': 'yes'}):
            return 'pag_shared_use_footway'
    if (tags.get('highway') == 'cycleway' and tags.get('cycleway') == 'crossing'
            and tags.get('access') == 'no' and spatial_candidate({**tags, 'access': 'yes'})):
        return 'agency_shared_use_crossing_over_osm_access_no'
    return None


def pag_path_proof(match):
    identifier = match.get('objectid')
    return (type(identifier) is int and 0 < identifier < 1000000000
            and match.get('facility_type') == 'Shared-Use Path')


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
    # Spatial eligibility and legal access are checked before graph admission.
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
