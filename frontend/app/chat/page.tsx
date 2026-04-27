'use client';

import { useState, useRef, useEffect } from 'react';
import { Send, Trash2, ChevronDown, ChevronUp, Bot, User, Sparkles, MessageSquare } from 'lucide-react';
import { useChat, type ChatMessage } from '@/hooks/useChat';
import { type SourceReference } from '@/lib/api';

function SourcePanel({ sources }: { sources: SourceReference[] }) {
  const [isOpen, setIsOpen] = useState(false);

  if (!sources || sources.length === 0) return null;

  return (
    <div className="mt-3">
      <button
        onClick={() => setIsOpen(!isOpen)}
        className="flex items-center gap-2 text-xs text-brand-400 hover:text-brand-300 transition-colors"
      >
        {isOpen ? <ChevronUp className="w-3 h-3" /> : <ChevronDown className="w-3 h-3" />}
        {sources.length} source{sources.length > 1 ? 's' : ''} referenced
      </button>
      {isOpen && (
        <div className="mt-2 space-y-2 animate-slide-up">
          {sources.map((source, i) => (
            <div key={i} className="glass-card p-3 text-xs">
              <div className="flex items-center justify-between mb-1">
                <span className="font-medium text-gray-300">
                  [{i + 1}] {source.document_title}
                </span>
                <span className="badge-info">
                  {(source.relevance_score * 100).toFixed(0)}% match
                </span>
              </div>
              <p className="text-gray-500 line-clamp-2">{source.content_preview}</p>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

function MessageBubble({ message }: { message: ChatMessage }) {
  const isUser = message.role === 'user';

  return (
    <div className={`flex gap-3 ${isUser ? 'justify-end' : 'justify-start'} animate-slide-up`}>
      {!isUser && (
        <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-brand-500 to-purple-600 flex items-center justify-center flex-shrink-0 shadow-md">
          <Bot className="w-4 h-4 text-white" />
        </div>
      )}
      <div className={`max-w-[75%] ${isUser ? 'order-first' : ''}`}>
        <div
          className={`px-4 py-3 rounded-2xl text-sm leading-relaxed ${
            isUser
              ? 'bg-brand-600 text-white rounded-br-md'
              : 'glass-card text-gray-200 rounded-bl-md'
          }`}
        >
          <p className="whitespace-pre-wrap">{message.content}</p>
          {message.isStreaming && (
            <span className="inline-block w-2 h-4 bg-brand-400 animate-pulse-soft ml-1" />
          )}
        </div>
        {!isUser && message.confidence !== undefined && (
          <div className="flex items-center gap-3 mt-1.5 px-1">
            <span className="text-[10px] text-gray-500">
              Confidence: {(message.confidence * 100).toFixed(0)}%
            </span>
          </div>
        )}
        {!isUser && message.sources && <SourcePanel sources={message.sources} />}
      </div>
      {isUser && (
        <div className="w-8 h-8 rounded-lg bg-surface-700 flex items-center justify-center flex-shrink-0 border border-white/10">
          <User className="w-4 h-4 text-gray-400" />
        </div>
      )}
    </div>
  );
}

export default function ChatPage() {
  const { messages, isLoading, error, sendMessage, clearMessages } = useChat();
  const [input, setInput] = useState('');
  const messagesEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim() || isLoading) return;
    const question = input.trim();
    setInput('');
    await sendMessage(question);
  };

  return (
    <div className="flex flex-col h-screen">
      {/* Header */}
      <div className="flex items-center justify-between px-6 py-4 border-b border-white/5 bg-surface-800/40 backdrop-blur-lg">
        <div className="flex items-center gap-3">
          <Sparkles className="w-5 h-5 text-brand-400" />
          <div>
            <h1 className="text-lg font-semibold text-gray-100">Knowledge Chat</h1>
            <p className="text-xs text-gray-500">Ask questions about your documents</p>
          </div>
        </div>
        {messages.length > 0 && (
          <button onClick={clearMessages} className="btn-secondary text-xs flex items-center gap-2">
            <Trash2 className="w-3.5 h-3.5" /> Clear
          </button>
        )}
      </div>

      {/* Messages */}
      <div className="flex-1 overflow-y-auto px-6 py-6 space-y-6">
        {messages.length === 0 && (
          <div className="flex flex-col items-center justify-center h-full text-center animate-fade-in">
            <div className="w-16 h-16 rounded-2xl bg-gradient-to-br from-brand-500/20 to-purple-500/20 flex items-center justify-center mb-4 border border-brand-500/20">
              <MessageSquare className="w-8 h-8 text-brand-400" />
            </div>
            <h2 className="text-xl font-semibold text-gray-200 mb-2">Start a conversation</h2>
            <p className="text-gray-500 max-w-md text-sm">
              Ask any question about your ingested documents. The AI will search your knowledge base
              and provide cited answers.
            </p>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 mt-6 w-full max-w-lg">
              {[
                'What are the main topics in my documents?',
                'Summarize the key decisions documented',
                'Are there any conflicting information?',
                'What knowledge gaps exist?',
              ].map((q) => (
                <button
                  key={q}
                  onClick={() => {
                    setInput(q);
                  }}
                  className="glass-card p-3 text-left text-xs text-gray-400 hover:text-gray-200 hover:border-brand-500/30 transition-all"
                >
                  {q}
                </button>
              ))}
            </div>
          </div>
        )}

        {messages.map((msg) => (
          <MessageBubble key={msg.id} message={msg} />
        ))}

        {error && (
          <div className="mx-auto max-w-md p-3 rounded-xl bg-red-500/10 border border-red-500/20 text-red-400 text-sm text-center">
            {error}
          </div>
        )}

        <div ref={messagesEndRef} />
      </div>

      {/* Input */}
      <div className="px-6 py-4 border-t border-white/5 bg-surface-800/40 backdrop-blur-lg">
        <form onSubmit={handleSubmit} className="flex gap-3">
          <input
            id="chat-input"
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask a question about your knowledge base..."
            className="input-field flex-1"
            disabled={isLoading}
          />
          <button
            type="submit"
            disabled={!input.trim() || isLoading}
            className="btn-primary flex items-center gap-2"
          >
            <Send className="w-4 h-4" />
            {isLoading ? 'Thinking...' : 'Send'}
          </button>
        </form>
      </div>
    </div>
  );
}

