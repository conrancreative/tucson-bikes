// MapLibre and canvas need resolved colors rather than CSS variable expressions.
export function brandColor(token) {
  return getComputedStyle(document.documentElement).getPropertyValue('--swahveh-' + token).trim();
}
