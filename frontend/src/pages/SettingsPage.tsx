import { useEffect, useState } from 'react';
import { Bot, CheckCircle2 } from 'lucide-react';
import { apiFetch } from '@/services/workflowApi';
import { useAuthStore } from '@/store/authStore';

export function SettingsPage() {
  const user = useAuthStore((s) => s.user);
  const [provider, setProvider] = useState<'fake' | 'gemini' | 'openai'>('fake');
  const [apiKey, setApiKey] = useState('');
  const [configured, setConfigured] = useState(false);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  useEffect(() => {
    void apiFetch<{ provider: 'fake' | 'gemini' | 'openai'; configured: boolean }>('/api/ai/config')
      .then((res) => {
        setProvider(res.provider);
        setConfigured(res.configured);
      })
      .catch(() => {});
  }, []);

  const handleSaveAI = async (e: React.FormEvent) => {
    e.preventDefault();
    setStatusMsg(null);
    const res = await apiFetch<{ provider: 'fake' | 'gemini' | 'openai'; configured: boolean }>('/api/ai/config', {
      method: 'POST',
      body: JSON.stringify({ provider, api_key: apiKey.trim() || undefined }),
    });
    setProvider(res.provider);
    setConfigured(res.configured);
    setApiKey('');
    setStatusMsg(`AI provider set to ${res.provider.toUpperCase()} (${res.configured ? 'ready' : 'missing API key'}).`);
  };

  return (
    <div className="max-w-2xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">User Settings</h1>
        <p className="text-sm text-slate-500">Account profile and real AI provider configuration.</p>
      </div>

      <div className="space-y-4 rounded-xl border border-slate-200 bg-white p-6">
        <div>
          <div className="text-xs font-medium text-slate-500">Full Name</div>
          <div className="mt-1 text-sm font-semibold text-slate-900">{user?.full_name || 'Not set'}</div>
        </div>
        <div>
          <div className="text-xs font-medium text-slate-500">Email</div>
          <div className="mt-1 text-sm font-semibold text-slate-900">{user?.email}</div>
        </div>
        <div>
          <div className="text-xs font-medium text-slate-500">Timezone</div>
          <div className="mt-1 text-sm font-semibold text-slate-900">{user?.timezone || 'UTC'}</div>
        </div>
      </div>

      <form onSubmit={handleSaveAI} className="space-y-4 rounded-xl border border-slate-200 bg-white p-6">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Bot className="h-5 w-5 text-indigo-600" />
            <h2 className="text-base font-bold text-slate-900">AI Model Provider</h2>
          </div>
          {configured && (
            <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-medium text-emerald-700">
              <CheckCircle2 className="h-3.5 w-3.5" /> {provider.toUpperCase()} active
            </span>
          )}
        </div>

        <div>
          <label className="mb-1 block text-xs font-medium text-slate-700">Provider</label>
          <select
            value={provider}
            onChange={(e) => setProvider(e.target.value as 'fake' | 'gemini' | 'openai')}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          >
            <option value="gemini">Google Gemini (Real AI)</option>
            <option value="openai">OpenAI (Real AI)</option>
            <option value="fake">Offline / Local Rule Engine (Testing)</option>
          </select>
        </div>

        {provider !== 'fake' && (
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">
              {provider === 'gemini' ? 'Gemini API Key' : 'OpenAI API Key'}
            </label>
            <input
              type="password"
              value={apiKey}
              onChange={(e) => setApiKey(e.target.value)}
              placeholder="Paste API key (stored server-side only)"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
        )}

        {statusMsg && (
          <div className="rounded-lg border border-indigo-200 bg-indigo-50 px-3 py-2 text-xs text-indigo-800">
            {statusMsg}
          </div>
        )}

        <button
          type="submit"
          className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
        >
          Save AI Configuration
        </button>
      </form>
    </div>
  );
}
