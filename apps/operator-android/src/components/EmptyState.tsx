import React from 'react';
import { Inbox, RotateCw } from 'lucide-react';

interface EmptyStateProps {
  title: string;
  description: string;
  actionLabel?: string;
  onAction?: () => void;
  isLoading?: boolean;
}

export const EmptyState: React.FC<EmptyStateProps> = ({
  title,
  description,
  actionLabel,
  onAction,
  isLoading = false,
}) => {
  return (
    <div
      className="glass-panel"
      style={{
        padding: '32px 20px',
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        justifyContent: 'center',
        textAlign: 'center',
        gap: '14px',
        margin: '12px 0',
      }}
    >
      <div
        style={{
          width: '56px',
          height: '56px',
          borderRadius: '50%',
          background: 'rgba(255, 255, 255, 0.05)',
          border: '1px solid var(--border-subtle)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          color: 'var(--text-muted)',
        }}
      >
        <Inbox size={28} />
      </div>

      <div>
        <h4 style={{ fontSize: '16px', fontWeight: 700, color: '#ffffff', marginBottom: '6px' }}>
          {title}
        </h4>
        <p
          style={{
            fontSize: '13px',
            color: 'var(--text-secondary)',
            maxWidth: '320px',
            lineHeight: '1.4',
          }}
        >
          {description}
        </p>
      </div>

      {actionLabel && onAction && (
        <button
          onClick={onAction}
          disabled={isLoading}
          className="btn-secondary"
          style={{
            width: 'auto',
            minHeight: '40px',
            padding: '8px 18px',
            fontSize: '13px',
            marginTop: '6px',
          }}
        >
          <RotateCw size={14} className={isLoading ? 'spin' : ''} />
          <span>{actionLabel}</span>
        </button>
      )}
    </div>
  );
};
