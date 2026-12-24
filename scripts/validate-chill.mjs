import {readFileSync} from 'node:fs';

const file = new URL('../web/data/chill-streets.json', import.meta.url);
try {
  const entries = JSON.parse(readFileSync(file, 'utf8'));
  if (!Array.isArray(entries)) throw Error('Expected a JSON array.');
  for (const [index, street] of entries.entries()) {
    const label = `Entry ${index + 1} (${street?.name || 'unnamed'})`;
    for (const field of ['name', 'from', 'to', 'neighborhood', 'notes']) {
      if (typeof street?.[field] !== 'string' || !street[field].trim()) {
        throw Error(`${label}: ${field} must be a nonempty string.`);
      }
    }
    const box = street.bbox;
    if (!Array.isArray(box) || box.length !== 4 || !box.every(Number.isFinite)) {
      throw Error(`${label}: bbox must contain four numbers.`);
    }
    const [west, south, east, north] = box;
    if (!(west >= -111.6 && west < east && east <= -110.4 &&
          south >= 31.8 && south < north && north <= 32.6)) {
      throw Error(`${label}: bbox must use Tucson bounds in [west, south, east, north] order.`);
    }
  }
  console.log(`Validated ${entries.length} Tucson chill streets.`);
} catch (error) {
  console.error(`web/data/chill-streets.json: ${error.message}`);
  process.exitCode = 1;
}
