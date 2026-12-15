import { useEffect, useRef, useState } from 'react';

import { Bell, BellOff, LocateFixed, Truck, LoaderCircle, X } from 'lucide-react';

import { Service } from './components/Service';
import MapView from './components/MapView';
import ApiStatus from './components/ApiStatus';
import { APPROXIMATE_LOCATION_ACCURACY_METERS, type Coordinates } from './lib/types';

import './App.css';

const ALERT_KEY = 'cruza-neighbor-alerts';
const GPS_WATCH_DURATION_MS = 12_000;
const GPS_OPTIONS: PositionOptions = {
  enableHighAccuracy: true,
  timeout: GPS_WATCH_DURATION_MS,
  maximumAge: 0,
};

interface GPSReading {
  position: Coordinates;
  accuracy: number;
}

function formatAccuracy(accuracy: number): string {
  return accuracy >= 1000 ? `±${(accuracy / 1000).toFixed(1)} km` : `±${Math.round(accuracy)} m`;
}

function formatLocationMessage(reading: GPSReading, watching: boolean): string {
  const approximate = reading.accuracy > APPROXIMATE_LOCATION_ACCURACY_METERS;
  const message = approximate
    ? `Ubicación aproximada (precisión reportada ${formatAccuracy(reading.accuracy)}).`
    : `Lectura GPS obtenida (precisión reportada ${formatAccuracy(reading.accuracy)}).`;
  return watching ? `${message} Buscando una lectura más precisa.` : message;
}

function getLocationErrorMessage(error: GeolocationPositionError): string {
  const messages: Record<number, string> = {
    1: 'No autorizaste el acceso a tu ubicación. Revisa los permisos del navegador.',
    2: 'El dispositivo no pudo determinar tu ubicación. Comprueba el GPS y vuelve a intentarlo.',
    3: 'La solicitud GPS agotó el tiempo. Vuelve a intentarlo.',
  };
  return messages[error.code] || 'No se pudo obtener tu ubicación.';
}

