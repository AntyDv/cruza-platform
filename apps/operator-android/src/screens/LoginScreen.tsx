import { useState } from 'react';
import { LockKeyhole, LogIn } from 'lucide-react';

interface LoginScreenProps {
  busy: boolean;
  error: string | null;
  onLogin: (username: string, password: string) => Promise<void>;
}

export function LoginScreen({ busy, error, onLogin }: LoginScreenProps) {
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');

  const submit = (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    void onLogin(username.trim(), password);
  };

  return (
    <section className="glass-panel" style={{ maxWidth: 480, margin: '32px auto', padding: 22 }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 20 }}>
        <div className="login-icon">
          <LockKeyhole size={22} />
        </div>
        <div>
          <h1 style={{ margin: 0, color: '#fff', fontSize: 21 }}>Acceso del conductor</h1>
          <p style={{ margin: '5px 0 0', color: 'var(--text-secondary)', fontSize: 13 }}>
            Inicia sesión para consultar tu unidad y jornada.
          </p>
        </div>
      </div>

      <form onSubmit={submit} style={{ display: 'grid', gap: 14 }}>
        <label className="login-field">
          Usuario
          <input
            autoComplete="username"
            value={username}
            onChange={(event) => setUsername(event.target.value)}
            required
            maxLength={80}
          />
        </label>
        <label className="login-field">
          Contraseña
          <input
            type="password"
            autoComplete="current-password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            required
            maxLength={256}
          />
        </label>

        {error && (
          <p className="login-error" role="alert">
            {error}
          </p>
        )}

        <button className="btn-primary" type="submit" disabled={busy}>
          <LogIn size={18} />
          <span>{busy ? 'Verificando…' : 'Iniciar sesión'}</span>
        </button>
      </form>

      <p style={{ color: 'var(--text-muted)', fontSize: 11, lineHeight: 1.5, margin: '16px 0 0' }}>
        La cuenta debe ser habilitada por el operador de CRUZA. No se crean cuentas desde esta
        aplicación.
      </p>
    </section>
  );
}
