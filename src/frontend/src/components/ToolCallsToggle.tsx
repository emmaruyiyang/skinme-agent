'use client';

import type { ToolCall } from '@/contexts/ChatContext';

const LABELS: Record<string, (n: number) => string> = {
  zh: (n) => `调用了 ${n} 个工具`,
  en: (n) => `Used ${n} tool${n === 1 ? '' : 's'}`,
  es: (n) => `Usó ${n} herramienta${n === 1 ? '' : 's'}`,
  vi: (n) => `Đã dùng ${n} công cụ`,
};

const formatValue = (value: unknown): string => {
  if (Array.isArray(value)) return `[${value.map(formatValue).join(', ')}]`;
  if (typeof value === 'string') return `"${value}"`;
  return String(value);
};

/** A collapsed line under an answer; open it to see each tool the agent called, with its arguments and result. */
export function ToolCallsToggle({ calls, language }: { calls?: ToolCall[]; language: string }) {
  if (!calls || calls.length === 0) return null;
  const label = (LABELS[language] || LABELS.en)(calls.length);
  const names = Array.from(new Set(calls.map((c) => c.name))).join(', ');
  const totalMs = calls.reduce((sum, c) => sum + (c.ms || 0), 0);

  return (
    <details className="group mt-3 rounded-xl border border-slate-200 bg-slate-50/80 text-xs text-slate-700">
      <summary className="flex cursor-pointer select-none list-none items-center gap-2 px-3 py-2 [&::-webkit-details-marker]:hidden">
        <span aria-hidden="true" className="text-slate-400 transition-transform group-open:rotate-90">
          ▸
        </span>
        <span className="shrink-0 font-medium text-slate-800">{label}</span>
        <span className="min-w-0 truncate font-mono text-[11px] text-slate-500">{names}</span>
        <span className="ml-auto shrink-0 text-slate-400">{(totalMs / 1000).toFixed(1)} s</span>
      </summary>
      <ol className="space-y-3 border-t border-slate-200 px-3 py-3">
        {calls.map((call, i) => {
          const args = Object.entries(call.args || {}).filter(([, v]) => v !== null && v !== undefined && v !== '');
          return (
            <li key={`${call.name}-${i}`} className="min-w-0">
              <div className="flex items-center gap-2">
                <span className="w-4 shrink-0 text-right text-slate-400">{i + 1}.</span>
                <code className="font-mono font-medium text-slate-900">{call.name}</code>
                {!call.ok && <span className="rounded bg-red-100 px-1.5 py-0.5 text-[10px] font-medium text-red-700">error</span>}
                <span className="ml-auto shrink-0 text-slate-400">{call.ms} ms</span>
              </div>
              {args.length > 0 && (
                <div className="mt-1 space-y-0.5 pl-6 font-mono text-[11px] text-slate-500">
                  {args.map(([k, v]) => (
                    <div key={k} className="break-words">
                      <span className="text-slate-400">{k}=</span>
                      {formatValue(v)}
                    </div>
                  ))}
                </div>
              )}
              {call.summary && call.summary.length > 0 && (
                <ul className="mt-1 space-y-0.5 pl-6 text-[11px] leading-snug text-slate-600">
                  {call.summary.map((line, j) => (
                    <li key={j} className={`break-words ${j === 0 ? 'text-slate-700' : 'before:mr-1 before:content-["–"]'}`}>
                      {line}
                    </li>
                  ))}
                </ul>
              )}
            </li>
          );
        })}
      </ol>
    </details>
  );
}
