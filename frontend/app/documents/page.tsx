'use client';

import { useState, useCallback } from 'react';
import {
  Upload,
  FileText,
  CheckCircle,
  Clock,
  AlertCircle,
  Loader2,
  File,
  X,
} from 'lucide-react';
import { useDocuments, useUploadFiles } from '@/hooks/useDocuments';

function StatusBadge({ status }: { status: string }) {
  const config: Record<string, { className: string; icon: React.ReactNode; label: string }> = {
    done: { className: 'badge-success', icon: <CheckCircle className="w-3 h-3" />, label: 'Done' },
    processing: { className: 'badge-warning', icon: <Loader2 className="w-3 h-3 animate-spin" />, label: 'Processing' },
    pending: { className: 'badge-info', icon: <Clock className="w-3 h-3" />, label: 'Pending' },
    failed: { className: 'badge-error', icon: <AlertCircle className="w-3 h-3" />, label: 'Failed' },
  };
  const c = config[status] || config.pending;
  return (
    <span className={`${c.className} flex items-center gap-1.5`}>
      {c.icon} {c.label}
    </span>
  );
}

function UploadDropZone() {
  const [isDragging, setIsDragging] = useState(false);
  const [selectedFiles, setSelectedFiles] = useState<File[]>([]);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const upload = useUploadFiles();

  const handleDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);
    const files = Array.from(e.dataTransfer.files).filter(
      (f) => /\.(pdf|txt|md|json|docx)$/i.test(f.name)
    );
    
    const duplicates = files.filter(f => selectedFiles.some(s => s.name === f.name && s.size === f.size));
    if (duplicates.length > 0) {
      setErrorMsg(`Selection skipped: ${duplicates.map(d => d.name).join(', ')} (already in list)`);
    } else {
      setErrorMsg(null);
    }

    const newFiles = files.filter(f => !selectedFiles.some(s => s.name === f.name && s.size === f.size));
    setSelectedFiles((prev) => [...prev, ...newFiles]);
  }, [selectedFiles]);

  const handleFileSelect = useCallback((e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files) {
      const files = Array.from(e.target.files);
      
      const duplicates = files.filter(f => selectedFiles.some(s => s.name === f.name && s.size === f.size));
      if (duplicates.length > 0) {
        setErrorMsg(`Selection skipped: ${duplicates.map(d => d.name).join(', ')} (already in list)`);
      } else {
        setErrorMsg(null);
      }

      const newFiles = files.filter(f => !selectedFiles.some(s => s.name === f.name && s.size === f.size));
      setSelectedFiles((prev) => [...prev, ...newFiles]);
    }
  }, [selectedFiles]);

  const removeFile = (index: number) => {
    setSelectedFiles((prev) => prev.filter((_, i) => i !== index));
  };

  const handleUpload = async () => {
    if (selectedFiles.length === 0) return;
    try {
      setErrorMsg(null);
      await upload.mutateAsync(selectedFiles);
      setSelectedFiles([]);
    } catch (err: any) {
      if (err.message.includes('Duplicate file')) {
        const fileName = err.message.split(': ')[1]?.split(' (')[0] || 'One or more files';
        setErrorMsg(`"${fileName}" has already been indexed. The contents are identical to a document in your library.`);
      } else {
        setErrorMsg(`Upload Failed: ${err.message}`);
      }
    }
  };

  return (
    <div className="space-y-4">
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setIsDragging(true);
        }}
        onDragLeave={() => setIsDragging(false)}
        onDrop={handleDrop}
        className={`border-2 border-dashed rounded-2xl p-8 text-center transition-all duration-300 ${
          isDragging
            ? 'border-brand-500 bg-brand-500/5'
            : 'border-white/10 hover:border-white/20 bg-surface-800/30'
        }`}
      >
        <Upload className={`w-10 h-10 mx-auto mb-3 ${isDragging ? 'text-brand-400' : 'text-gray-600'}`} />
        <p className="text-sm text-gray-300 mb-1">
          Drag & drop files here, or{' '}
          <label className="text-brand-400 hover:text-brand-300 cursor-pointer underline">
            browse
            <input
              type="file"
              multiple
              accept=".pdf,.txt,.md,.json,.docx"
              onChange={handleFileSelect}
              className="hidden"
              id="file-upload-input"
            />
          </label>
        </p>
        <p className="text-xs text-gray-500">Supports PDF, TXT, DOCX, MD, and JSON files</p>
      </div>

      {selectedFiles.length > 0 && (
        <div className="space-y-2">
          {selectedFiles.map((file, i) => (
            <div key={i} className="glass-card p-3 flex items-center justify-between">
              <div className="flex items-center gap-3">
                <File className="w-4 h-4 text-brand-400" />
                <div>
                  <p className="text-sm text-gray-200">{file.name}</p>
                  <p className="text-[10px] text-gray-500">{(file.size / 1024).toFixed(1)} KB</p>
                </div>
              </div>
              <button onClick={() => removeFile(i)} className="text-gray-500 hover:text-red-400 transition-colors">
                <X className="w-4 h-4" />
              </button>
            </div>
          ))}
          <button
            onClick={handleUpload}
            disabled={upload.isPending}
            className="btn-primary w-full flex items-center justify-center gap-2"
          >
            {upload.isPending ? (
              <>
                <Loader2 className="w-4 h-4 animate-spin" /> Uploading...
              </>
            ) : (
              <>
                <Upload className="w-4 h-4" /> Upload {selectedFiles.length} file{selectedFiles.length > 1 ? 's' : ''}
              </>
            )}
          </button>
          {upload.isSuccess && (
            <p className="text-xs text-emerald-400 text-center">Files queued for ingestion successfully!</p>
          )}
          {errorMsg && (
            <div className="p-3 rounded-xl bg-red-500/10 border border-red-500/20 flex items-start gap-2 animate-shake">
              <AlertCircle className="w-4 h-4 text-red-500 shrink-0 mt-0.5" />
              <p className="text-xs text-red-400">{errorMsg}</p>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

export default function DocumentsPage() {
  const [page, setPage] = useState(1);
  const [statusFilter, setStatusFilter] = useState<string>('');
  const [searchQuery, setSearchQuery] = useState('');
  const { data, isLoading, error } = useDocuments(page, 20, statusFilter || undefined);
  
  const filteredDocs = data?.documents.filter(doc => 
    doc.title.toLowerCase().includes(searchQuery.toLowerCase())
  ) || [];

  return (
    <div className="min-h-screen p-8">
      <div className="mb-8 animate-fade-in">
        <h1 className="text-2xl font-bold text-gray-100 mb-1">Document Library</h1>
        <p className="text-gray-400 text-sm">Upload and manage your knowledge documents.</p>
      </div>

      {/* Upload Zone */}
      <div className="glass-panel p-6 mb-8 animate-slide-up">
        <h2 className="text-sm font-semibold text-gray-200 mb-4 flex items-center gap-2">
          <Upload className="w-4 h-4 text-brand-400" /> Upload Documents
        </h2>
        <UploadDropZone />
      </div>

      {/* Document List */}
      <div className="glass-panel p-6 animate-slide-up" style={{ animationDelay: '100ms' }}>
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-sm font-semibold text-gray-200 flex items-center gap-2">
            <FileText className="w-4 h-4 text-brand-400" /> Documents
            {data && <span className="badge-neutral ml-2">{data.total} total</span>}
          </h2>
          <select
            value={statusFilter}
            onChange={(e) => {
              setStatusFilter(e.target.value);
              setPage(1);
            }}
            className="input-field py-1.5 px-3 text-xs w-auto bg-surface-800/50"
          >
            <option value="">All Statuses</option>
            <option value="done">Done</option>
            <option value="pending">Pending</option>
            <option value="processing">Processing</option>
            <option value="failed">Failed</option>
          </select>
        </div>

        <div className="mb-4">
          <input
            type="text"
            placeholder="Search documents by title..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="input-field py-2 px-3 text-xs w-full"
          />
        </div>

        {isLoading && (
          <div className="space-y-3">
            {[1, 2, 3].map((i) => (
              <div key={i} className="skeleton h-16 w-full" />
            ))}
          </div>
        )}

        {error && (
          <div className="p-4 rounded-xl bg-red-500/10 border border-red-500/20 text-red-400 text-sm">
            Failed to load documents: {error.message}
          </div>
        )}

        {data && filteredDocs.length === 0 && !isLoading && (
          <div className="text-center py-12 text-gray-500">
            <FileText className="w-12 h-12 mx-auto mb-3 text-gray-700" />
            <p className="text-sm">No documents found matching your criteria.</p>
          </div>
        )}

        {data && filteredDocs.length > 0 && (
          <div className="space-y-2">
            {filteredDocs.map((doc) => (
              <div key={doc.id} className="glass-card p-4 flex items-center justify-between hover:border-white/10 transition-all">
                <div className="flex items-center gap-4">
                  <div className="w-10 h-10 rounded-lg bg-surface-800 flex items-center justify-center border border-white/5">
                    <FileText className="w-5 h-5 text-brand-400" />
                  </div>
                  <div>
                    <p className="text-sm font-medium text-gray-200">{doc.title}</p>
                    <p className="text-[10px] text-gray-500">
                      {doc.source_type.toUpperCase()} • {doc.chunk_count} chunks •{' '}
                      {new Date(doc.created_at).toLocaleDateString()}
                    </p>
                  </div>
                </div>
                <StatusBadge status={doc.status} />
              </div>
            ))}
          </div>
        )}

        {/* Pagination */}
        {data && data.total > data.page_size && (
          <div className="flex justify-center gap-2 mt-6">
            <button
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              disabled={page === 1}
              className="btn-secondary text-xs"
            >
              Previous
            </button>
            <span className="text-xs text-gray-500 self-center">
              Page {data.page} of {Math.ceil(data.total / data.page_size)}
            </span>
            <button
              onClick={() => setPage((p) => p + 1)}
              disabled={page >= Math.ceil(data.total / data.page_size)}
              className="btn-secondary text-xs"
            >
              Next
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
