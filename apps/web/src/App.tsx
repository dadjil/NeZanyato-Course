import {
  AppShell,
  Badge,
  Button,
  Container,
  Group,
  Loader,
  Stack,
  Text,
  Title,
} from "@mantine/core";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Navigate, Route, Routes } from "react-router-dom";
import { logout } from "./api/auth";
import { ApiError } from "./api/client";
import { useCurrentUser } from "./auth/useCurrentUser";
import { LoginPage } from "./pages/LoginPage";

function DashboardPage() {
  const { data: user } = useCurrentUser();

  return (
    <Container size="lg" py="xl">
      <Stack gap="md">
        <Title order={2}>Панель управления</Title>
        <Text c="dimmed">
          Вы вошли в систему. Следующий шаг: разделы каталога, бронирований и уведомлений.
        </Text>
        {user ? (
          <Text size="sm">
            Пользователь: {user.full_name} ({user.role})
          </Text>
        ) : null}
      </Stack>
    </Container>
  );
}

function AppLayout() {
  const queryClient = useQueryClient();
  const { data: user, isLoading, error } = useCurrentUser();

  const logoutMutation = useMutation({
    mutationFn: logout,
    onSettled: async () => {
      queryClient.setQueryData(["current-user"], null);
      await queryClient.invalidateQueries({ queryKey: ["current-user"] });
    },
  });

  if (isLoading) {
    return (
      <Container py="xl">
        <Group justify="center">
          <Loader />
        </Group>
      </Container>
    );
  }

  const isUnauthorized = error instanceof ApiError && error.status === 401;
  if (!user || isUnauthorized) {
    return <Navigate to="/login" replace />;
  }

  return (
    <AppShell header={{ height: 60 }} padding="md">
      <AppShell.Header>
        <Group h="100%" px="md" justify="space-between">
          <Group gap="sm">
            <Title order={4}>Не занято?</Title>
            <Text size="sm" c="dimmed">
              Сервис бронирования аудиторий
            </Text>
          </Group>
          <Group gap="sm">
            <Badge variant="light" color="blue">
              {user.role}
            </Badge>
            <Button
              variant="subtle"
              color="gray"
              loading={logoutMutation.isPending}
              onClick={() => logoutMutation.mutate()}
            >
              Выйти
            </Button>
          </Group>
        </Group>
      </AppShell.Header>

      <AppShell.Main>
        <DashboardPage />
      </AppShell.Main>
    </AppShell>
  );
}

export function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/*" element={<AppLayout />} />
    </Routes>
  );
}
