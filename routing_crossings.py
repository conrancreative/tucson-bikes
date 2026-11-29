"""Private routing inputs; never add these traffic signals to map layers.

Controls must be matched to a traversed intersection movement before costing.
Location proximity or riding alongside a signal does not establish a crossing.
"""

CONTROL_LAYERS = {"Traffic Signal", "Push Button Crossings"}


def crossing_cost_class(layer_name):
    return "controlled_crossing" if layer_name in CONTROL_LAYERS else "unknown"


def crossing_cost(layer_name, *, controlled_cost, unknown_cost):
    """Use model-supplied costs; signals and push buttons have equal cost."""
    return controlled_cost if crossing_cost_class(layer_name) == "controlled_crossing" else unknown_cost


def load_crossing_controls(cursor):
    """Read imported PAG controls, retaining type, identity and freshness."""
    cursor.execute("""
        select source_key, layer_name, object_id, properties, geometry, pulled_at
        from preview_pag_bikemap_features
        where source_key = 'pag_tucson_bikemap'
          and layer_name = any(%s) and geometry is not null
        order by layer_name, object_id
    """, (sorted(CONTROL_LAYERS),))
    return [
        {"type": "Feature", "id": f"{source}:{layer}:{identifier}", "geometry": geometry,
         "properties": {"source": source, "source_layer": layer, "source_id": identifier,
                        "cost_class": crossing_cost_class(layer), "display_on_map": False,
                        "source_properties": properties, "pulled_at": pulled.isoformat()}}
        for source, layer, identifier, properties, geometry, pulled in cursor.fetchall()
    ]
