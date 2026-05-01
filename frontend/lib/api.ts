const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

export interface Document {
  id: number;
  title: string;
  source_type: string;
  file_path: string;
  status: 'pending' | 'processing' | 'done' | 'failed' | 'archived';
  checksum: string;
  metadata: Record<string, unknown> | null;
  created_at: string;
  updated_at: string | null;
  chunk_count: number;
}

export interface DocumentListResponse {
  documents: Document[];
  total: number;
  page: number;
  page_size: number;
}

export interface IngestResponse {
  message: string;
  document_ids: number[];
  task_ids: string[];
}

export interface SourceReference {
  chunk_id: number;
  document_id: number;
  document_title: string;
  content_preview: string;
  relevance_score: number;
  chunk_index: number;
}

export interface QueryResponse {
  answer: string;
  sources: SourceReference[];
  confidence: number;
  reasoning: string;
  rewritten_query: string | null;
}

export interface Insight {
  id: number;
  type: 'frequent_issue' | 'conflict' | 'gap' | 'decision';
  summary: string;
  evidence: Record<string, unknown> | null;
  severity: string;
  is_dismissed: boolean;
  generated_at: string;
}

export interface InsightListResponse {
  insights: Insight[];
  total: number;
}

class ApiClient {
  private baseUrl: string;

  constructor(baseUrl: string = API_BASE) {
    this.baseUrl = baseUrl;
  }

  private async request<T>(path: string, options?: RequestInit): Promise<T> {
    const url = `${this.baseUrl}${path}`;
    const response = await fetch(url, {
      ...options,
      headers: {
        'Content-Type': 'application/json',
        ...options?.headers,
      },
    });

    if (!response.ok) {
      const error = await response.json().catch(() => ({ detail: response.statusText }));
      let errorMessage = error.detail;
      if (typeof error.detail === 'object' && error.detail !== null) {
        errorMessage = error.detail.message || JSON.stringify(error.detail);
      }
      throw new Error(errorMessage || `API Error: ${response.status}`);
    }

    return response.json();
  }

  // Documents
  async listDocuments(page = 1, pageSize = 20, status?: string): Promise<DocumentListResponse> {
    const params = new URLSearchParams({ page: String(page), page_size: String(pageSize) });
    if (status) params.set('status', status);
    return this.request<DocumentListResponse>(`/api/docs?${params}`);
  }

  async getDocument(id: number): Promise<Document> {
    return this.request<Document>(`/api/docs/${id}`);
  }

  async deleteDocument(id: number): Promise<{ message: string; document_id: number }> {
    return this.request(`/api/docs/${id}`, { method: 'DELETE' });
  }

  async deleteAllDocuments(status?: string): Promise<{ message: string; deleted_count: number }> {
    const params = new URLSearchParams();
    if (status) params.set('status', status);
    return this.request(`/api/docs/all?${params}`, { method: 'DELETE' });
  }

  async archiveDocument(id: number): Promise<{ message: string; document_id: number; status: string }> {
    return this.request(`/api/docs/${id}/archive`, { method: 'PATCH' });
  }

  // Ingestion
  async uploadFiles(files: File[]): Promise<IngestResponse> {
    const formData = new FormData();
    files.forEach((file) => formData.append('files', file));

    const url = `${this.baseUrl}/api/ingest/files`;
    const response = await fetch(url, { method: 'POST', body: formData });

    if (!response.ok) {
      const error = await response.json().catch(() => ({ detail: response.statusText }));
      let errorMessage = error.detail;
      if (typeof error.detail === 'object' && error.detail !== null) {
        errorMessage = error.detail.message || JSON.stringify(error.detail);
      }
      throw new Error(errorMessage || `Upload failed: ${response.status}`);
    }

    return response.json();
  }

  // AI Query
  async query(question: string, topK = 5, scoreThreshold = 0.7): Promise<QueryResponse> {
    return this.request<QueryResponse>('/api/ai/query', {
      method: 'POST',
      body: JSON.stringify({ question, top_k: topK, score_threshold: scoreThreshold }),
    });
  }

  async *queryStream(question: string, topK = 5, scoreThreshold = 0.7, signal?: AbortSignal): AsyncGenerator<{ content?: string; done?: boolean; error?: string }> {
    const url = `${this.baseUrl}/api/ai/query/stream`;
    const response = await fetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question, top_k: topK, score_threshold: scoreThreshold }),
      signal,
    });

    if (!response.ok) {
      throw new Error(`Query failed: ${response.status}`);
    }

    const reader = response.body?.getReader();
    const decoder = new TextDecoder();
    if (!reader) throw new Error('No response body');

    let buffer = '';

    try {
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split('\n');
        
        // Keep the last partial line in the buffer
        buffer = lines.pop() || '';

        for (const line of lines) {
          if (line.startsWith('data: ')) {
            try {
              const data = JSON.parse(line.slice(6));
              yield data;
            } catch (e) {
              console.error('Failed to parse SSE line:', line, e);
            }
          }
        }
      }
      
      // Process any remaining buffer content
      if (buffer.startsWith('data: ')) {
        try {
          const data = JSON.parse(buffer.slice(6));
          yield data;
        } catch (e) {
          // Ignore partial buffer at the very end if it's not a complete JSON
        }
      }
    } finally {
      reader.releaseLock();
    }
  }

  // Insights
  async listInsights(type?: string, includeDismissed = false): Promise<InsightListResponse> {
    const params = new URLSearchParams();
    if (type) params.set('type', type);
    if (includeDismissed) params.set('include_dismissed', 'true');
    return this.request<InsightListResponse>(`/api/ai/insights?${params}`);
  }

  async dismissInsight(id: number): Promise<void> {
    await this.request(`/api/ai/insights/${id}/dismiss`, { method: 'POST' });
  }
}

export const api = new ApiClient();
