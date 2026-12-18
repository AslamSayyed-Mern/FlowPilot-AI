import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { AlertCircle, CheckCircle2, Save, Sparkles, Wand2 } from 'lucide-react';
import { aiApi, workflowApi } from '@/services/workflowApi';
import type { AIGenerateResponse } from '@/types/workflow';

const EXAMPLE_PROMPTS = [
  'Whenever I receive an invoice by Gmail, extract the vendor name, invoice number, invoice date, and total amount. Validate the information, add it to Google Sheets, and notify me on Telegram.',
  'When a new lead arrives via webhook, validate email and name, save it to Google Sheets, and notify the sales team on Telegram.',
  'Every day at 9 AM, prepare business metrics, generate an executive summary, request approval, and email the report via Gmail.',
];

export function AICreatorPage() {
  const navigate = useNavigate();
  const [instruction, setInstruction] = useState('');
  const [refineText, setRefineText] = useState('');
  const [result, setResult] = useState<AIGenerateResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleGenerate = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const res = await aiApi.generate(instruction);
      setResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to generate workflow');
    } finally {
      setLoading(false);
    }
  };

  const handleRefine = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!result || !refineText.trim()) return;
    setError(null);
    setLoading(true);
    try {
      const res = await aiApi.refine(result.definition, refineText);
      setResult(res);
      setRefineText('');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to refine workflow');
    } finally {
      setLoading(false);
    }
  };

  const handleSave = async () => {
    if (!result) return;
    setSaving(true);
    setError(null);
    try {
      const saved = await workflowApi.create({
        name: result.definition.name,
        description: result.definition.description,
        definition: result.definition,
      });
      navigate(`/workflows/${saved.id}/edit`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save workflow');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">AI Workflow Creator</h1>
        <p className="text-sm text-slate-500">
          Describe your automation in plain English. FlowPilot AI generates a validated workflow using registered nodes.
        </p>
      </div>

      <form onSubmit={handleGenerate} className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
        <label className="mb-2 block text-sm font-semibold text-slate-800">What would you like to automate?</label>
        <textarea
          rows={4}
          required
          value={instruction}
          onChange={(e) => setInstruction(e.target.value)}
          placeholder="e.g. Whenever I receive an invoice by Gmail, extract vendor, invoice number, date, and total..."
          className="w-full rounded-lg border border-slate-300 p-3 text-sm focus:border-indigo-500 focus:outline-none"
        />

        <div className="mt-3 flex flex-wrap gap-2">
          {EXAMPLE_PROMPTS.map((ex, i) => (
            <button
              key={i}
              type="button"
              onClick={() => setInstruction(ex)}
              className="rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-xs text-slate-600 hover:bg-slate-100"
            >
              Example {i + 1}
            </button>
          ))}
        </div>

        <div className="mt-4 flex justify-end">
          <button
            type="submit"
            disabled={loading || instruction.trim().length < 5}
            className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
          >
            <Sparkles className="h-4 w-4" />
            {loading ? 'Generating...' : 'Generate Workflow'}
          </button>
        </div>
      </form>

      {error && (
        <div className="flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          <AlertCircle className="h-4 w-4 shrink-0" />
          {error}
        </div>
      )}

      {result && (
        <div className="space-y-4 rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div>
              <h2 className="text-lg font-bold text-slate-900">{result.definition.name}</h2>
              <p className="mt-1 text-sm text-slate-600">{result.explanation}</p>
            </div>
            <button
              onClick={handleSave}
              disabled={saving || !result.validation.valid}
              className="inline-flex items-center gap-2 rounded-lg bg-emerald-600 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
            >
              <Save className="h-4 w-4" />
              {saving ? 'Saving...' : 'Save & Open Editor'}
            </button>
          </div>

          <div className="flex items-center gap-2 text-xs">
            {result.validation.valid ? (
              <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-1 font-medium text-emerald-700">
                <CheckCircle2 className="h-3.5 w-3.5" /> Validated ({result.definition.nodes.length} nodes)
              </span>
            ) : (
              <span className="inline-flex items-center gap-1 rounded-full bg-red-50 px-2.5 py-1 font-medium text-red-700">
                <AlertCircle className="h-3.5 w-3.5" /> {result.validation.errors.length} validation error(s)
              </span>
            )}
          </div>

          <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
            {result.definition.nodes.map((node) => (
              <div key={node.id} className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                <div className="text-[10px] font-bold uppercase tracking-wider text-indigo-600">{node.category}</div>
                <div className="mt-0.5 text-sm font-semibold text-slate-900">{node.label}</div>
                <div className="text-xs text-slate-500">{node.type}</div>
              </div>
            ))}
          </div>

          <form onSubmit={handleRefine} className="flex gap-2 border-t border-slate-200 pt-4">
            <input
              type="text"
              value={refineText}
              onChange={(e) => setRefineText(e.target.value)}
              placeholder='Refine workflow (e.g. "Add a condition so that invoices above 10000 require manual approval")'
              className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
            />
            <button
              type="submit"
              disabled={loading || !refineText.trim()}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
            >
              <Wand2 className="h-4 w-4" />
              Refine
            </button>
          </form>
        </div>
      )}
    </div>
  );
}
