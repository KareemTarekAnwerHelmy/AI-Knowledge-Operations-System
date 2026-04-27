'use client';

import { useState } from 'react';
import {
  Lightbulb,
  AlertTriangle,
  GitCompare,
  HelpCircle,
  Target,
  X,
  Filter,
  RefreshCw,
} from 'lucide-react';
import { useInsights, useDismissInsight } from '@/hooks/useInsights';
import { type Insight } from '@/lib/api';

const typeConfig: Record<string, { icon: React.ElementType; color: string; bgColor: string; label: string }> = {
  frequent_issue: {
    icon: AlertTriangle,
    color: 'text-red-400',
    bgColor: 'bg-red-500/10 border-red-500/20',
    label: 'Frequent Issue',
  },
  conflict: {
    icon: GitCompare,
    color: 'text-amber-400',
    bgColor: 'bg-amber-500/10 border-amber-500/20',
    label: 'Conflict',
  },
  gap: {
    icon: HelpCircle,
    color: 'text-blue-400',
    bgColor: 'bg-blue-500/10 border-blue-500/20',
    label: 'Knowledge Gap',
  },
  decision: {
    icon: Target,
    color: 'text-emerald-400',
    bgColor: 'bg-emerald-500/10 border-emerald-500/20',
    label: 'Decision Pattern',
  },
};

const severityConfig: Record<string, string> = {
  high: 'badge-error',
  medium: 'badge-warning',
  low: 'badge-neutral',
};

function InsightCard({ insight, onDismiss }: { insight: Insight; onDismiss: (id: number) => void }) {
  const config = typeConfig[insight.type] || typeConfig.gap;
  const Icon = config.icon;

  return (
    <div className={`glass-card p-5 border ${config.bgColor} animate-slide-up hover:border-opacity-40 transition-all group`}>
      <div className="flex items-start justify-between mb-3">
        <div className="flex items-center gap-3">
          <div className={`w-9 h-9 rounded-lg flex items-center justify-center ${config.bgColor}`}>
            <Icon className={`w-5 h-5 ${config.color}`} />
          </div>
          <div>
            <span className="text-xs font-medium text-gray-400 uppercase tracking-wider">{config.label}</span>
            <span className={`ml-2 ${severityConfig[insight.severity] || 'badge-neutral'}`}>{insight.severity}</span>
          </div>
        </div>
        <button
          onClick={() => onDismiss(insight.id)}
          className="opacity-0 group-hover:opacity-100 text-gray-600 hover:text-gray-400 transition-all"
          title="Dismiss insight"
        >
          <X className="w-4 h-4" />
        </button>
      </div>
      <p className="text-sm text-gray-200 leading-relaxed mb-3">{insight.summary}</p>
      <p className="text-[10px] text-gray-600">
        Generated {new Date(insight.generated_at).toLocaleString()}
      </p>
    </div>
  );
}

export default function InsightsPage() {
  const [typeFilter, setTypeFilter] = useState<string | undefined>();
  const { data, isLoading, error, refetch } = useInsights(typeFilter);
  const dismissMutation = useDismissInsight();

  const filters = [
    { value: undefined, label: 'All' },
    { value: 'frequent_issue', label: 'Issues' },
    { value: 'conflict', label: 'Conflicts' },
    { value: 'gap', label: 'Gaps' },
    { value: 'decision', label: 'Decisions' },
  ];

  return (
    <div className="min-h-screen p-8">
      <div className="flex items-center justify-between mb-8 animate-fade-in">
        <div>
          <h1 className="text-2xl font-bold text-gray-100 mb-1">AI Insights</h1>
          <p className="text-gray-400 text-sm">
            Proactive analysis of your knowledge base — generated every 6 hours.
          </p>
        </div>
        <button onClick={() => refetch()} className="btn-secondary flex items-center gap-2 text-xs">
          <RefreshCw className="w-3.5 h-3.5" /> Refresh
        </button>
      </div>

      {/* Filters */}
      <div className="flex items-center gap-2 mb-6 animate-slide-up">
        <Filter className="w-4 h-4 text-gray-500" />
        {filters.map((f) => (
          <button
            key={f.label}
            onClick={() => setTypeFilter(f.value)}
            className={`text-xs px-3 py-1.5 rounded-lg transition-all ${
              typeFilter === f.value
                ? 'bg-brand-500/20 text-brand-400 border border-brand-500/30'
                : 'text-gray-500 hover:text-gray-300 bg-surface-800/50 border border-transparent'
            }`}
          >
            {f.label}
          </button>
        ))}
        {data && <span className="text-xs text-gray-600 ml-auto">{data.total} insights</span>}
      </div>

      {/* Loading */}
      {isLoading && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {[1, 2, 3, 4].map((i) => (
            <div key={i} className="skeleton h-32 w-full" />
          ))}
        </div>
      )}

      {/* Error */}
      {error && (
        <div className="p-4 rounded-xl bg-red-500/10 border border-red-500/20 text-red-400 text-sm">
          Failed to load insights: {(error as Error).message}
        </div>
      )}

      {/* Empty State */}
      {data && data.insights.length === 0 && (
        <div className="text-center py-16 animate-fade-in">
          <Lightbulb className="w-14 h-14 mx-auto mb-4 text-gray-700" />
          <h2 className="text-lg font-semibold text-gray-400 mb-2">No insights yet</h2>
          <p className="text-sm text-gray-600 max-w-md mx-auto">
            Insights are generated automatically every 6 hours by analyzing your document library.
            Upload some documents and check back later.
          </p>
        </div>
      )}

      {/* Insights Grid */}
      {data && data.insights.length > 0 && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {data.insights.map((insight, i) => (
            <div key={insight.id} style={{ animationDelay: `${i * 50}ms` }}>
              <InsightCard insight={insight} onDismiss={(id) => dismissMutation.mutate(id)} />
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
