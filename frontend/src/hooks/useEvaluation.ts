import { useCallback, useEffect, useState } from 'react';
import { apiClient } from '../services/api';
import type { EvaluationBenchmarkResponse } from '../types';

export function useEvaluation(userPresent: boolean, ensureSession: () => Promise<unknown>) {
  const [benchmark, setBenchmark] = useState<EvaluationBenchmarkResponse | null>(null);
  const [k, setK] = useState<number>(5);
  const [loadingLatest, setLoadingLatest] = useState<boolean>(true);
  const [running, setRunning] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    apiClient
      .getLatestEvaluation()
      .then((res) => {
        if (active && res && typeof res.recall_at_k === 'number') {
          setBenchmark(res);
        }
      })
      .catch(() => {
        // No benchmark run yet
      })
      .finally(() => {
        if (active) setLoadingLatest(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const runBenchmark = useCallback(
    async (customK?: number) => {
      const targetK = customK ?? k;
      setRunning(true);
      setError(null);
      try {
        if (!userPresent) {
          await ensureSession();
        }
        const res = await apiClient.runEvaluationBenchmark(targetK);
        setBenchmark(res);
        return res;
      } catch (err) {
        const msg = err instanceof Error ? err.message : 'Evaluation benchmark failed';
        setError(msg);
        return null;
      } finally {
        setRunning(false);
      }
    },
    [k, userPresent, ensureSession]
  );

  return {
    benchmark,
    k,
    setK,
    loadingLatest,
    running,
    error,
    runBenchmark,
  };
}
