const root = '/api/v1';
let token = '',
  me,
  view = 'Jornadas',
  renderVersion = 0,
  expiry;
const el = (id) => document.getElementById(id);
const html = (value) =>
  String(value ?? '—').replace(
    /[&<>"']/g,
    (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c],
  );
function lock() {
  token = '';
  me = null;
  renderVersion++;
  clearTimeout(expiry);
  el('portal').hidden = true;
  el('work').replaceChildren();
  el('lab').hidden = true;
  el('login').hidden = false;
  el('login').reset();
  el('runRows').replaceChildren();
  for (const id of ['modules', 'runCount', 'lastEval']) el(id).replaceChildren();
  el('executionResult').replaceChildren();
  document.querySelectorAll('input[type=file]').forEach((x) => (x.value = ''));
}
async function authorized(url, options = {}) {
  const headers = new Headers(options.headers);
  if (token) headers.set('Authorization', 'Bearer ' + token);
  const result = await fetch(url, { ...options, headers, cache: 'no-store' });
  if (result.status === 401 && token) {
    lock();
    notice('Sesión vencida. Ingresa de nuevo.');
  }
  return result;
}
async function api(path, method = 'GET', body) {
  const response = await authorized(root + path, {
    method,
    headers: { 'Content-Type': 'application/json' },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (response.status === 204) return;
  const data = await response.json();
  if (!response.ok) throw Error(data.detail || 'No se pudo completar la operación');
  return data;
}
function notice(message) {
  el('feedback').textContent = message;
}
const date = (value) =>
  value ? new Date(value).toLocaleString('es-PE', { dateStyle: 'short', timeStyle: 'short' }) : '—';
function table(title, columns, rows) {
  return (
    '<section class="panel"><h2>' +
    html(title) +
    '</h2>' +
    (rows.length
      ? '<div class="tablewrap"><table><thead><tr>' +
        columns.map((c) => '<th>' + html(c) + '</th>').join('') +
        '</tr></thead><tbody>' +
        rows.map((r) => '<tr>' + r.map((c) => '<td>' + html(c) + '</td>').join('') + '</tr>').join('') +
        '</tbody></table></div>'
      : '<p>Sin registros.</p>') +
    '</section>'
  );
}
function input(name, label, type = 'text', value = '') {
  return (
    '<label>' +
    html(label) +
    '<input required name="' +
    name +
    '" type="' +
    type +
    '" value="' +
    html(value) +
    '" ' +
    (type === 'password'
      ? 'minlength="12" autocomplete="new-password"'
      : type === 'number'
        ? 'step="any"'
        : '') +
    '></label>'
  );
}
function select(name, label, options) {
  return (
    '<label>' +
    html(label) +
    '<select required name="' +
    name +
    '"><option value="">Seleccionar</option>' +
    options.map(([v, l]) => '<option value="' + html(v) + '">' + html(l) + '</option>').join('') +
    '</select></label>'
  );
}
function form(id, title, fields, action = 'Guardar') {
  if (me.role !== 'ADMIN') return '';
  return (
    '<form class="panel" id="' +
    id +
    '"><h2>' +
    title +
    '</h2>' +
    fields +
    '<button class="btn primary">' +
    action +
    '</button></form>'
  );
}
function hook(id, submit) {
  const form = el(id);
  if (!form) return;
  form.onsubmit = async (e) => {
    e.preventDefault();
    const btn = form.querySelector('button[type=submit],button:not([type])');
    btn.disabled = true;
    try {
      await submit(Object.fromEntries(new FormData(form)));
      notice('Operación confirmada.');
      await render();
    } catch (error) {
      notice(error.message);
    } finally {
      btn.disabled = false;
    }
  };
}
const roles = () =>
  select('role', 'Permisos', [
    ['ADMIN', 'Administrar'],
    ['SUPERVISOR', 'Solo lectura'],
  ]);
const active = () =>
  select('active', 'Acceso', [
    ['1', 'Habilitado'],
    ['0', 'Suspendido'],
  ]);
const account = () =>
  input('username', 'Usuario') + input('password', 'Contraseña de 12 caracteres o más', 'password');
const status = () =>
  select('status', 'Estado', [
    ['ACTIVE', 'Activo'],
    ['INACTIVE', 'Inactivo'],
    ['MAINTENANCE', 'En mantenimiento'],
  ]);
const times = (a, b) => input(a, 'Desde', 'datetime-local') + input(b, 'Hasta', 'datetime-local');
const iso = (value) => new Date(value).toISOString();
const post = (url, data) => api(url, 'POST', data);
const modify = (url, data) => api(url, 'PATCH', data);
async function render() {
  const version = ++renderVersion;
  const body = el('work');
  const lab = view === 'Laboratorio';
  el('lab').hidden = !lab;
  body.replaceChildren();
  document
    .querySelectorAll('#navigation button')
    .forEach((b) => b.setAttribute('aria-pressed', String(b.textContent === view)));
  if (lab) {
    await loadAll();
    return;
  }
  body.textContent = 'Consultando…';
  const mount = (content) => {
    if (version !== renderVersion) throw Error('Vista actualizada');
    body.innerHTML = content;
  };
  const territory = '/territories/' + me.ubigeo + '/sectors';
  try {
    if (view === 'Jornadas') {
      const shifts = await api('/admin/shifts');
      const live = shifts.filter((s) => s.status !== 'FINISHED');
      mount(
        '<div class="stats">' +
          [
            ['En curso', live.filter((s) => s.status === 'ACTIVE').length],
            ['En pausa', live.filter((s) => s.status === 'PAUSED').length],
            ['Paradas realizadas', shifts.reduce((n, s) => n + s.completed, 0)],
            ['Jornadas consultadas', shifts.length],
          ]
            .map(
              ([label, v]) =>
                '<div class="stat"><small>' + label + '</small><strong>' + v + '</strong></div>',
            )
            .join('') +
          '</div>' +
          table(
            'Últimas 100 jornadas',
            [
              'Unidad',
              'Conductor',
              'Ruta',
              'Estado',
              'Paradas',
              'Inicio',
              'Fin',
              'Última posición',
              'Fecha GPS',
            ],
            shifts.map((s) => [
              s.code,
              s.display_name,
              s.name,
              { ACTIVE: 'En curso', PAUSED: 'En pausa', FINISHED: 'Finalizada' }[s.status],
              s.completed + ' / ' + s.total,
              date(s.started_at),
              date(s.finished_at),
              s.position ? s.position.latitude + ', ' + s.position.longitude : '—',
              date(s.recorded_at),
            ]),
          ) +
          '<button class="btn" id="report">Descargar informe JSON</button>' +
          select(
            'shift',
            'Consultar eventos de jornada',
            shifts.map((s) => [s.id, s.code + ' · ' + date(s.started_at)]),
          ) +
          '<div id="events"></div>',
      );
      el('report').onclick = () =>
        download(
          new Blob([JSON.stringify(shifts, null, 2)], { type: 'application/json' }),
          'jornadas.json',
        );
      body.querySelector('select').onchange = async (e) => {
        if (!e.target.value) {
          el('events').replaceChildren();
          return;
        }
        try {
          const events = await api('/admin/shifts/' + e.target.value + '/events');
          if (version === renderVersion)
            el('events').innerHTML = table(
              'Eventos recientes',
              ['Hora', 'Tipo', 'Detalle'],
              events.map((x) => [date(x.recorded_at), x.event_type, JSON.stringify(x.payload)]),
            );
        } catch (err) {
          notice(err.message);
        }
      };
    } else if (view === 'Municipio') {
      const users = await api('/admin/users');
      mount(
        form(
          'config',
          'Municipio',
          input('name', 'Nombre', 'text', me.municipality) +
            input('contact', 'Contacto público', 'text', me.contact || ''),
        ) +
          table(
            'Personal municipal',
            ['Nombre', 'Rol', 'Acceso'],
            users.map((u) => [u.username, u.role, u.active ? 'Activo' : 'Suspendido']),
          ) +
          form('add', 'Crear usuario', account() + roles()) +
          form(
            'access',
            'Cambiar acceso',
            select(
              'id',
              'Usuario',
              users.filter((u) => u.id !== me.id).map((u) => [u.id, u.username]),
            ) +
              roles() +
              active(),
          ),
      );
      hook('config', async (data) => {
        await modify('/admin/municipality', data);
        me = await api('/admin/me');
        el('city').textContent = me.municipality;
      });
      hook('add', (data) => post('/admin/users', data));
      hook('access', ({ id, role, active }) =>
        modify('/admin/users/' + id, { role, active: active === '1' }),
      );
    } else if (view === 'Flota') {
      const [drivers, fleet] = await Promise.all([api('/admin/drivers'), api('/vehicles?limit=100')]);
      const driver = () =>
        select(
          'id',
          'Conductor',
          drivers.map((d) => [d.id, d.display_name + ' · ' + d.username]),
        );
      mount(
        table(
          'Conductores',
          ['Nombre', 'Cuenta', 'Vehículo', 'Acceso'],
          drivers.map((d) => [
            d.display_name,
            d.username,
            d.code,
            d.is_active ? 'Activo' : 'Suspendido',
          ]),
        ) +
          form('person', 'Alta de conductor', input('display_name', 'Nombre completo') + account()) +
          form('change', 'Acceso del conductor', driver() + active()) +
          table(
            'Vehículos',
            ['Código', 'Tipo', 'Estado', 'Procedencia'],
            fleet.map((v) => [v.code, v.vehicle_type, v.status, v.data_class]),
          ) +
          form(
            'vehicle',
            'Registrar vehículo observado',
            input('code', 'Código') + input('vehicle_type', 'Tipo') + status(),
          ) +
          form(
            'state',
            'Cambiar estado',
            select(
              'id',
              'Vehículo',
              fleet.map((v) => [v.id, v.code]),
            ) + status(),
          ) +
          form(
            'assign',
            'Asignación',
            driver() +
              select('vehicle', 'Unidad', [
                ['none', 'Retirar asignación'],
                ...fleet
                  .filter((v) => v.status === 'ACTIVE' && v.data_class === 'OBSERVED')
                  .map((v) => [v.id, v.code]),
              ]),
          ),
      );
      hook('person', (data) => post('/admin/drivers', data));
      hook('change', ({ id, active }) => modify('/admin/drivers/' + id, { active: active === '1' }));
      hook('vehicle', (data) =>
        post('/vehicles', { ...data, tenant_id: me.tenant_id, data_class: 'OBSERVED' }),
      );
      hook('state', ({ id, status }) => modify('/vehicles/' + id, { status }));
      hook('assign', ({ id, vehicle }) =>
        api('/admin/drivers/' + id + '/assignment', 'PUT', {
          vehicle_id: vehicle === 'none' ? null : vehicle,
        }),
      );
    } else if (view === 'Territorio') {
      const sectors = await api(territory);
      const points = (
        await Promise.all(
          sectors.map(async (s) =>
            (await api(territory + '/' + s.id + '/collection-points')).map((p) => ({
              ...p,
              sector: s.name,
            })),
          ),
        )
      )
        .flat()
        .filter((p) => !p.is_synthetic);
      mount(
        table(
          'Sectores',
          ['Sector', 'Geometría'],
          sectors.map((s) => [s.name, s.geometry.type]),
        ) +
          form(
            'sector',
            'Nuevo sector',
            input('name', 'Nombre') +
              '<label>Polígono GeoJSON en WGS84<textarea name="geometry" required></textarea></label>',
          ) +
          table(
            'Puntos operativos',
            ['Sector', 'Tipo', 'Longitud, latitud'],
            points.map((p) => [p.sector, p.node_type, p.location.coordinates.join(', ')]),
          ) +
          form(
            'point',
            'Punto de recolección',
            select(
              'id',
              'Sector',
              sectors.map((s) => [s.id, s.name]),
            ) +
              input('node_type', 'Tipo de punto') +
              input('lon', 'Longitud', 'number') +
              input('lat', 'Latitud', 'number'),
          ) +
          form(
            'route',
            'Crear ruta',
            input('name', 'Nombre') +
              '<fieldset><legend>Numera las paradas en el orden de visita. Deja vacías las que no correspondan.</legend>' +
              points
                .map(
                  (p) =>
                    '<label>' +
                    html(p.sector + ' · ' + p.node_type + ' · ' + p.location.coordinates.join(', ')) +
                    '<input type="number" min="1" name="' +
                    html(p.id) +
                    '"></label>',
                )
                .join('') +
              '</fieldset>',
          ),
      );
      hook('sector', ({ name, geometry }) => post(territory, { name, geometry: JSON.parse(geometry) }));
      hook('point', ({ id, node_type, lon, lat }) =>
        post(territory + '/' + id + '/collection-points', {
          node_type,
          location: { type: 'Point', coordinates: [+lon, +lat] },
          is_synthetic: false,
        }),
      );
      hook('route', ({ name, ...order }) => {
        const chosen = Object.entries(order)
          .filter(([, v]) => v)
          .sort((a, b) => a[1] - b[1]);
        if (!chosen.length || new Set(chosen.map(([, n]) => +n)).size !== chosen.length)
          throw Error('Elige al menos una parada y usa una posición distinta para cada una.');
        return post('/admin/routes', { name, point_ids: chosen.map(([id]) => id) });
      });
    } else if (view === 'Calendario') {
      const [sectors, fleet, routes, calendar, notices] = await Promise.all([
        api(territory),
        api('/vehicles?limit=100'),
        api('/admin/routes'),
        api('/admin/calendar'),
        api('/admin/notices'),
      ]);
      const sector = () =>
        select(
          'sector_id',
          'Sector',
          sectors.map((s) => [s.id, s.name]),
        );
      const service = (forCancel = false) =>
        select(
          'id',
          'Servicio',
          calendar
            .filter(
              (c) =>
                !c.cancelled &&
                (forCancel
                  ? !c.shift_status
                  : c.shift_status !== 'FINISHED' && Date.parse(c.ends_at) > Date.now()),
            )
            .map((c) => [c.id, c.name + ' · ' + c.code + ' · ' + date(c.starts_at)]),
        );
      mount(
        table(
          'Programación en hora local',
          ['Ruta', 'Unidad', 'Inicio', 'Fin', 'Estado'],
          calendar.map((c) => [
            c.name,
            c.code,
            date(c.starts_at),
            date(c.ends_at),
            c.cancelled
              ? 'Cancelado'
              : { ACTIVE: 'En recorrido', PAUSED: 'En pausa', FINISHED: 'Finalizado' }[
                  c.shift_status
                ] || (Date.parse(c.ends_at) <= Date.now() ? 'Sin confirmación' : 'Programado'),
          ]),
        ) +
          form(
            'calendar',
            'Programar servicio',
            select(
              'route_id',
              'Ruta',
              routes.map((r) => [r.id, r.name + ' · ' + r.point_ids.length + ' paradas']),
            ) +
              select(
                'vehicle_id',
                'Vehículo',
                fleet
                  .filter((v) => v.status === 'ACTIVE' && v.data_class === 'OBSERVED')
                  .map((v) => [v.id, v.code]),
              ) +
              times('starts_at', 'ends_at'),
          ) +
          form(
            'estimate',
            'Ventana estimada municipal',
            service() + sector() + times('earliest', 'latest'),
            'Publicar estimación',
          ) +
          form(
            'notice',
            'Aviso público',
            sector() +
              input('message', 'Mensaje para el vecindario') +
              input('expires_at', 'Vigente hasta', 'datetime-local'),
            'Publicar aviso',
          ) +
          table(
            'Ventanas publicadas',
            ['Ruta', 'Sector', 'Desde', 'Hasta'],
            calendar
              .filter((c) => !c.cancelled)
              .flatMap((c) =>
                c.windows.map((w) => [c.name, w.sector, date(w.earliest), date(w.latest)]),
              ),
          ) +
          table(
            'Avisos vigentes',
            ['Sector', 'Mensaje', 'Hasta'],
            notices.map((n) => [n.sector, n.message, date(n.expires_at)]),
          ) +
          (notices.length
            ? form(
                'withdraw',
                'Retirar aviso',
                select(
                  'id',
                  'Aviso vigente',
                  notices.map((n) => [n.id, n.sector + ' · ' + n.message]),
                ),
                'Retirar publicación',
              )
            : '') +
          form('cancel', 'Cancelar servicio sin iniciar', service(true), 'Cancelar servicio'),
      );
      hook('calendar', (d) =>
        post('/admin/calendar', { ...d, starts_at: iso(d.starts_at), ends_at: iso(d.ends_at) }),
      );
      hook('estimate', ({ id, sector_id, earliest, latest }) =>
        api('/admin/calendar/' + id + '/estimate', 'PUT', {
          sector_id,
          earliest: iso(earliest),
          latest: iso(latest),
        }),
      );
      hook('notice', (d) => post('/admin/notices', { ...d, expires_at: iso(d.expires_at) }));
      hook('withdraw', ({ id }) => post('/admin/notices/' + id + '/withdraw', {}));
      hook('cancel', ({ id }) => post('/admin/calendar/' + id + '/cancel', {}));
    } else if (view === 'Incidencias') {
      const incidents = await api('/admin/incidents');
      mount(
        table(
          'Incidencias',
          ['Fecha', 'Tipo', 'Detalle', 'Resolución'],
          incidents.map((i) => [
            date(i.recorded_at),
            i.payload.incident_type,
            i.payload.description,
            i.resolution || 'Pendiente',
          ]),
        ) +
          form(
            'resolve',
            'Resolver incidencia',
            select(
              'id',
              'Incidencia',
              incidents
                .filter((i) => !i.resolved_at)
                .map((i) => [i.event_id, date(i.recorded_at) + ' · ' + i.payload.description]),
            ) + input('resolution', 'Medida adoptada'),
            'Resolver',
          ),
      );
      hook('resolve', ({ id, resolution }) =>
        post('/admin/incidents/' + id + '/resolve', { resolution }),
      );
    } else if (view === 'Actividad') {
      const log = await api('/admin/audit');
      mount(
        table(
          'Actividad reciente',
          ['Hora', 'Operación', 'Identificador del responsable'],
          log.map((x) => [date(x.recorded_at), x.action, x.actor]),
        ),
      );
    }
  } catch (error) {
    if (version === renderVersion) {
      notice(error.message);
      body.textContent = 'Consulta no disponible. Vuelve a actualizar.';
    }
  }
}
function download(blob, filename) {
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = filename;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
el('login').onsubmit = async (e) => {
  e.preventDefault();
  const form = e.target;
  form.querySelector('button').disabled = true;
  try {
    const result = await post('/auth/admin/login', Object.fromEntries(new FormData(form)));
    token = result.access_token;
    me = await api('/admin/me');
    expiry = setTimeout(
      () => {
        lock();
        notice('Sesión vencida.');
      },
      Math.max(0, Date.parse(result.expires_at) - Date.now()),
    );
    form.reset();
    form.hidden = true;
    el('portal').hidden = false;
    el('city').textContent = me.municipality;
    el('who').textContent = me.username + ' · ' + me.role;
    view = 'Jornadas';
    el('navigation').replaceChildren();
    for (const title of [
      'Jornadas',
      'Incidencias',
      'Flota',
      'Territorio',
      'Calendario',
      'Actividad',
      'Municipio',
      'Laboratorio',
    ]) {
      if (me.role !== 'ADMIN' && title === 'Municipio') continue;
      const btn = document.createElement('button');
      btn.className = 'btn';
      btn.textContent = title;
      btn.onclick = () => {
        view = title;
        notice('');
        void render();
      };
      el('navigation').append(btn);
    }
    for (const id of ['runEval', 'runOptimizer', 'runSimops', 'runSimcore'])
      el(id).disabled = me.role !== 'ADMIN';
    notice('');
    await render();
  } catch (err) {
    lock();
    notice(err.message);
  } finally {
    form.querySelector('button').disabled = false;
  }
};
el('logout').onclick = async () => {
  try {
    await post('/auth/admin/logout', {});
    notice('Sesión cerrada.');
  } catch {
    notice('Sesión local cerrada. No se pudo confirmar la revocación.');
  } finally {
    lock();
  }
};
el('reload').onclick = () => void render();
el('lab').addEventListener('click', async (event) => {
  const a = event.target.closest("a[href^='/api/v1/platform/']");
  if (!a) return;
  event.preventDefault();
  try {
    const res = await authorized(a.href);
    if (!res.ok) throw Error('Archivo no disponible.');
    download(
      await res.blob(),
      new URL(a.href).searchParams.get('path')?.split('/').pop() || 'consulta.json',
    );
  } catch (err) {
    notice(err.message);
  }
});
