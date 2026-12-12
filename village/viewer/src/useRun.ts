import { useEffect, useMemo, useRef, useState } from "react";
import { api } from "./api";
import { derive } from "./derive";
import type { Ev, JudgeRec, PrivRec, RunConfig, RunState } from "./types";

export const POLL_MS = 2000;

/** Loads config, state and all events of a run; polls incrementally while status is "running". */
export function useRun(id: string, rejudged: JudgeRec[] | null = null, priv: PrivRec[] | null = null) {
  const [config, setConfig] = useState<RunConfig | null>(null);
  const [state, setState] = useState<RunState | null>(null);
  const [version, setVersion] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [ctxAvailable, setCtxAvailable] = useState(false);
  const events = useRef<Ev[]>([]);
  const lastSeq = useRef(-1);

  useEffect(() => {
    let alive = true;
    let timer: number | undefined;
    events.current = [];
    lastSeq.current = -1;
    setConfig(null);
    setState(null);
    setLoading(true);
    setError(null);
    setVersion(0);
    setCtxAvailable(false);
    let ctxKnown = false;

    const pullEvents = async () => {
      let got = 0;
      for (;;) {
        const res = await api.events(id, lastSeq.current);
        if (!alive) return got;
        if (res.events.length) {
          events.current.push(...res.events);
          lastSeq.current = res.last_seq;
          got += res.events.length;
        }
        if (!res.more) break;
      }
      return got;
    };

    const tick = async (first: boolean) => {
      try {
        if (first) {
          const cfg = await api.config(id);
          if (!alive) return;
          setConfig(cfg);
        }
        const [st, got, ctx] = await Promise.all([
          api.state(id), pullEvents(), ctxKnown ? Promise.resolve(true) : api.contextsAvailable(id).catch(() => false),
        ]);
        if (!alive) return;
        if (ctx && !ctxKnown) { ctxKnown = true; setCtxAvailable(true); }
        setState(st);
        if (got || first) setVersion((v) => v + 1);
        setError(null);
        setLoading(false);
        if (st.status === "running" || st.status === "unknown") timer = window.setTimeout(() => tick(false), POLL_MS);
      } catch (e) {
        if (!alive) return;
        setError(String(e));
        setLoading(false);
        timer = window.setTimeout(() => tick(first), POLL_MS * 2);
      }
    };
    tick(true);
    return () => {
      alive = false;
      window.clearTimeout(timer);
    };
  }, [id]);

  // eslint-disable-next-line react-hooks/exhaustive-deps
  const derived = useMemo(() => derive(config, events.current, rejudged, priv), [config, version, rejudged, priv]);
  return { ctxAvailable, config, state, derived, events: events.current, nEvents: events.current.length, error, loading, version };
}
