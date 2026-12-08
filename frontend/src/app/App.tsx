import { useEffect } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter } from "react-router-dom";
import { Toaster } from "sonner";
import { AppRoutes } from "./routes";
import { isApiError } from "@/api/errors";
import { initAuthChannel } from "@/api/client";
import { useAuthStore } from "@/stores/auth";
import { useUiStore } from "@/stores/ui";

export const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 15_000,
      refetchOnWindowFocus: false,
      retry: (count, error) => {
        if (isApiError(error) && error.status >= 400 && error.status < 500) return false;
        return count < 2;
      },
    },
  },
});

function Providers({ children }: { children: React.ReactNode }) {
  const theme = useUiStore((s) => s.theme);
  const status = useAuthStore((s) => s.status);

  useEffect(() => initAuthChannel(() => queryClient.clear()), []);
  useEffect(() => {
    if (status === "anonymous") queryClient.clear();
  }, [status]);

  return (
    <QueryClientProvider client={queryClient}>
      {children}
      <Toaster
        position="top-right"
        richColors
        closeButton
        theme={theme === "system" ? "system" : theme}
        toastOptions={{ classNames: { toast: "font-sans" } }}
      />
    </QueryClientProvider>
  );
}

export function App() {
  return (
    <BrowserRouter>
      <Providers>
        <AppRoutes />
      </Providers>
    </BrowserRouter>
  );
}
