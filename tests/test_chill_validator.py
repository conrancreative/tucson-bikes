import json
import shutil
import subprocess
from pathlib import Path

import pytest


@pytest.mark.skipif(not shutil.which('node'), reason='Requires Node.js')
def test_inventory_validation(tmp_path):
    root = Path(__file__).resolve().parents[1]
    script = tmp_path / 'scripts/validate-chill.mjs'
    script.parent.mkdir()
    shutil.copy(root / 'scripts/validate-chill.mjs', script)
    inventory = tmp_path / 'web/data/chill-streets.json'
    inventory.parent.mkdir(parents=True)
    entry = dict(name='North Test Avenue', neighborhood='University', notes='Sample',
                 bbox=[-111, 32.2, -110.9, 32.3], **{'from': 'A', 'to': 'B'})

    def validate(text):
        inventory.write_text(text)
        return subprocess.run(['node', script], capture_output=True, text=True)

    assert validate(json.dumps([entry])).returncode == 0
    assert validate('[').returncode != 0
    for field in entry:
        result = validate(json.dumps([{k: v for k, v in entry.items() if k != field}]))
        assert result.returncode != 0 and field in result.stderr
    for box in [[32, -111, 32.1, -110.9], [-111, 32, -112, 32.1],
                [-111, 32, -110.9, 35], [-111, 32, -110.9, '32.1'], [-111, 32]]:
        result = validate(json.dumps([dict(entry, bbox=box)]))
        assert result.returncode != 0 and 'bbox' in result.stderr
