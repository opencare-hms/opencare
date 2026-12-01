// SPDX-License-Identifier: AGPL-3.0-or-later
import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { request } from "./api.js";

export function buildUrl(path, { params = {}, query = "", searchParam = "q", cursor } = {}) {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value === undefined || value === null || value === "") continue;
    search.set(key, String(value));
  }
  if (query && searchParam) search.set(searchParam, query);
  if (cursor) search.set("cursor", cursor);
  const suffix = search.toString();
  return suffix ? `${path}?${suffix}` : path;
}

export function useList(
  path,
  { limit = 25, query = "", searchParam = "q", params = {}, enabled = true } = {},
) {
  const paramsKey = JSON.stringify(params);
  const [items, setItems] = useState([]);
  const [cursor, setCursor] = useState(null);
  const [hasMore, setHasMore] = useState(false);
  const [loading, setLoading] = useState(Boolean(enabled));
  const [error, setError] = useState(null);
  const [refreshKey, setRefreshKey] = useState(0);
  const requestId = useRef(0);

  const queryString = useMemo(
    () => buildUrl(path, { params, query, searchParam, limit }),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [path, query, searchParam, paramsKey, limit],
  );

  useEffect(() => {
    if (!enabled) {
      setLoading(false);
      return undefined;
    }
    const id = ++requestId.current;
    setLoading(true);
    setError(null);
    const url = buildUrl(path, { params, query, searchParam });
    const separator = url.includes("?") ? "&" : "?";
    request(`${url}${separator}limit=${limit}`)
      .then((payload) => {
        if (id !== requestId.current) return;
        const rows = Array.isArray(payload) ? payload : (payload?.items ?? []);
        setItems(rows);
        setCursor(payload?.next_cursor ?? null);
        setHasMore(Boolean(payload?.has_more));
        setLoading(false);
      })
      .catch((caught) => {
        if (id !== requestId.current) return;
        setError(caught);
        setLoading(false);
      });
    return undefined;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [queryString, refreshKey, enabled]);

  const loadMore = useCallback(async () => {
    if (!cursor || loading) return;
    setLoading(true);
    try {
      const url = buildUrl(path, { params, query, searchParam, cursor });
      const separator = url.includes("?") ? "&" : "?";
      const payload = await request(`${url}${separator}limit=${limit}`);
      const rows = Array.isArray(payload) ? payload : (payload?.items ?? []);
      setItems((previous) => [...previous, ...rows]);
      setCursor(payload?.next_cursor ?? null);
      setHasMore(Boolean(payload?.has_more));
    } catch (caught) {
      setError(caught);
    } finally {
      setLoading(false);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cursor, loading, path, query, searchParam, paramsKey, limit]);

  const reload = useCallback(() => setRefreshKey((value) => value + 1), []);

  return { items, loading, error, hasMore, loadMore, reload, setItems, cursor };
}

export function useDebounced(value, delay = 350) {
  const [debounced, setDebounced] = useState(value);
  useEffect(() => {
    const timer = setTimeout(() => setDebounced(value), delay);
    return () => clearTimeout(timer);
  }, [value, delay]);
  return debounced;
}

export function useAsync(loader, deps = []) {
  const [state, setState] = useState({ data: null, loading: true, error: null });
  const [refreshKey, setRefreshKey] = useState(0);
  const loaderRef = useRef(loader);
  loaderRef.current = loader;

  useEffect(() => {
    let active = true;
    setState((previous) => ({ ...previous, loading: true, error: null }));
    loaderRef
      .current()
      .then((data) => {
        if (active) setState({ data, loading: false, error: null });
      })
      .catch((error) => {
        if (active) setState({ data: null, loading: false, error });
      });
    return () => {
      active = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, refreshKey]);

  return {
    ...state,
    reload: useCallback(() => setRefreshKey((value) => value + 1), []),
  };
}
