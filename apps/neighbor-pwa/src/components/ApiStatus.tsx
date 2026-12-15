import { useEffect, useState } from 'react';
import { CircleAlert, CircleCheck, LoaderCircle } from 'lucide-react';
import { getPlatformHealth } from '../lib/api';
import type { ApiStatus as ApiConnectionState } from '../lib/types';

const REFRESH_INTERVAL_MS = 30_000;

export default function ApiStatus() {
  const [status, setStatus] = useState<ApiConnectionState>('loading');

  useEffect(() => {
    let active = true;
    let controller: AbortController | undefined;
    let timeout: number | undefined;

    async function checkConnection() {
      controller = new AbortController();

      try {
        await getPlatformHealth(controller.signal);
        if (active) setStatus('connected');
      } catch (error) {
        if (!active || controller.signal.aborted) return;
        setStatus(error instanceof TypeError ? 'disconnected' : 'error');
      } finally {
        if (active) {
          timeout = window.setTimeout(checkConnection, REFRESH_INTERVAL_MS);
        }
      }
    }

    void checkConnection();

    return () => {
      active = false;
      controller?.abort();
      if (timeout !== undefined) window.clearTimeout(timeout);
    };
  }, []);

  return (
    <div className={`api-status api-${status}`} role="status">
      {status === 'loading' && <LoaderCircle size={16} className="api-spin" />}
      {status === 'connected' && <CircleCheck size={16} />}
      {(status === 'disconnected' || status === 'error') && <CircleAlert size={16} />}
      <span>
        {status === 'loading' && 'Conectando API'}
        {status === 'connected' && 'API conectada'}
        {status === 'disconnected' && 'API sin conexión'}
        {status === 'error' && 'Error API'}
      </span>
    </div>
  );
}
