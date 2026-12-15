import {
  AppShell,
  Badge,
  Button,
  Group,
  Loader,
  NavLink,
  Stack,
  Text,
  Title,
} from "@mantine/core";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Navigate, Route, Routes, useLocation, useNavigate } from "react-router-dom";
import { logout } from "./api/auth";
import { ApiError } from "./api/client";
import { useCurrentUser } from "./auth/useCurrentUser";
import { BookingsPage } from "./pages/BookingsPage";
import { DisciplinesPage } from "./pages/DisciplinesPage";
import { LoginPage } from "./pages/LoginPage";
import { NotificationsPage } from "./pages/NotificationsPage";
import { RoomsPage } from "./pages/RoomsPage";
import { SchedulePage } from "./pages/SchedulePage";

const navItems = [
  { to: "/", label: "Обзор" },
  { to: "/rooms", label: "Аудитории" },
  { to: "/disciplines", label: "Дисциплины" },
  { to: "/schedule", label: "Расписание" },
  { to: "/bookings", label: "Бронирования" },
  { to: "/notifications", label: "Уведомления" },
];

function OverviewPage() {
  const { data: user } = useCurrentUser();
  return (
    <Stack gap="md">
      <Title order={2}>Обзор</Title>
      <Text c="dimmed">
        Система бронирования аудиторий и управления расписанием.
      </Text>
      {user ? (
        <Text>
          Текущий пользователь: {user.full_name} ({user.email}, роль: {user.role})
        </Text>
      ) : null}
      <Text c="dimmed" size="sm">
        Используйте разделы слева для работы с аудиториями, расписанием, бронированиями и уведомлениями.
      </Text>
    </Stack>
  );
}

function AppLayout() {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const location = useLocation();
  const { data: user, isLoading, error } = useCurrentUser();

  const logoutMutation = useMutation({
    mutationFn: logout,
    onSettled: async () => {
      queryClient.setQueryData(["current-user"], null);
      await queryClient.invalidateQueries({ queryKey: ["current-user"] });
      await navigate("/login");
    },
  });

  if (isLoading) {
    return (
      <Group justify="center" py="xl">
        <Loader />
      </Group>
    );
  }

  const isUnauthorized = error instanceof ApiError && error.status === 401;
  if (!user || isUnauthorized) {
    return <Navigate to="/login" replace />;
  }

  return (
    <AppShell header={{ height: 60 }} navbar={{ width: 240, breakpoint: "sm" }} padding="md">
      <AppShell.Header>
        <Group h="100%" px="md" justify="space-between">
          <Group gap="sm">
            <Title order={4}>Не занято?</Title>
            <Text size="sm" c="dimmed" visibleFrom="sm">
              Бронирование аудиторий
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

      <AppShell.Navbar p="sm">
        <Stack gap={4}>
          {navItems.map((item) => (
            <NavLink
              key={item.to}
              label={item.label}
              active={location.pathname === item.to}
              onClick={() => navigate(item.to)}
            />
          ))}
        </Stack>
      </AppShell.Navbar>

      <AppShell.Main>
        <Routes>
          <Route path="/" element={<OverviewPage />} />
          <Route path="/rooms" element={<RoomsPage />} />
          <Route path="/disciplines" element={<DisciplinesPage />} />
          <Route path="/schedule" element={<SchedulePage />} />
          <Route path="/bookings" element={<BookingsPage />} />
          <Route path="/notifications" element={<NotificationsPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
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
