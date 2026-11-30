/** Authoring geometry and style defaults. Does not own device state or change SDK contracts. */
import { readFileSync, writeFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';

const freeze = value => { if (value && typeof value === 'object') { Object.values(value).forEach(freeze); Object.freeze(value); } return value; };
export const VISUAL_PROFILE = freeze(JSON.parse(readFileSync(new URL('../references/visual-feedback-profile.json', import.meta.url), 'utf8')));
const check = (value, message) => { if (!value) throw new Error(message); };
const object = value => value !== null && typeof value === 'object' && !Array.isArray(value);

/** The caller selects a semantic category from verified product/function data, never a display-name guess. */
export function resolveVisualFeedback(category, overrides = {}) {
  check(typeof category === 'string' && category.trim(), 'A visual category is required');
  check(object(overrides) && Object.keys(overrides).every(key => key === 'outline'), 'Only the authoring outline override is supported');
  check(overrides.outline === undefined || typeof overrides.outline === 'boolean', 'outline must be boolean');
  const known = Object.hasOwn(VISUAL_PROFILE.categories, category);
  const selected = known ? VISUAL_PROFILE.categories[category] : { primaryFeedback: 'unclassified', outline: false };
  const outline = overrides.outline === undefined ? selected.outline : overrides.outline;
  const primaryFeedback = selected.primaryFeedback === 'state-contour' && !outline ? 'state-indicator' : selected.primaryFeedback;
  return { profile: VISUAL_PROFILE.id, category, primaryFeedback, outline,
    requiresDecision: !known && overrides.outline === undefined };
}

function bounds(positions) {
  const min = [Infinity, Infinity, Infinity], max = [-Infinity, -Infinity, -Infinity];
  for (let i = 0; i < positions.length; i++) {
    const axis = i % 3;
    min[axis] = Math.min(min[axis], positions[i]); max[axis] = Math.max(max[axis], positions[i]);
  }
  return { min, max };
}
function faceCross(positions, a, b, c) {
  const x = [0, 1, 2].map(axis => positions[b * 3 + axis] - positions[a * 3 + axis]);
  const y = [0, 1, 2].map(axis => positions[c * 3 + axis] - positions[a * 3 + axis]);
  return [x[1] * y[2] - x[2] * y[1], x[2] * y[0] - x[0] * y[2], x[0] * y[1] - x[1] * y[0]];
}

/** Closed, capped elliptical plume in metres: +Y up, forward -Z, outlet at [0,0,0]. */
export function createAirflowPlume(options = {}) {
  check(object(options), 'Airflow options must be an object');
  check(Object.keys(options).every(key => Object.hasOwn(VISUAL_PROFILE.airflow, key)), 'Unknown airflow option');
  const p = { ...VISUAL_PROFILE.airflow, ...options };
  for (const key of ['lengthM', 'startWidthM', 'endWidthM', 'startThicknessM', 'maxThicknessM'])
    check(typeof p[key] === 'number' && Number.isFinite(p[key]) && p[key] > 0 && p[key] <= 50, 'Invalid ' + key);
  check(Number.isFinite(p.dropM) && typeof p.dropM === 'number' && p.dropM >= 0 && p.dropM <= 50, 'Invalid dropM');
  check(p.maxThicknessM >= p.startThicknessM, 'maxThicknessM must cover the starting thickness');
  check(Number.isInteger(p.radialSegments) && p.radialSegments >= 8 && p.radialSegments <= 96, 'Invalid radialSegments');
  check(Number.isInteger(p.lengthSegments) && p.lengthSegments >= 2 && p.lengthSegments <= 128, 'Invalid lengthSegments');
  check(typeof p.fadeExponent === 'number' && Number.isFinite(p.fadeExponent) && p.fadeExponent > 0 && p.fadeExponent <= 10, 'Invalid fadeExponent');
  check(typeof p.alpha === 'number' && Number.isFinite(p.alpha) && p.alpha > 0 && p.alpha <= 1, 'Invalid alpha');
  const positions = [], colors = [], indices = [];
  const n = p.radialSegments, along = p.lengthSegments, distance = Math.hypot(p.lengthM, p.dropM);
  const normalY = p.lengthM / distance, normalZ = -p.dropM / distance;
  for (let i = 0; i <= along; i++) {
    const t = i / along, rx = (p.startWidthM + (p.endWidthM - p.startWidthM) * t) / 2;
    const ry = (p.startThicknessM + (p.maxThicknessM - p.startThicknessM) * Math.sin(Math.PI * t * .85)) / 2;
    for (let j = 0; j < n; j++) {
      const a = j / n * Math.PI * 2, transverse = ry * Math.sin(a);
      positions.push(rx * Math.cos(a), -p.dropM * t + normalY * transverse, -p.lengthM * t + normalZ * transverse);
      // Material chooses blue/orange/neutral; COLOR_0 supplies the same alpha taper for all modes.
      colors.push(1, 1, 1, p.alpha * Math.pow(1 - t, p.fadeExponent));
    }
  }
  for (let i = 0; i < along; i++) for (let j = 0; j < n; j++) {
    const a = i * n + j, b = a + n, next = i * n + (j + 1) % n;
    indices.push(a, b, next, next, b, next + n);
  }
  const start = positions.length / 3; positions.push(0, 0, 0); colors.push(1, 1, 1, p.alpha);
  const end = positions.length / 3; positions.push(0, -p.dropM, -p.lengthM); colors.push(1, 1, 1, 0);
  for (let j = 0; j < n; j++) {
    const next = (j + 1) % n, at = along * n;
    indices.push(start, j, next, end, at + next, at + j);
  }
  const normals = Array(positions.length).fill(0);
  for (let i = 0; i < indices.length; i += 3) {
    const face = faceCross(positions, indices[i], indices[i + 1], indices[i + 2]);
    for (const vertex of indices.slice(i, i + 3)) for (let axis = 0; axis < 3; axis++) normals[vertex * 3 + axis] += face[axis];
  }
  for (let i = 0; i < normals.length; i += 3) {
    const length = Math.hypot(...normals.slice(i, i + 3));
    check(length > 0, 'Degenerate airflow normal');
    for (let axis = 0; axis < 3; axis++) normals[i + axis] /= length;
  }
  return { unit: 'm', coordinateSystem: 'right-handed-y-up', positions, normals, colors, indices, bounds: bounds(positions) };
}

/** Pure geometric diagnostic. Area is NOT a rendered-pixel, transparency, occlusion or browser test. */
export function measureAirflowViews(geometry, options = {}) {
  check(object(geometry) && Array.isArray(geometry.positions) && geometry.positions.length >= 9 && geometry.positions.length % 3 === 0, 'Missing positions');
  check(geometry.positions.every(Number.isFinite), 'Invalid positions');
  check(Array.isArray(geometry.indices) && geometry.indices.length > 0 && geometry.indices.length % 3 === 0 && geometry.indices.every(i => Number.isInteger(i) && i >= 0 && i < geometry.positions.length / 3), 'Invalid indices');
  check(object(options) && Object.keys(options).every(k => ['yawDegs', 'pitchDegs', 'minimumRelativeArea'].includes(k)), 'Unknown view option');
  const { yawDegs, pitchDegs, minimumRelativeArea } = { ...VISUAL_PROFILE.review, ...options };
  check(Array.isArray(yawDegs) && yawDegs.length && yawDegs.every(Number.isFinite), 'Invalid yawDegs');
  check(Array.isArray(pitchDegs) && pitchDegs.length && pitchDegs.every(p => typeof p === 'number' && Number.isFinite(p) && Math.abs(p) < 90), 'Invalid pitchDegs');
  check(typeof minimumRelativeArea === 'number' && Number.isFinite(minimumRelativeArea) && minimumRelativeArea > 0 && minimumRelativeArea <= 1, 'Invalid minimumRelativeArea');
  function area(yaw, pitchDeg) {
    const pitch = pitchDeg * Math.PI / 180;
    const angle = yaw * Math.PI / 180, direction = [Math.sin(angle) * Math.cos(pitch), Math.sin(pitch), -Math.cos(angle) * Math.cos(pitch)];
    let total = 0;
    for (let i = 0; i < geometry.indices.length; i += 3) {
      const face = faceCross(geometry.positions, ...geometry.indices.slice(i, i + 3));
      total += Math.abs(face.reduce((sum, v, axis) => sum + v * direction[axis], 0)) / 4;
    }
    return total;
  }
  const views = pitchDegs.flatMap(pitchDeg => {
    const front = area(0, pitchDeg);
    return yawDegs.map(yawDeg => { const projectedAreaM2 = area(yawDeg, pitchDeg); return { yawDeg, pitchDeg, projectedAreaM2, relativeToFront: front > 1e-12 ? projectedAreaM2 / front : 0 }; });
  });
  return { status: views.every(v => v.relativeToFront >= minimumRelativeArea) ? 'passed' : 'needs-review',
    scope: 'geometric-projection-only', minimumRelativeArea, views };
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  try {
    const [command, input, output] = process.argv.slice(2);
    check(command === 'geometry' && input && output && process.argv.length === 5,
      'Usage: node visual_feedback.mjs geometry params.json NEW-geometry.json');
    const geometry = createAirflowPlume(JSON.parse(readFileSync(input, 'utf8')));
    const result = { geometry, multiAngle: measureAirflowViews(geometry) };
    writeFileSync(output, JSON.stringify(result) + '\n', { flag: 'wx' });
    console.log(JSON.stringify({ output, status: result.multiAngle.status, scope: result.multiAngle.scope }));
  } catch (error) {
    console.error(error instanceof Error ? error.message : String(error)); process.exitCode = 1;
  }
}
