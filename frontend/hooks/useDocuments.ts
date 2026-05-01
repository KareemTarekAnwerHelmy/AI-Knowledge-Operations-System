'use client';

import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { api, type DocumentListResponse, type IngestResponse } from '@/lib/api';

export function useDocuments(page = 1, pageSize = 20, status?: string) {
  return useQuery<DocumentListResponse>({
    queryKey: ['documents', page, pageSize, status],
    queryFn: () => api.listDocuments(page, pageSize, status),
    refetchInterval: 5000, // Poll every 5s for status updates during ingestion
  });
}

export function useDocument(id: number) {
  return useQuery({
    queryKey: ['document', id],
    queryFn: () => api.getDocument(id),
    enabled: id > 0,
  });
}

export function useUploadFiles() {
  const queryClient = useQueryClient();

  return useMutation<IngestResponse, Error, File[]>({
    mutationFn: (files) => api.uploadFiles(files),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['documents'] });
    },
  });
}

export function useDeleteDocument() {
  const queryClient = useQueryClient();

  return useMutation<{ message: string; document_id: number }, Error, number>({
    mutationFn: (id) => api.deleteDocument(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['documents'] });
    },
  });
}

export function useDeleteAllDocuments() {
  const queryClient = useQueryClient();

  return useMutation<{ message: string; deleted_count: number }, Error, string | undefined>({
    mutationFn: (statusFilter) => api.deleteAllDocuments(statusFilter),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['documents'] });
    },
  });
}

export function useArchiveDocument() {
  const queryClient = useQueryClient();

  return useMutation<{ message: string; document_id: number; status: string }, Error, number>({
    mutationFn: (id) => api.archiveDocument(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['documents'] });
    },
  });
}
