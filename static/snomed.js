/**
 * snomed.js
 *
 * ES module that loads three SNOMED-related static JSON assets: usage counts,
 * single-term descriptions, and parent/child relationships. The module exposes
 * The module exposes synchronous getters that provide immediate accessors
 * for usage, descriptions and relationships. IMPORTANT: these synchronous
 * getters will throw an Error if called before `waitUntilReady()` resolves.
 * Callers should await `waitUntilReady()` to ensure data is loaded before
 * invoking the synchronous accessors. An async `waitUntilReady()` helper is
 * provided which resolves once all assets are loaded.
 *
 * Usage:
 *   import { getUsage, getDescription, getDescendants, waitUntilReady } from '/static/snomed.js';
 *   // Await full data availability:
 *   await waitUntilReady();
 *
 * Exports:
 * - getUsage(code)
 * - getDescription(code)
 * - getChildren(code)
 * - getParents(code)
 * - getDescendants(code)
 * - waitUntilReady()
 */
const t_all0 = performance.now();
const _state = {
  usage: {
    data: null,
    url: "/static/snomed_usage.json.br",
  },
  descriptions: {
    data: null,
    url: "/static/snomed-ct-single-definitions.json.br",
  },
  relationships: {
    data: null,
    url: "/static/snomed-ct-relationships.json.br",
  },
};
let isReady = false;

/**
 * Guard used by synchronous getters to ensure module has finished loading.
 * Throws an informative Error suggesting awaiting `waitUntilReady()`.
 */
function ensureReadySync() {
  if (!isReady) {
    throw new Error(
      "SNOMED data not yet loaded — await waitUntilReady() before using synchronous getters"
    );
  }
}

/**
 * Fetches and returns the loaded JSON for a given key. This is internal and
 * called during module startup for each configured dataset.
 * @param {string} key - One of 'usage' | 'descriptions' | 'relationships'
 * @returns {Promise<void>} Resolves when the named dataset is fetched and parsed.
 */
async function load(key) {
  const t0 = performance.now();
  const r = await fetch(_state[key].url);
  const t1 = performance.now();
  if (!r.ok) throw new Error("Failed to fetch " + _state[key].url + " (" + r.status + ")");
  const json = await r.json();
  const t2 = performance.now();
  console.log(
    `[snomed] Loaded ${_state[key].url} in ${(t2 - t0).toFixed(1)} ms (fetched in ${(
      t1 - t0
    ).toFixed(1)} ms, parsed in ${(t2 - t1).toFixed(1)} ms)`
  );
  _state[key].data = json || {};
}

/**
 * Synchronous getter for SNOMED usage counts.
 * Throws if called before `waitUntilReady()` resolves. When ready, returns a
 * numeric count, the raw string value (e.g. "<5"), or 0 when the code is
 * unknown.
 * @param {string} code - SNOMED concept id
 * @returns {number|string} usage count, "<5", or 0
 * @throws {Error} if called before waitUntilReady() resolves
 */
function getUsage(code) {
  ensureReadySync();
  const v = _state.usage.data[code];
  return typeof v === "undefined" || v === null ? 0 : v;
}

/**
 * Synchronous getter for a SNOMED description (single-term dataset).
 * Throws if called before `waitUntilReady()` resolves. When ready, returns
 * the single-term description for `code` or an empty string if unknown.
 * @param {string} code - SNOMED concept id
 * @returns {string} description text
 * @throws {Error} if called before waitUntilReady() resolves
 */
function getDescription(code) {
  ensureReadySync();
  return (
    _state.descriptions.data.conceptTerms[code] ||
    _state.descriptions.data.inactiveConceptTerms[code] ||
    ""
  );
}

/**
 * Returns direct child concept ids for the given SNOMED code.
 * Throws if called before `waitUntilReady()` resolves. When ready returns an
 * array of child concept ids.
 * @param {string} code - SNOMED concept id
 * @returns {Array<string>} child concept ids
 * @throws {Error} if called before waitUntilReady() resolves
 */
function getChildren(code) {
  ensureReadySync();
  return _state.relationships.data.relationships[code].children || [];
}

/**
 * Returns direct parent concept ids for the given SNOMED code.
 * Throws if called before `waitUntilReady()` resolves. When ready returns an
 * array of parent concept ids.
 * @param {string} code - SNOMED concept id
 * @returns {Array<string>} parent concept ids
 * @throws {Error} if called before waitUntilReady() resolves
 */
function getParents(code) {
  ensureReadySync();
  return _state.relationships.data.relationships[code].parents || [];
}

const cache = {};
/**
 * Computes the transitive closure (set) of descendants for a SNOMED code.
 * Results are cached in-module. This function will throw if called before
 * `waitUntilReady()` resolves (relationships data is required). Callers
 * should await `waitUntilReady()` before invoking this when a complete
 * traversal is required.
 * @param {string} code - SNOMED concept id
 * @returns {Set<string>} set of descendant concept ids
 */
function getDescendants(code) {
  ensureReadySync();
  if (cache[code]) return cache[code];
  const rel = _state.relationships.data.relationships;
  const out = new Set();
  const stack = rel[code] && Array.isArray(rel[code].children) ? rel[code].children.slice() : [];
  while (stack.length) {
    const c = stack.pop();
    if (!out.has(c)) {
      out.add(c);
      const rc = rel[c];
      if (rc && rc.children && rc.children.length) {
        for (const gc of rc.children) stack.push(gc);
      }
    }
  }
  cache[code] = out;
  return out;
}

// create a ready promise that can be resolved or rejected
let _resolveReady;
let _rejectReady;

/**
 * Async helper that resolves once all datasets (usage, descriptions,
 * relationships) have finished loading. If loading has already completed
 * this returns a resolved Promise immediately.
 * @returns {Promise<object>} resolves to the usage dataset (or the full state)
 */
async function waitUntilReady() {
  if (isReady) return Promise.resolve(true);
  return new Promise((res, rej) => {
    _resolveReady = res;
    _rejectReady = rej;
  });
}

Promise.all(Object.keys(_state).map((k) => load(k)))
  .then(() => {
    isReady = true;
    const t_all1 = performance.now();
    console.log(
      "[snomed] All data loaded, ready for use, in " + (t_all1 - t_all0).toFixed(1) + " ms.",
      Object.keys(_state.usage.data || {}).length
    );
    if (_resolveReady) _resolveReady(true);
  })
  .catch((e) => {
    isReady = false;
    console.error("[snomed] Data load failed", e);
    if (_rejectReady) _rejectReady(e);
  });

export { getDescription, getChildren, getDescendants, getParents, getUsage, waitUntilReady };
