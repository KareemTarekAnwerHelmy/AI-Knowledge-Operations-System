'use client';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { api, type InsightListResponse } from '@/lib/api';

export function useInsights(type?: string) {
  return useQuery<InsightListResponse>({
    queryKey: ['insights', type],
    queryFn: () => api.listInsights(type),
  });
}

export function useDismissInsight() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (id: number) => api.dismissInsight(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['insights'] });
    },
  });
}
