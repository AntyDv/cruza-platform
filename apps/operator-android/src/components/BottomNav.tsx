import React from 'react';
import { Truck, Navigation, MapPin, MoreHorizontal } from 'lucide-react';
import type { TabType } from '../types';

interface BottomNavProps {
  activeTab: TabType;
  onTabChange: (tab: TabType) => void;
  pendingCount?: number;
}

export const BottomNav: React.FC<BottomNavProps> = ({ activeTab, onTabChange, pendingCount = 0 }) => {
  const tabs: { id: TabType; label: string; icon: React.ReactNode }[] = [
    { id: 'jornada', label: 'Jornada', icon: <Truck size={22} /> },
    { id: 'ruta', label: 'Ruta', icon: <Navigation size={22} /> },
    { id: 'paradas', label: 'Paradas', icon: <MapPin size={22} /> },
    { id: 'mas', label: 'Más', icon: <MoreHorizontal size={22} /> },
  ];

  return (
    <nav
      style={{
        paddingBottom: 'calc(var(--sab) + 8px)',
        paddingTop: '8px',
        paddingLeft: '12px',
        paddingRight: '12px',
        background: 'linear-gradient(180deg, rgba(15, 24, 46, 0.92) 0%, rgba(7, 12, 24, 0.98) 100%)',
        borderTop: '1px solid var(--border-subtle)',
        position: 'fixed',
        bottom: 0,
        left: 0,
        right: 0,
        zIndex: 50,
        backdropFilter: 'blur(16px)',
        WebkitBackdropFilter: 'blur(16px)',
      }}
    >
      <div style={{ display: 'flex', justifyContent: 'space-around', alignItems: 'center' }}>
        {tabs.map((tab) => {
          const isActive = activeTab === tab.id;
          return (
            <button
              key={tab.id}
              onClick={() => onTabChange(tab.id)}
              style={{
                flex: 1,
                display: 'flex',
                flexDirection: 'column',
                alignItems: 'center',
                justifyContent: 'center',
                gap: '4px',
                minHeight: '50px',
                padding: '6px 0',
                background: 'transparent',
                border: 'none',
                color: isActive ? 'var(--accent-cyan)' : 'var(--text-muted)',
                cursor: 'pointer',
                position: 'relative',
                transition: 'color 0.15s ease, transform 0.1s ease',
              }}
            >
              <div
                style={{
                  position: 'relative',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  padding: '4px 14px',
                  borderRadius: '16px',
                  background: isActive ? 'var(--accent-cyan-glow)' : 'transparent',
                  border: isActive ? '1px solid rgba(0, 240, 255, 0.3)' : '1px solid transparent',
                  transition: 'all 0.2s ease',
                }}
              >
                {tab.icon}

                {/* Badge for pending items on 'mas' tab */}
                {tab.id === 'mas' && pendingCount > 0 && (
                  <span
                    style={{
                      position: 'absolute',
                      top: '-2px',
                      right: '4px',
                      width: '18px',
                      height: '18px',
                      borderRadius: '50%',
                      background: 'var(--status-warning)',
                      color: '#070c18',
                      fontSize: '10px',
                      fontWeight: 800,
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                    }}
                  >
                    {pendingCount > 9 ? '9+' : pendingCount}
                  </span>
                )}
              </div>

              <span
                style={{
                  fontSize: '11px',
                  fontWeight: isActive ? 700 : 500,
                  letterSpacing: '0.2px',
                }}
              >
                {tab.label}
              </span>
            </button>
          );
        })}
      </div>
    </nav>
  );
};
