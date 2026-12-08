import { useMutation, useQueryClient } from "@tanstack/react-query";
import { notificationsApi } from "@/api/endpoints";
import type { NotificationsReadRequest } from "@/api/types";
import { useUnreadStore } from "@/stores/ui";
import { toastError } from "@/lib/form";

export function useMarkRead() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: NotificationsReadRequest) => notificationsApi.read(body),
    onSuccess: (res) => {
      useUnreadStore.getState().set(res.unread_count);
      void qc.invalidateQueries({ queryKey: ["notifications"] });
    },
    onError: toastError,
  });
}
