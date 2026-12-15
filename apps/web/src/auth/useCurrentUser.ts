import { useQuery } from "@tanstack/react-query";
import { getCurrentUser } from "../api/auth";
import { ApiError } from "../api/client";

export function useCurrentUser() {
  return useQuery({
    queryKey: ["current-user"],
    queryFn: getCurrentUser,
    retry: (failureCount, error) => {
      if (error instanceof ApiError && error.status === 401) {
        return false;
      }
      return failureCount < 1;
    },
    staleTime: 30_000,
  });
}
