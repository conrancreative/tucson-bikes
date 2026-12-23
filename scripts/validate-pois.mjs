import {readFileSync} from 'node:fs';

const file = new URL('../web/data/tucson-pois.json', import.meta.url);
try {
  const entries = JSON.parse(readFileSync(file, 'utf8'));
  if (!Array.isArray(entries) || !entries.length) throw Error('Expected a nonempty JSON array.');
  const names = new Set();
  for (const [index, poi] of entries.entries()) {
    const label = `Entry ${index + 1}${poi?.name ? ` (${poi.name})` : ''}`;
    if (!poi || typeof poi !== 'object' || Array.isArray(poi)) throw Error(`${label}: expected an object.`);
    for (const field of ['name', 'category', 'address']) {
      if (typeof poi[field] !== 'string' || !poi[field].trim()) throw Error(`${label}: ${field} must be a nonempty string.`);
    }
    if ('aliases' in poi && (!Array.isArray(poi.aliases) || poi.aliases.some(a => typeof a !== 'string' || !a.trim()))) {
      throw Error(`${label}: aliases must be an array of nonempty strings.`);
    }
    for (const [field, min, max] of [['lat', 31.8, 32.6], ['lon', -111.6, -110.4]]) {
      if (!Number.isFinite(poi[field]) || poi[field] < min || poi[field] > max) {
        throw Error(`${label}: ${field} must be a number between ${min} and ${max}. Check for swapped coordinates.`);
      }
    }
    const key = poi.name.trim().toLowerCase();
    if (names.has(key)) throw Error(`${label}: duplicate name. Use distinct location names.`);
    names.add(key);
  }
  console.log(`Validated ${entries.length} Tucson POIs.`);
} catch (error) {
  console.error(`web/data/tucson-pois.json: ${error.message}`);
  process.exitCode = 1;
}
