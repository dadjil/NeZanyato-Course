import {
  AppShell,
  Avatar,
  Badge,
  Button,
  Card,
  Group,
  Loader,
  NavLink,
  Paper,
  SimpleGrid,
  Stack,
  Table,
  Text,
  Title,
} from "@mantine/core";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Navigate, Route, Routes, useLocation, useNavigate } from "react-router-dom";
import { listBookings } from "./api/booking";
import { listDisciplines, listRooms } from "./api/catalog";
import { logout } from "./api/auth";
import { ApiError } from "./api/client";
import { describeApiError, showErrorNotification, showSuccessNotification } from "./api/errors";
import { ColorSchemeButton } from "./components/ColorSchemeButton";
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

function formatDate(value: string): string {
  return new Date(value).toLocaleString("ru-RU", {
    day: "2-digit",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function roleLabel(role: string): string {
  if (role === "admin") return "Администратор";
  if (role === "teacher") return "Преподаватель";
  if (role === "student") return "Студент";
  return role;
}

function OverviewPage() {
  const navigate = useNavigate();
  const { data: user } = useCurrentUser();
  const bookingsQuery = useQuery({ queryKey: ["bookings"], queryFn: listBookings });
  const roomsQuery = useQuery({ queryKey: ["rooms"], queryFn: listRooms });
  const disciplinesQuery = useQuery({ queryKey: ["disciplines"], queryFn: listDisciplines });

  const myBookings = (bookingsQuery.data ?? [])
    .filter((booking) => booking.user_id === user?.id && booking.status !== "cancelled")
    .sort((left, right) => new Date(left.start_at).getTime() - new Date(right.start_at).getTime());

  const upcomingBookings = myBookings
    .filter((booking) => new Date(booking.end_at).getTime() >= Date.now())
    .slice(0, 5);
  const roomsCount = roomsQuery.data?.length ?? 0;
  const disciplinesCount = disciplinesQuery.data?.length ?? 0;
  const firstName = user?.full_name.split(" ")[0] ?? "пользователь";

  return (
    <Stack gap="lg">
      <Paper withBorder shadow="sm" radius="md" p="xl">
        <Group justify="space-between" wrap="wrap" gap="md">
          <div>
            <Title order={2}>Здравствуйте, {firstName}</Title>
            <Text c="dimmed" mt={4}>
              Актуальная информация по вашему профилю и бронированиям.
            </Text>
          </div>
          <Button variant="light" onClick={() => navigate("/bookings")}>
            Новое бронирование
          </Button>
        </Group>
      </Paper>

      <SimpleGrid cols={{ base: 1, md: 2 }}>
        <Card withBorder shadow="sm" radius="md" padding="lg">
          <Group gap="md" mb="md">
            <Avatar radius="xl" color="blue" size="lg">
              {user?.full_name.slice(0, 1).toUpperCase() ?? "?"}
            </Avatar>
            <div>
              <Text fw={600}>{user?.full_name}</Text>
              <Text size="sm" c="dimmed">
                {user?.email}
              </Text>
            </div>
          </Group>
          <Stack gap="xs">
            <Group justify="space-between">
              <Text size="sm" c="dimmed">
                Роль
              </Text>
              <Badge variant="light" color="blue">
                {user ? roleLabel(user.role) : "-"}
              </Badge>
            </Group>
            <Group justify="space-between">
              <Text size="sm" c="dimmed">
                Статус аккаунта
              </Text>
              <Text size="sm">{user?.is_active ? "Активен" : "Неактивен"}</Text>
            </Group>
            <Group justify="space-between">
              <Text size="sm" c="dimmed">
                В системе с
              </Text>
              <Text size="sm">
                {user ? new Date(user.created_at).toLocaleDateString("ru-RU") : "-"}
              </Text>
            </Group>
          </Stack>
        </Card>

        <Card withBorder shadow="sm" radius="md" padding="lg">
          <Title order={4} mb="md">
            Краткая статистика
          </Title>
          <SimpleGrid cols={{ base: 1, xs: 3 }} spacing="md">
            <Paper withBorder radius="md" p="md">
              <Text size="xl" fw={700}>
                {myBookings.length}
              </Text>
              <Text size="sm" c="dimmed">
                Мои брони
              </Text>
            </Paper>
            <Paper withBorder radius="md" p="md">
              <Text size="xl" fw={700}>
                {upcomingBookings.length}
              </Text>
              <Text size="sm" c="dimmed">
                Предстоящие
              </Text>
            </Paper>
            <Paper withBorder radius="md" p="md">
              <Text size="xl" fw={700}>
                {roomsCount}
              </Text>
              <Text size="sm" c="dimmed">
                Аудитории
              </Text>
            </Paper>
          </SimpleGrid>
          <Text size="sm" c="dimmed" mt="md">
            Дисциплин в справочнике: {disciplinesCount}. Данные обновляются при переходе в нужный
            раздел.
          </Text>
          {bookingsQuery.error ? (
            <Text size="sm" c="red" mt="sm">
              Бронирования недоступны: {describeApiError(bookingsQuery.error)}
            </Text>
          ) : null}
        </Card>
      </SimpleGrid>

      <Card withBorder shadow="sm" radius="md" padding="lg">
        <Group justify="space-between" mb="md">
          <Title order={4}>Ближайшие бронирования</Title>
          <Button variant="subtle" size="sm" onClick={() => navigate("/bookings")}>
            Все бронирования
          </Button>
        </Group>
        {bookingsQuery.isLoading ? <Text>Загрузка...</Text> : null}
        {upcomingBookings.length === 0 && !bookingsQuery.isLoading ? (
          <Text c="dimmed">Предстоящих бронирований нет.</Text>
        ) : null}
        {upcomingBookings.length > 0 ? (
          <Table striped highlightOnHover>
            <Table.Thead>
              <Table.Tr>
                <Table.Th>Группа</Table.Th>
                <Table.Th>Начало</Table.Th>
                <Table.Th>Конец</Table.Th>
                <Table.Th>Аудитория</Table.Th>
                <Table.Th>Статус</Table.Th>
              </Table.Tr>
            </Table.Thead>
            <Table.Tbody>
              {upcomingBookings.map((booking) => {
                const room = (roomsQuery.data ?? []).find((item) => item.id === booking.room_id);
                return (
                  <Table.Tr key={booking.id}>
                    <Table.Td>{booking.group_name}</Table.Td>
                    <Table.Td>{formatDate(booking.start_at)}</Table.Td>
                    <Table.Td>{formatDate(booking.end_at)}</Table.Td>
                    <Table.Td>{room ? `${room.name}, ${room.building}` : "Не найдена"}</Table.Td>
                    <Table.Td>
                      <Badge variant="light" color="green">
                        {booking.status}
                      </Badge>
                    </Table.Td>
                  </Table.Tr>
                );
              })}
            </Table.Tbody>
          </Table>
        ) : null}
      </Card>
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
    onSuccess: () => {
      showSuccessNotification("Вы вышли из системы");
    },
    onError: (mutationError) => {
      showErrorNotification(mutationError, "Не удалось выйти");
    },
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
    <AppShell header={{ height: 64 }} navbar={{ width: 250, breakpoint: "sm" }} padding="md">
      <AppShell.Header>
        <Group h="100%" px="md" justify="space-between">
          <Group gap="sm">
            <Title order={4}>Не занято?</Title>
            <Text size="sm" c="dimmed" visibleFrom="sm">
              Бронирование аудиторий
            </Text>
          </Group>
          <Group gap="xs">
            <ColorSchemeButton />
            <Badge variant="light" color="blue">
              {roleLabel(user.role)}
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
              variant={location.pathname === item.to ? "filled" : "light"}
              color={location.pathname === item.to ? "blue" : "gray"}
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
