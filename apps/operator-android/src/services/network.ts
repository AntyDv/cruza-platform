import { Network } from '@capacitor/network';
import type { ConnectionStatus } from '@capacitor/network';
import { useEffect, useState } from 'react';
import type { NetworkStatusState } from '../types';

export const getNetworkStatus = async (): Promise<NetworkStatusState> => {
  try {
    const status: ConnectionStatus = await Network.getStatus();
    return {
      connected: status.connected,
      connectionType: status.connectionType,
    };
  } catch {
    return {
      connected: navigator.onLine,
      connectionType: 'unknown',
    };
  }
};

export const useNetworkStatus = (): NetworkStatusState => {
  const [networkState, setNetworkState] = useState<NetworkStatusState>({
    connected: true,
    connectionType: 'unknown',
  });

  useEffect(() => {
    let isMounted = true;

    // Initial check
    getNetworkStatus().then((status) => {
      if (isMounted) setNetworkState(status);
    });

    // Listener
    const handleListener = Network.addListener('networkStatusChange', (status) => {
      if (isMounted) {
        setNetworkState({
          connected: status.connected,
          connectionType: status.connectionType,
        });
      }
    });

    return () => {
      isMounted = false;
      handleListener.then((listener) => listener.remove());
    };
  }, []);

  return networkState;
};
