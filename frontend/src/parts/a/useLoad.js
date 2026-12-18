import { useCallback, useEffect, useState } from "react";
import { api } from "../../api/client";

/** const { data, error, loading, reload } = useLoad("/admin/users", { q }); – null path loads nothing. */
export default function useLoad(path, params = null) {
  const key = path === null ? null : JSON.stringify([path, params]);
  const [state, setState] = useState({ key: null, data: null, error: null });
  const [version, setVersion] = useState(0);

  useEffect(() => {
    if (key === null) return undefined;
    let live = true;
    const [p, prm] = JSON.parse(key);
    api.get(p, prm).then(
      (data) => live && setState({ key, data, error: null }),
      (error) => live && setState({ key, data: null, error }),
    );
    return () => {
      live = false;
    };
  }, [key, version]);

  const reload = useCallback(() => setVersion((v) => v + 1), []);
  const ready = state.key === key;
  return { data: ready ? state.data : null, error: ready ? state.error : null, loading: key !== null && !ready, reload };
}
