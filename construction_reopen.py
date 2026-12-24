"""Daily construction decisions are scoped to one local extract and review set."""
import json
import re
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from import_osm_network import sha256_file

ROOT = Path(__file__).resolve().parent
CONFIG = ROOT/'config/infrastructure_requirements.json'
MANIFEST = ROOT/'build/auto_reopened_construction.json'
KINDS = {'residential', 'tertiary', 'unclassified', 'living_street', 'cycleway', 'secondary'}
WASH_IDS = {340575227, 1534170302}


def today():
    return str(datetime.now(ZoneInfo('America/Phoenix')).date())


def protected_ids(cursor):
    # Includes keyed crosswalks, nested way lists and reviewed project segments.
    ids = set(map(int, re.findall(r'\b\d{7,}\b', CONFIG.read_text())))
    cursor.execute('select distinct way_id from bike_project_override_edges')
    return ids | {row[0] for row in cursor} | WASH_IDS


def safe(tags):
    return (not any(k.startswith(('proposed', 'disused', 'abandoned', 'demolished', 'removed',
                                  'razed', 'oneway:', 'access:', 'vehicle:', 'bicycle:', 'construction:'))
                    or 'conditional' in k for k in tags)
            and not any(k in tags for k in ('barrier', 'junction', 'ford', 'opening_hours'))
            and tags.get('oneway', 'no') == 'no'
            and all(tags.get(k, 'yes') in ('yes', 'designated', 'permissive', 'public')
                    for k in ('bicycle', 'access', 'vehicle')))


def eligible(tags):
    return (safe(tags) and (tags.get('highway') == 'construction' or
            (tags.get('highway') in KINDS and tags.get('construction') not in (None, 'no'))))


def binding(source):
    return dict(schema=1, as_of=today(), extract_sha256=sha256_file(source),
                requirements_sha256=sha256_file(CONFIG))


def load_reopenings(cursor, source, path=MANIFEST):
    if not path.exists():
        return {}
    data = json.loads(path.read_text())
    if any(data.get(k) != v for k, v in binding(source).items()):
        print('Ignoring outdated construction decisions. Run audit_construction.py --auto-fix.')
        return {}
    protected = protected_ids(cursor)
    result = {}
    for row in data['reopened']:
        way = row['way_id']
        if way in protected:
            continue
        if (row['highway'] not in KINDS or way in result or
                row['basis'] not in ('PAG TIP 3.23', 'newer OSM and two open endpoints')):
            raise ValueError(f'Invalid construction decision for {way}')
        result[way] = row
    return result


def reopen(tags, nodes, record):
    if not eligible(tags) or list(nodes) != record['node_ids']:
        raise ValueError(f"Recheck construction way {record['way_id']}")
    return {**{k: v for k, v in tags.items() if k != 'construction'}, 'highway': record['highway']}
