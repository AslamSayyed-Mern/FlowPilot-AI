import { useEffect, useState } from 'react';
import { CheckCircle2, Plug, RefreshCw, Trash2, X } from 'lucide-react';
import { apiFetch } from '@/services/workflowApi';

interface IntegrationCatalogItem {
  provider_key: string;
  display_name: string;
  auth_type: string;
  description: string;
  supported_actions: string[];
}

interface UserConnectionItem {
  id: string;
  provider: string;
  account_label: string;
  status: string;
  metadata?: { mode?: string };
  last_tested_at: string | null;
}

export function IntegrationsPage() {
  const [catalog, setCatalog] = useState<IntegrationCatalogItem[]>([]);
  const [connections, setConnections] = useState<UserConnectionItem[]>([]);
  const [connecting, setConnecting] = useState<IntegrationCatalogItem | null>(null);
  const [accountLabel, setAccountLabel] = useState('default');
  const [tokenInput, setTokenInput] = useState('');
  const [chatIdInput, setChatIdInput] = useState('');
  const [useMock, setUseMock] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  const load = async () => {
    const [cat, conns] = await Promise.all([
      apiFetch<IntegrationCatalogItem[]>('/api/integrations'),
      apiFetch<UserConnectionItem[]>('/api/integrations/connections'),
    ]);
    setCatalog(cat);
    setConnections(conns);
  };

  useEffect(() => {
    void load();
  }, []);

  const handleOpenConnect = (item: IntegrationCatalogItem) => {
    setConnecting(item);
    setAccountLabel('default');
    setTokenInput('');
    setChatIdInput('');
    setUseMock(false);
  };

  const handleSubmitConnect = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!connecting) return;
    setMessage(null);

    let credentials: Record<string, unknown> = { mock: true };
    if (!useMock) {
      if (connecting.provider_key === 'telegram') {
        credentials = { bot_token: tokenInput.trim(), default_chat_id: chatIdInput.trim() };
      } else if (connecting.auth_type === 'oauth2') {
        credentials = { access_token: tokenInput.trim(), email: accountLabel.trim() };
      } else {
        credentials = { signing_secret: tokenInput.trim() };
      }
    }

    await apiFetch(`/api/integrations/${connecting.provider_key}/connect`, {
      method: 'POST',
      body: JSON.stringify({ account_label: accountLabel.trim() || 'default', credentials }),
    });
    setMessage(`Connected ${connecting.display_name} (${useMock ? 'mock mode' : 'live credentials'}).`);
    setConnecting(null);
    await load();
  };

  const handleTest = async (id: string) => {
    try {
      const res = await apiFetch<{ ok: boolean; mode: string }>(`/api/integrations/connections/${id}/test`, {
        method: 'POST',
      });
      setMessage(res.ok ? `Connection healthy (${res.mode} mode).` : 'Connection test failed.');
    } catch (err) {
      setMessage(err instanceof Error ? err.message : 'Connection test failed.');
    }
    await load();
  };

  const handleDisconnect = async (id: string) => {
    await apiFetch(`/api/integrations/connections/${id}`, { method: 'DELETE' });
    await load();
  };

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Integrations</h1>
        <p className="text-sm text-slate-500">
          Connect real external accounts (Telegram Bot, Google OAuth token, Webhooks). Credentials are encrypted server-side.
        </p>
      </div>

      {message && (
        <div className="rounded-lg border border-indigo-200 bg-indigo-50 px-4 py-2.5 text-sm text-indigo-800">
          {message}
        </div>
      )}

      {connecting && (
        <form onSubmit={handleSubmitConnect} className="space-y-4 rounded-xl border border-indigo-200 bg-white p-6 shadow-sm">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-bold text-slate-900">Connect {connecting.display_name}</h2>
            <button type="button" onClick={() => setConnecting(null)} className="text-slate-400 hover:text-slate-600">
              <X className="h-4 w-4" />
            </button>
          </div>

          <label className="flex items-center gap-2 text-xs font-medium text-slate-700">
            <input type="checkbox" checked={useMock} onChange={(e) => setUseMock(e.target.checked)} />
            Use Mock/Sandbox Mode (for local testing without real credentials)
          </label>

          {!useMock && (
            <>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">Account Label</label>
                <input
                  value={accountLabel}
                  onChange={(e) => setAccountLabel(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  placeholder="e.g. work@gmail.com or main-bot"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  {connecting.provider_key === 'telegram'
                    ? 'Telegram Bot Token'
                    : connecting.auth_type === 'oauth2'
                      ? 'Google OAuth2 Access Token'
                      : 'HMAC Signing Secret'}
                </label>
                <input
                  type="password"
                  required
                  value={tokenInput}
                  onChange={(e) => setTokenInput(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  placeholder="Paste token/secret"
                />
              </div>
              {connecting.provider_key === 'telegram' && (
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">Default Chat ID</label>
                  <input
                    value={chatIdInput}
                    onChange={(e) => setChatIdInput(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                    placeholder="e.g. 123456789"
                  />
                </div>
              )}
            </>
          )}

          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setConnecting(null)} className="rounded-lg border border-slate-200 px-4 py-2 text-xs font-semibold text-slate-700">
              Cancel
            </button>
            <button type="submit" className="rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700">
              Save Encrypted Connection
            </button>
          </div>
        </form>
      )}

      <section className="space-y-3">
        <h2 className="text-base font-semibold text-slate-800">Connected Accounts</h2>
        {connections.length === 0 ? (
          <div className="rounded-xl border border-dashed border-slate-300 bg-white p-6 text-sm text-slate-500">
            No integrations connected yet. Connect one from the marketplace below.
          </div>
        ) : (
          <div className="grid gap-3 md:grid-cols-2">
            {connections.map((c) => (
              <div key={c.id} className="flex items-center justify-between rounded-xl border border-slate-200 bg-white p-4">
                <div>
                  <div className="flex items-center gap-2 font-semibold text-slate-900">
                    <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                    {c.provider} ({c.account_label})
                  </div>
                  <div className="text-xs text-slate-500">
                    Status: {c.status} · Mode: {c.metadata?.mode || 'live'}
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <button
                    onClick={() => handleTest(c.id)}
                    className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                  >
                    <RefreshCw className="h-3.5 w-3.5" /> Test
                  </button>
                  <button
                    onClick={() => handleDisconnect(c.id)}
                    className="inline-flex items-center gap-1 rounded-lg border border-red-200 px-2.5 py-1.5 text-xs font-medium text-red-600 hover:bg-red-50"
                  >
                    <Trash2 className="h-3.5 w-3.5" /> Disconnect
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      <section className="space-y-3">
        <h2 className="text-base font-semibold text-slate-800">Integration Marketplace</h2>
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {catalog.map((item) => (
            <div key={item.provider_key} className="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-5">
              <div>
                <div className="flex items-center justify-between">
                  <h3 className="font-semibold text-slate-900">{item.display_name}</h3>
                  <span className="rounded bg-slate-100 px-2 py-0.5 text-[10px] font-semibold uppercase text-slate-600">
                    {item.auth_type}
                  </span>
                </div>
                <p className="mt-1.5 text-xs text-slate-500">{item.description}</p>
              </div>
              <button
                onClick={() => handleOpenConnect(item)}
                className="mt-4 inline-flex items-center justify-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
              >
                <Plug className="h-3.5 w-3.5" /> Configure &amp; Connect
              </button>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
