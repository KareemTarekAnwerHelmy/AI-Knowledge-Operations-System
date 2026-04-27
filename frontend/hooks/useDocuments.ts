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
