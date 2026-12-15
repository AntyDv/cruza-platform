import { useEffect } from 'react';
import L from 'leaflet';
import { Circle, MapContainer, Marker, TileLayer, ZoomControl, useMap } from 'react-leaflet';

import 'leaflet/dist/leaflet.css';
import { APPROXIMATE_LOCATION_ACCURACY_METERS, type Coordinates } from '../lib/types';

const INITIAL_CENTER: [number, number] = [-13.1588, -74.2239];

const userLocationIcon = L.divIcon({
  className: 'cruza-user-location-icon',
  html: '<span class="cruza-user-location-halo"></span><span class="cruza-user-location-dot"></span>',
  iconSize: [36, 36],
  iconAnchor: [18, 18],
});

function getZoomForAccuracy(accuracy: number): number {
  return Math.max(5, Math.min(16, 12 + Math.log2(1000 / accuracy)));
}

function Recenter({
  position,
  accuracy,
  recenterRequest,
}: {
  position: Coordinates | null;
  accuracy: number | null;
  recenterRequest: number;
}) {
  const map = useMap();

  useEffect(() => {
    if (!position) return;

    map.flyTo([position.lat, position.lng], getZoomForAccuracy(accuracy ?? 1000), {
      animate: !window.matchMedia('(prefers-reduced-motion: reduce)').matches,
      duration: 0.9,
    });
  }, [position, accuracy, recenterRequest, map]);

  return null;
}

export default function MapView({
  userPosition,
  accuracy,
  recenterRequest,
}: {
  userPosition: Coordinates | null;
  accuracy: number | null;
  recenterRequest: number;
}) {
  return (
    <MapContainer
      center={INITIAL_CENTER}
      zoom={14}
      minZoom={4}
      maxZoom={16}
      scrollWheelZoom
      zoomControl={false}
      className="cruza-map"
    >
      <TileLayer
        attribution='Tiles &copy; <a href="https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer" title="Esri, DeLorme, NAVTEQ, TomTom, Intermap, iPC, USGS, FAO, NPS, NRCAN, GeoBase, Kadaster NL, Ordnance Survey, Esri Japan, METI, Esri China (Hong Kong), and the GIS User Community">Esri and data contributors</a>'
        url="https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}"
        maxZoom={16}
      />

      <ZoomControl position="bottomright" />

      <Recenter position={userPosition} accuracy={accuracy} recenterRequest={recenterRequest} />

      {userPosition && (
        <>
          {accuracy !== null && accuracy > 0 && (
            <Circle
              center={[userPosition.lat, userPosition.lng]}
              radius={accuracy}
              pathOptions={{
                color: '#3974f5',
                weight: 1.25,
                fillColor: '#3974f5',
                fillOpacity: 0.045,
              }}
            />
          )}
          <Marker
            position={[userPosition.lat, userPosition.lng]}
            icon={userLocationIcon}
            title={
              accuracy !== null && accuracy > APPROXIMATE_LOCATION_ACCURACY_METERS
                ? 'Ubicación aproximada'
                : 'Tu posición GPS'
            }
            alt="Tu ubicación reportada por GPS"
          />
        </>
      )}
    </MapContainer>
  );
}
