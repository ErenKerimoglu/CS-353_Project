import { useCallback, useEffect, useState } from "react";
import { api } from "../../api/client";

/**
 * Loads GET /api<path> and repeats it when the path or the parameters change.
 *   const { data, error, loading, reload } = useApi("/trips/3/fares");
 * A null path loads nothing.
 *
 * The answer is stored together with its request. As soon as the request changes, the old answer is no
 * longer returned, so a page never renders the data of one search with the layout of another.
 */
export default function useApi(path, params = null) {
  const [version, setVersion] = useState(0);
  const [answer, setAnswer] = useState({ request: null, data: null, error: null });
  const request = path === null ? null : JSON.stringify([path, params, version]);

  useEffect(() => {
    if (request === null) return undefined;
    let current = true;
    const [requestPath, requestParams] = JSON.parse(request);
    api.get(requestPath, requestParams).then(
      (data) => current && setAnswer({ request, data, error: null }),
      (error) => current && setAnswer({ request, data: null, error }),
    );
    return () => {
      current = false;
    };
  }, [request]);

  const reload = useCallback(() => setVersion((v) => v + 1), []);
  const ready = request !== null && answer.request === request;
  return {
    data: ready ? answer.data : null,
    error: ready ? answer.error : null,
    loading: request !== null && !ready,
    reload,
  };
}
