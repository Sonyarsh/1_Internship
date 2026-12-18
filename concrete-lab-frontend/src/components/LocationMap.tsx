import React, { useMemo } from 'react';
import { MapContainer, TileLayer, Marker, Popup } from 'react-leaflet';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';

interface LocationMapProps {
    lat: number;
    lng: number;
    title?: string;
    address: string;
    zoom?: number;
    darkTheme?: boolean;
}

export const LocationMap: React.FC<LocationMapProps> = ({
    lat,
    lng,
    title = 'Наш офис',
    address,
    zoom = 16,
    darkTheme = false,
}) => {
    const customIcon = useMemo(() => {
        const pinColor = darkTheme ? '#38bdf8' : '#2563eb';
        const innerColor = '#ffffff';

        return L.divIcon({
            className: 'custom-svg-marker',
            html: `
        <div style="
          position: relative;
          width: 36px;
          height: 44px;
          filter: drop-shadow(0 4px 6px rgba(0, 0, 0, 0.25));
        ">
          <svg viewBox="0 0 24 24" width="36" height="44" fill="none" xmlns="http://www.w3.org/2000/svg">
            <path d="M12 2C7.58 2 4 5.58 4 10c0 5.25 7 12 8 12s8-6.75 8-12c0-4.42-3.58-8-8-8z" fill="${pinColor}"/>
            <circle cx="12" cy="10" r="3.5" fill="${innerColor}"/>
          </svg>
        </div>
      `,
            iconSize: [36, 44],
            iconAnchor: [18, 44],
            popupAnchor: [0, -40],
        });
    }, [darkTheme]);

    const yandexUrl = `https://yandex.ru/maps/?rtext=~${lat},${lng}&rtt=auto`;
    const googleUrl = `https://www.google.com/maps/dir/?api=1&destination=${lat},${lng}`;
    const dgisUrl = `https://2gis.ru/directions/points/%7C${lng}%2C${lat}`;

    const tileUrl = 'https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png';

    const buttonStyle: React.CSSProperties = {
        display: 'inline-flex',
        alignItems: 'center',
        justifyContent: 'center',
        padding: '8px 14px',
        borderRadius: '8px',
        fontSize: '14px',
        fontWeight: 500,
        textDecoration: 'none',
        transition: 'opacity 0.2s ease',
        border: darkTheme ? '1px solid #334155' : '1px solid #e2e8f0',
        backgroundColor: darkTheme ? '#1e293b' : '#ffffff',
        color: darkTheme ? '#f8fafc' : '#0f172a',
    };

    return (
        <div style={{ width: '100%' }}>
            <div
                style={{
                    width: '100%',
                    height: '380px',
                    borderRadius: '12px',
                    overflow: 'hidden',
                    border: darkTheme ? '1px solid #334155' : '1px solid #e2e8f0',
                }}
            >
                <MapContainer
                    center={[lat, lng]}
                    zoom={zoom}
                    scrollWheelZoom={false}
                    style={{ width: '100%', height: '100%' }}
                >
                    <TileLayer
                        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
                        url={tileUrl}
                    />
                    <Marker position={[lat, lng]} icon={customIcon}>
                        <Popup>
                            <div style={{ lineHeight: 1.4 }}>
                                <strong style={{ display: 'block', marginBottom: '4px' }}>{title}</strong>
                                <span>{address}</span>
                            </div>
                        </Popup>
                    </Marker>
                </MapContainer>
            </div>

            <div
                style={{
                    display: 'flex',
                    flexWrap: 'wrap',
                    alignItems: 'center',
                    gap: '10px',
                    marginTop: '12px',
                }}
            >
                <span style={{ fontSize: '14px', opacity: 0.75, marginRight: '4px' }}>
                    Построить маршрут:
                </span>
                <a href={yandexUrl} target="_blank" rel="noopener noreferrer" style={buttonStyle}>
                    Яндекс.Карты
                </a>
                <a href={dgisUrl} target="_blank" rel="noopener noreferrer" style={buttonStyle}>
                    2ГИС
                </a>
                <a href={googleUrl} target="_blank" rel="noopener noreferrer" style={buttonStyle}>
                    Google Карты
                </a>
            </div>
        </div>
    );
};