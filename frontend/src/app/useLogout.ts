import { useNavigate } from "react-router-dom";
import { useQueryClient } from "@tanstack/react-query";
import { authApi } from "@/api/endpoints";
import { broadcastLogout } from "@/api/client";
import { useAuthStore } from "@/stores/auth";

export function useLogout() {
  const navigate = useNavigate();
  const qc = useQueryClient();
  return async () => {
    try {
      await authApi.logout();
    } catch {
      /* cookie уже невалидна — выходим в любом случае */
    }
    useAuthStore.getState().clear();
    broadcastLogout();
    qc.clear();
    navigate("/login", { replace: true });
  };
}