function App() {
  const [userPosition, setUserPosition] = useState<Coordinates | null>(null);
  const [userAccuracy, setUserAccuracy] = useState<number | null>(null);
  const [recenterRequest, setRecenterRequest] = useState(0);
  const [locating, setLocating] = useState(false);
  const [locationMessage, setLocationMessage] = useState('');
  const locationRequestId = useRef(0);
  const locationRequestActive = useRef(false);
  const watchId = useRef<number | null>(null);
  const watchTimeout = useRef<number | null>(null);
  const bestReading = useRef<GPSReading | null>(null);

  useEffect(
    () => () => {
      locationRequestId.current += 1;
      locationRequestActive.current = false;
      if (watchId.current !== null && navigator.geolocation) {
        navigator.geolocation.clearWatch(watchId.current);
      }
      if (watchTimeout.current !== null) {
        window.clearTimeout(watchTimeout.current);
      }
    },
    [],
  );

  const [alertsEnabled, setAlertsEnabled] = useState(() => {
    try {
      return localStorage.getItem(ALERT_KEY) === 'true';
    } catch {
      return false;
    }
  });

  useEffect(() => {
    try {
      localStorage.setItem(ALERT_KEY, String(alertsEnabled));
    } catch {
      // La preferencia permanece activa durante esta sesión.
    }
  }, [alertsEnabled]);

  function locateMe() {
    locationRequestActive.current = false;
    if (watchId.current !== null && navigator.geolocation) {
      navigator.geolocation.clearWatch(watchId.current);
      watchId.current = null;
    }
    if (watchTimeout.current !== null) {
      window.clearTimeout(watchTimeout.current);
      watchTimeout.current = null;
    }

    const requestId = ++locationRequestId.current;
    locationRequestActive.current = true;
    bestReading.current = null;
    setLocationMessage('');
    setUserPosition(null);
    setUserAccuracy(null);
    setLocating(true);

    if (!navigator.geolocation) {
      setLocationMessage('Tu navegador no admite geolocalización.');
      locationRequestActive.current = false;
      setLocating(false);
      return;
    }

    void (async () => {
      let lastErrorMessage = '';
      const requestIsActive = () =>
        requestId === locationRequestId.current && locationRequestActive.current;

      const stopWatch = () => {
        if (watchId.current !== null) {
          navigator.geolocation.clearWatch(watchId.current);
          watchId.current = null;
        }
        if (watchTimeout.current !== null) {
          window.clearTimeout(watchTimeout.current);
          watchTimeout.current = null;
        }
      };

      const finish = (errorMessage?: string) => {
        if (requestId !== locationRequestId.current) return;

        locationRequestActive.current = false;
        stopWatch();
        setLocating(false);

        const best = bestReading.current;
        if (best) {
          const finalMessage = formatLocationMessage(best, false);
          setLocationMessage(
            best.accuracy > 1000
              ? `${finalMessage} No se obtuvo una lectura mejor durante la búsqueda.`
              : finalMessage,
          );
        } else {
          setLocationMessage(
            errorMessage || lastErrorMessage || 'No se obtuvo una lectura GPS válida.',
          );
        }
      };

      const acceptReading = (reading: GeolocationPosition) => {
        if (!requestIsActive()) return;

        const { latitude, longitude, accuracy } = reading.coords;
        if (
          !Number.isFinite(latitude) ||
          !Number.isFinite(longitude) ||
          latitude < -90 ||
          latitude > 90 ||
          longitude < -180 ||
          longitude > 180 ||
          !Number.isFinite(accuracy) ||
          accuracy <= 0
        ) {
          lastErrorMessage = 'El dispositivo devolvió una lectura GPS inválida.';
          return;
        }

        if (bestReading.current && accuracy >= bestReading.current.accuracy) {
          return;
        }

        const best = {
          position: { lat: latitude, lng: longitude },
          accuracy,
        };
        bestReading.current = best;
        setUserPosition(best.position);
        setUserAccuracy(best.accuracy);
        setRecenterRequest((previous) => previous + 1);
        setLocationMessage(formatLocationMessage(best, true));
      };

      const handlePositionError = (error: GeolocationPositionError) => {
        if (!requestIsActive()) return;
        lastErrorMessage = getLocationErrorMessage(error);
        if (error.code === 1) finish(lastErrorMessage);
      };

      if (navigator.permissions) {
        try {
          const permission = await navigator.permissions.query({
            name: 'geolocation',
          });
          if (!requestIsActive()) return;
          if (permission.state === 'denied') {
            finish(
              'El permiso de ubicación está bloqueado. Habilítalo en la configuración del navegador.',
            );
            return;
          }
        } catch {
          // Algunos navegadores no implementan la consulta; el error GPS nativo informará el permiso.
        }
      }

      if (!requestIsActive()) return;

      watchTimeout.current = window.setTimeout(() => finish(), GPS_WATCH_DURATION_MS);

      try {
        watchId.current = navigator.geolocation.watchPosition(
          acceptReading,
          handlePositionError,
          GPS_OPTIONS,
        );
      } catch {
        lastErrorMessage = 'El navegador no pudo iniciar el seguimiento GPS.';
      }

      try {
        navigator.geolocation.getCurrentPosition(acceptReading, handlePositionError, GPS_OPTIONS);
      } catch {
        lastErrorMessage = 'El navegador no pudo solicitar una lectura GPS.';
      }
    })();
  }

  async function toggleAlerts() {
    if (!alertsEnabled && 'Notification' in window && Notification.permission !== 'granted') {
      try {
        if ((await Notification.requestPermission()) !== 'granted')
          setLocationMessage('Avisos disponibles solo en esta página.');
      } catch {
        setLocationMessage('El navegador no admite notificaciones externas.');
      }
    }
    setAlertsEnabled((previous) => !previous);
  }

  return (
    <main className="cruza-app">
      {/* MAPA PRINCIPAL */}
      <MapView userPosition={userPosition} accuracy={userAccuracy} recenterRequest={recenterRequest} />

      {/* CABECERA FLOTANTE */}
      <header className="floating-header">
        <div className="brand-panel">
          <img src="/cruza-logo.svg" alt="Logo CRUZA" className="brand-logo" />

          <div className="brand-text">
            <strong>CRUZA</strong>
            <span>La recolección, más cerca.</span>
          </div>
        </div>

        <div className="header-actions">
          <ApiStatus />

          <button
            className={`action-button alert-button ${alertsEnabled ? 'is-enabled' : ''}`}
            onClick={toggleAlerts}
            aria-pressed={alertsEnabled}
            title="Activar o desactivar avisos"
          >
            {alertsEnabled ? <Bell size={19} /> : <BellOff size={19} />}

            <span>{alertsEnabled ? 'Avisos activados' : 'Activar avisos'}</span>
          </button>

          <button
            className="action-button locate-button"
            onClick={locateMe}
            aria-busy={locating}
            title={
              locating ? 'Solicitando una ubicación GPS actual' : 'Centrar el mapa en mi ubicación'
            }
          >
            {locating ? <LoaderCircle size={19} className="spin" /> : <LocateFixed size={19} />}

            <span>{locating ? 'Localizando…' : 'Mi ubicación'}</span>
          </button>
        </div>
      </header>

      {/* TARJETA DEL RECOLECTOR */}
      <section className="truck-panel">
        <div className="panel-topline">
          <div className="truck-icon">
            <Truck size={25} strokeWidth={1.8} />
          </div>

          <div className="truck-heading">
            <span>SEGUIMIENTO DEL SERVICIO</span>
            <strong>Recolección en tu sector</strong>
          </div>
        </div>
        <Service point={locating ? null : userPosition} alerts={alertsEnabled} />
        <button
          className={`notification-toggle ${alertsEnabled ? 'notification-active' : ''}`}
          onClick={toggleAlerts}
          aria-pressed={alertsEnabled}
        >
          <span className="notification-icon">
            {alertsEnabled ? <Bell size={18} /> : <BellOff size={18} />}
          </span>

          <span className="notification-copy">
            <strong>{alertsEnabled ? 'Avisos activados' : 'Recibir avisos municipales'}</strong>

            <small>
              {alertsEnabled
                ? 'Preferencia guardada en este dispositivo.'
                : 'Activa los avisos mientras utilizas CRUZA.'}
            </small>
          </span>

          <span className={`switch ${alertsEnabled ? 'switch-on' : ''}`}>
            <span />
          </span>
        </button>

        <p className="panel-footnote">
          Se consultan avisos cada 30 segundos con la app abierta. Horarios de Perú. Al usar Mi
          ubicación, CRUZA consulta tu sector sin guardar tus coordenadas. Esri recibe solicitudes de
          mapa de la zona visible.
        </p>
      </section>

      {/* INDICADOR DE UBICACION */}
      {userPosition && (
        <div className="location-indicator">
          <span />
          {userAccuracy !== null && userAccuracy > APPROXIMATE_LOCATION_ACCURACY_METERS
            ? 'Ubicación aproximada visible'
            : 'Tu ubicación está visible en el mapa.'}
        </div>
      )}

      {/* MENSAJES */}
      {locationMessage && (
        <div className="location-toast" role="status">
          <span>{locationMessage}</span>

          <button onClick={() => setLocationMessage('')} aria-label="Cerrar mensaje">
            <X size={16} />
          </button>
        </div>
      )}
    </main>
  );
}

export default App;
