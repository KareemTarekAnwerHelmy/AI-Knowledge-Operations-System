'use client';

import Link from 'next/link';
import { MessageSquare, FileText, Lightbulb, ArrowRight, Zap, Database, Brain } from 'lucide-react';

export default function DashboardPage() {
  const cards = [
    {
      title: 'Chat with Knowledge',
      description: 'Ask questions and get cited answers from your document library.',
      href: '/chat',
      icon: MessageSquare,
      gradient: 'from-brand-600 to-indigo-600',
      shadow: 'shadow-brand-500/20',
    },
    {
      title: 'Document Library',
      description: 'Upload, manage, and monitor your ingested documents.',
      href: '/documents',
      icon: FileText,
      gradient: 'from-emerald-600 to-teal-600',
      shadow: 'shadow-emerald-500/20',
    },
    {
      title: 'AI Insights',
      description: 'View proactive insights extracted from your knowledge base.',
      href: '/insights',
      icon: Lightbulb,
      gradient: 'from-amber-500 to-orange-600',
      shadow: 'shadow-amber-500/20',
    },
  ];

  const stats = [
    { label: 'RAG Pipeline', value: 'Hybrid Search', icon: Brain, color: 'text-brand-400' },
    { label: 'Vector Store', value: 'ChromaDB', icon: Database, color: 'text-emerald-400' },
    { label: 'LLM Engine', value: 'GPT-4o', icon: Zap, color: 'text-amber-400' },
  ];

  return (
    <div className="min-h-screen p-8">
      {/* Header */}
      <div className="mb-10 animate-fade-in">
        <h1 className="text-3xl font-bold mb-2">
          Welcome to <span className="gradient-text">Knowledge Ops</span>
        </h1>
        <p className="text-gray-400 text-lg">
          Your AI-powered knowledge management platform with RAG retrieval.
        </p>
      </div>

      {/* Stats Bar */}
      <div className="grid grid-cols-3 gap-4 mb-10 animate-slide-up">
        {stats.map((stat) => {
          const Icon = stat.icon;
          return (
            <div key={stat.label} className="glass-card p-4 flex items-center gap-4">
              <Icon className={`w-8 h-8 ${stat.color}`} />
              <div>
                <p className="text-xs text-gray-500 uppercase tracking-wider font-medium">{stat.label}</p>
                <p className="text-sm font-semibold text-gray-200">{stat.value}</p>
              </div>
            </div>
          );
        })}
      </div>

      {/* Action Cards */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        {cards.map((card, i) => {
          const Icon = card.icon;
          return (
            <Link
              key={card.href}
              href={card.href}
              className={`glass-panel group p-6 hover:border-white/10 transition-all duration-300 hover:-translate-y-1 ${card.shadow} shadow-lg animate-slide-up`}
              style={{ animationDelay: `${i * 100}ms` }}
            >
              <div
                className={`w-12 h-12 rounded-xl bg-gradient-to-br ${card.gradient} flex items-center justify-center mb-4 shadow-lg`}
              >
                <Icon className="w-6 h-6 text-white" />
              </div>
              <h3 className="text-lg font-semibold text-gray-100 mb-2">{card.title}</h3>
              <p className="text-sm text-gray-400 mb-4">{card.description}</p>
              <div className="flex items-center gap-2 text-brand-400 text-sm font-medium group-hover:gap-3 transition-all">
                Get started <ArrowRight className="w-4 h-4" />
              </div>
            </Link>
          );
        })}
      </div>

      {/* Architecture Info */}
      <div className="mt-10 glass-panel p-6 animate-fade-in" style={{ animationDelay: '400ms' }}>
        <h2 className="text-lg font-semibold mb-4 text-gray-200">System Architecture</h2>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-sm text-gray-400">
          <div className="space-y-2">
            <p className="font-medium text-gray-300">Ingestion Pipeline</p>
            <p>Upload → Extract (PyMuPDF) → Chunk (512 tokens, 50 overlap) → Embed (text-embedding-3-small) → Store (PG + ChromaDB)</p>
          </div>
          <div className="space-y-2">
            <p className="font-medium text-gray-300">Query Pipeline</p>
            <p>Rewrite → Vector Search + FTS → Reciprocal Rank Fusion → Context Build → GPT-4o → Cited Answer</p>
          </div>
        </div>
      </div>
    </div>
  );
}
