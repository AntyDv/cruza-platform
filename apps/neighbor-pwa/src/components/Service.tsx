import { useEffect, useRef, useState } from 'react';
import { API_BASE_URL } from '../lib/api';
import type { Coordinates } from '../lib/types';

interface Municipality {
  name: string;
  ubigeo: string;
}
interface Sector {
  name: string;
  id: string;
}
interface Schedule {
  starts_at: string;
  ends_at: string;
  status: string;
  estimate: { earliest: string; latest: string } | null;
}
interface Bulletin {
  id: string;
  message: string;
  expires_at: string;
}
interface Data {
  services: Schedule[];
  notices: Bulletin[];
  contact: string | null;
}
const names: Record<string, string> = {
  SERVED: 'Sector atendido',
  UNCONFIRMED: 'Horario transcurrido sin confirmación',
  SCHEDULED: 'Programado',
  IN_PROGRESS: 'En recorrido',
  PAUSED: 'En pausa',
  ENDED: 'Jornada cerrada',
};
const format = (iso: string) =>
  new Date(iso).toLocaleString('es-PE', {
    timeZone: 'America/Lima',
    dateStyle: 'short',
    timeStyle: 'short',
  });

async function query<T>(path: string, signal: AbortSignal, point?: Coordinates): Promise<T> {
  const res = await fetch(API_BASE_URL + '/public' + path, {
    signal,
    cache: 'no-store',
    ...(point
      ? {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ latitude: point.lat, longitude: point.lng }),
        }
      : {}),
  });
  if (!res.ok) throw Error('Consulta no disponible');
  return res.json();
}

async function alertNotice(n: Bulletin) {
  if (!('Notification' in window) || Notification.permission !== 'granted') return;
  const registration = await navigator.serviceWorker?.getRegistration();
  if (registration)
    await registration.showNotification('Aviso de CRUZA', { body: n.message, tag: n.id });
  else new Notification('Aviso de CRUZA', { body: n.message, tag: n.id });
}

export function Service({ point, alerts }: { point: Coordinates | null; alerts: boolean }) {
  const [cities, setCities] = useState<Municipality[]>([]);
  const [sectors, setSectors] = useState<Sector[]>([]);
  const [city, setCity] = useState('');
  const [sector, setSector] = useState('');
  const [info, setInfo] = useState<Data | null>(null);
  const [message, setMessage] = useState('Consultando municipios…');
  const [revision, setRevision] = useState(0);
  const seen = useRef(new Set<string>());
  const locationRequest = useRef<AbortController | null>(null);
  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    query<Municipality[]>('/municipalities', signal)
      .then((items) => {
        setCities(items);
        setMessage(items.length ? '' : 'Todavía no hay sectores publicados.');
      })
      .catch(() => {
        if (!signal.aborted) setMessage('No se pudieron consultar los municipios.');
      });
    return () => controller.abort();
  }, [revision]);
  useEffect(() => {
    if (!point) return;
    const controller = new AbortController();
    locationRequest.current = controller;
    const { signal } = controller;
    query<(Sector & Municipality)[]>('/locate', signal, point)
      .then((items) => {
        if (signal.aborted) return;
        setInfo(null);
        setCity(items[0]?.ubigeo ?? '');
        setSector(items.length === 1 ? items[0].id : '');
        setMessage(
          items.length === 1
            ? 'Sector según tu ubicación. Verifica la selección.'
            : items.length
              ? 'Hay varios sectores. Elige uno.'
              : 'Ubicación fuera de cobertura. Elige el municipio y sector.',
        );
      })
      .catch(() => {
        if (!signal.aborted) setMessage('No se pudo localizar tu sector. Puedes elegirlo manualmente.');
      });
    return () => controller.abort();
  }, [point]);
  useEffect(() => {
    if (!city) return;
    const c = new AbortController();
    query<Sector[]>('/sectors?ubigeo=' + encodeURIComponent(city), c.signal)
      .then(setSectors)
      .catch(() => {
        if (!c.signal.aborted) setMessage('No se pudieron consultar los sectores.');
      });
    return () => c.abort();
  }, [city, revision]);
  useEffect(() => {
    if (!sector) return;
    const c = new AbortController();
    let timer = 0;
    async function refresh() {
      try {
        const result = await query<Data>('/sectors/' + sector + '/service', c.signal);
        if (c.signal.aborted) return;
        setInfo(result);
        setMessage('');
        for (const n of result.notices) {
          if (alerts && !seen.current.has(n.id)) {
            seen.current.add(n.id);
            void alertNotice(n).catch(() => setMessage('Los avisos se muestran en esta página.'));
          }
        }
      } catch {
        if (!c.signal.aborted) {
          setInfo(null);
          setMessage('Sin datos actuales. Reintentaremos en 30 segundos.');
        }
      }
      if (!c.signal.aborted) timer = window.setTimeout(() => void refresh(), 30000);
    }
    void refresh();
    return () => {
      c.abort();
      window.clearTimeout(timer);
    };
  }, [sector, alerts, revision]);
  return (
    <div className="service">
      <label>
        Municipio
        <select
          value={city}
          onChange={(e) => {
            locationRequest.current?.abort();
            setCity(e.target.value);
            setSector('');
            setSectors([]);
            setInfo(null);
            setMessage('');
          }}
        >
          <option value="">Elige tu municipio</option>
          {cities.map((m) => (
            <option key={m.ubigeo} value={m.ubigeo}>
              {m.name}
            </option>
          ))}
        </select>
      </label>
      <label>
        Sector
        <select
          value={sector}
          disabled={!city}
          onChange={(e) => {
            locationRequest.current?.abort();
            setInfo(null);
            setSector(e.target.value);
            setMessage(e.target.value ? 'Consultando servicio…' : '');
          }}
        >
          <option value="">Elige tu sector</option>
          {sectors.map((s) => (
            <option key={s.id} value={s.id}>
              {s.name}
            </option>
          ))}
        </select>
      </label>
      <div role="status">{message}</div>
      {info && (
        <>
          {info.notices.map((n) => (
            <p key={n.id} className="bulletin">
              {n.message}
            </p>
          ))}
          {!info.services.length && <p>Sin servicios programados para este sector.</p>}
          {info.services.map((s, i) => (
            <article key={i}>
              <strong>{names[s.status] ?? 'Sin estado'}</strong>
              <p>
                Horario municipal · {format(s.starts_at)} – {format(s.ends_at)}
              </p>
              {s.estimate ? (
                <p>
                  Llegada estimada por el municipio · {format(s.estimate.earliest)} –{' '}
                  {format(s.estimate.latest)}
                </p>
              ) : (
                ['SCHEDULED', 'IN_PROGRESS', 'PAUSED'].includes(s.status) && (
                  <p>Sin ventana de llegada confirmada.</p>
                )
              )}
            </article>
          ))}
          {info.contact && <p>Contacto municipal · {info.contact}</p>}
        </>
      )}
      <button className="action-button" onClick={() => setRevision((value) => value + 1)}>
        Actualizar
      </button>
    </div>
  );
}
