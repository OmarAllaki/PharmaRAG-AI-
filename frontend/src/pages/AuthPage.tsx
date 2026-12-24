import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useApp } from '../context/AppContext';
import { apiClient } from '../services/api';

export const AuthPage: React.FC = () => {
  const { user, setSession, logout } = useApp();
  const navigate = useNavigate();

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const res = await apiClient.login({ email, password });
      setSession(res.access_token, res.user);
      navigate('/');
    } catch {
      setError('Identifiants incorrects.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="max-w-md mx-auto px-5 py-10 space-y-5">
      <h1 className="text-xl font-semibold text-neutral-900">Espace utilisateur</h1>

      {user && (
        <div className="bg-white border border-neutral-200 rounded-md p-4 flex items-center justify-between text-xs">
          <div>
            <p className="font-medium text-neutral-900">{user.full_name}</p>
            <p className="text-neutral-500">{user.email}</p>
          </div>
          <button
            type="button"
            onClick={logout}
            className="text-neutral-600 underline underline-offset-4 hover:text-neutral-900"
          >
            Se déconnecter
          </button>
        </div>
      )}

      <form
        onSubmit={handleSubmit}
        className="bg-white border border-neutral-200 rounded-md p-5 space-y-4"
      >
        {error && <p className="text-xs text-red-700">{error}</p>}

        <div>
          <label className="block text-xs font-medium text-neutral-700 mb-1">
            Adresse e-mail
          </label>
          <input
            type="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className="w-full px-3.5 py-2 rounded border border-neutral-300 text-sm focus:outline-none focus:border-neutral-900"
          />
        </div>

        <div>
          <label className="block text-xs font-medium text-neutral-700 mb-1">
            Mot de passe
          </label>
          <input
            type="password"
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="w-full px-3.5 py-2 rounded border border-neutral-300 text-sm focus:outline-none focus:border-neutral-900"
          />
        </div>

        <button
          type="submit"
          disabled={loading}
          className="w-full py-2.5 rounded bg-neutral-900 hover:bg-neutral-800 text-white text-xs font-medium"
        >
          {loading ? 'Connexion...' : 'Se connecter'}
        </button>
      </form>
    </div>
  );
};
