import {
  Alert,
  Badge,
  Button,
  Card,
  Group,
  Modal,
  Select,
  SegmentedControl,
  SimpleGrid,
  Stack,
  Table,
  Text,
  TextInput,
  Title,
} from "@mantine/core";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { cancelBooking, createBooking, listBookings, rescheduleBooking, type Booking } from "../api/booking";
import { listDisciplines, listRooms } from "../api/catalog";
import { describeApiError, showErrorNotification, showSuccessNotification } from "../api/errors";
import { useCurrentUser } from "../auth/useCurrentUser";

function randomId(): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return crypto.randomUUID();
  }
  if (typeof crypto !== "undefined" && typeof crypto.getRandomValues === "function") {
    const bytes = new Uint8Array(16);
    crypto.getRandomValues(bytes);
    bytes[6] = (bytes[6] & 0x0f) | 0x40;
    bytes[8] = (bytes[8] & 0x3f) | 0x80;
    const hex = Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("");
    return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`;
  }
  return `${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

function toIso(value: string): string {
  return new Date(value).toISOString();
}

function formatDate(value: string): string {
  return new Date(value).toLocaleString("ru-RU");
}

function toDatetimeLocal(value: string): string {
  const date = new Date(value);
  const offset = date.getTimezoneOffset() * 60000;
  return new Date(date.getTime() - offset).toISOString().slice(0, 16);
}

function statusColor(status: string): string {
  if (status === "confirmed") return "green";
  if (status === "cancelled") return "red";
  if (status === "rescheduled") return "yellow";
  return "gray";
}

export function BookingsPage() {
  const queryClient = useQueryClient();
  const { data: user } = useCurrentUser();
  const roomsQuery = useQuery({ queryKey: ["rooms"], queryFn: listRooms });
  const disciplinesQuery = useQuery({ queryKey: ["disciplines"], queryFn: listDisciplines });
  const bookingsQuery = useQuery({ queryKey: ["bookings"], queryFn: listBookings });

  const [roomId, setRoomId] = useState<string | null>(null);
  const [disciplineId, setDisciplineId] = useState<string | null>(null);
  const [groupName, setGroupName] = useState("");
  const [teacherName, setTeacherName] = useState("");
  const [startAt, setStartAt] = useState("");
  const [endAt, setEndAt] = useState("");
  const [scope, setScope] = useState<"all" | "mine">("all");
  const [idempotencyKey, setIdempotencyKey] = useState(() => randomId());
  const [rescheduleTarget, setRescheduleTarget] = useState<Booking | null>(null);
  const [newStartAt, setNewStartAt] = useState("");
  const [newEndAt, setNewEndAt] = useState("");

  const createMutation = useMutation({
    mutationFn: createBooking,
    onSuccess: async () => {
      setGroupName("");
      setTeacherName("");
      setStartAt("");
      setEndAt("");
      setIdempotencyKey(randomId());
      showSuccessNotification("Бронирование создано");
      await queryClient.invalidateQueries({ queryKey: ["bookings"] });
    },
    onError: (error) => {
      showErrorNotification(error, "Не удалось забронировать аудиторию");
    },
  });

  const cancelMutation = useMutation({
    mutationFn: (bookingId: string) => cancelBooking(bookingId, "Отменено пользователем"),
    onSuccess: async () => {
      showSuccessNotification("Бронирование отменено");
      await queryClient.invalidateQueries({ queryKey: ["bookings"] });
    },
    onError: (error) => {
      showErrorNotification(error, "Не удалось отменить бронирование");
    },
  });

  const rescheduleMutation = useMutation({
    mutationFn: (payload: { bookingId: string; newStartAt: string; newEndAt: string }) =>
      rescheduleBooking(payload.bookingId, payload.newStartAt, payload.newEndAt),
    onSuccess: async () => {
      setRescheduleTarget(null);
      showSuccessNotification("Бронирование перенесено");
      await queryClient.invalidateQueries({ queryKey: ["bookings"] });
    },
    onError: (error) => {
      showErrorNotification(error, "Не удалось перенести бронирование");
    },
  });

  const roomOptions = (roomsQuery.data ?? []).map((room) => ({
    value: room.id,
    label: `${room.name} (${room.building})`,
  }));
  const disciplineOptions = (disciplinesQuery.data ?? []).map((discipline) => ({
    value: discipline.id,
    label: `${discipline.code} - ${discipline.title}`,
  }));
  const roomName = (id: string) => {
    const room = (roomsQuery.data ?? []).find((item) => item.id === id);
    return room ? `${room.name}, ${room.building}` : "Не найдена";
  };
  const visibleBookings = (bookingsQuery.data ?? []).filter((booking) => {
    return scope === "all" || booking.user_id === user?.id;
  });

  const isRescheduleIntervalInvalid = Boolean(
    newStartAt && newEndAt && newEndAt <= newStartAt,
  );

  const errorMessage = createMutation.error ? describeApiError(createMutation.error) : null;
  const invalidInterval = Boolean(startAt && endAt && new Date(endAt) <= new Date(startAt));

  return (
    <Stack gap="lg">
      <div>
        <Title order={2}>Бронирования</Title>
        <Text c="dimmed">Создание и управление бронированиями аудиторий.</Text>
      </div>

      <Card withBorder shadow="sm" radius="md" padding="lg">
        <Stack gap="sm">
          <Title order={4}>Новое бронирование</Title>
          {errorMessage ? (
            <Alert color="red" title="Проверьте данные">
              {errorMessage}
            </Alert>
          ) : null}
          {invalidInterval ? (
            <Alert color="orange" title="Проверьте время">
              Конец бронирования должен быть позже начала.
            </Alert>
          ) : null}
          <SimpleGrid cols={{ base: 1, sm: 2, md: 3 }}>
            <Select
              label="Аудитория"
              data={roomOptions}
              value={roomId}
              onChange={setRoomId}
              searchable
            />
            <Select
              label="Дисциплина"
              data={disciplineOptions}
              value={disciplineId}
              onChange={setDisciplineId}
              searchable
            />
            <TextInput
              label="Группа"
              value={groupName}
              onChange={(event) => setGroupName(event.currentTarget.value)}
            />
            <TextInput
              label="Преподаватель"
              value={teacherName}
              onChange={(event) => setTeacherName(event.currentTarget.value)}
            />
            <TextInput
              label="Начало"
              type="datetime-local"
              value={startAt}
              onChange={(event) => setStartAt(event.currentTarget.value)}
            />
            <TextInput
              label="Конец"
              type="datetime-local"
              value={endAt}
              onChange={(event) => setEndAt(event.currentTarget.value)}
            />
          </SimpleGrid>
          <Text size="xs" c="dimmed">
            Ключ идемпотентности: {idempotencyKey.slice(0, 8)}
          </Text>
          <Group justify="flex-end">
            <Button
              loading={createMutation.isPending}
              disabled={!roomId || !disciplineId || !startAt || !endAt || !user || invalidInterval}
              onClick={() => {
                if (!roomId || !disciplineId || !startAt || !endAt || !user || invalidInterval) return;
                createMutation.mutate({
                  room_id: roomId,
                  user_id: user.id,
                  discipline_id: disciplineId,
                  group_name: groupName,
                  teacher_name: teacherName || null,
                  start_at: toIso(startAt),
                  end_at: toIso(endAt),
                  idempotency_key: idempotencyKey,
                });
              }}
            >
              Забронировать
            </Button>
          </Group>
        </Stack>
      </Card>

      <Card withBorder shadow="sm" radius="md" padding="lg">
        <Group justify="space-between" mb="md" wrap="wrap" gap="sm">
          <Title order={4}>Список бронирований</Title>
          <SegmentedControl
            value={scope}
            onChange={(value) => setScope(value as "all" | "mine")}
            data={[
              { label: "Все", value: "all" },
              { label: "Мои", value: "mine" },
            ]}
          />
        </Group>
        {bookingsQuery.isLoading ? <Text>Загрузка...</Text> : null}
        {bookingsQuery.error ? (
          <Alert color="red" title="Ошибка загрузки">
            {describeApiError(bookingsQuery.error)}
          </Alert>
        ) : null}
        <Table striped highlightOnHover>
          <Table.Thead>
            <Table.Tr>
              <Table.Th>Группа</Table.Th>
              <Table.Th>Аудитория</Table.Th>
              <Table.Th>Начало</Table.Th>
              <Table.Th>Конец</Table.Th>
              <Table.Th>Статус</Table.Th>
              <Table.Th>Действие</Table.Th>
            </Table.Tr>
          </Table.Thead>
          <Table.Tbody>
            {visibleBookings.map((booking) => (
              <Table.Tr key={booking.id}>
                <Table.Td>{booking.group_name}</Table.Td>
                <Table.Td>{roomName(booking.room_id)}</Table.Td>
                <Table.Td>{formatDate(booking.start_at)}</Table.Td>
                <Table.Td>{formatDate(booking.end_at)}</Table.Td>
                <Table.Td>
                  <Badge color={statusColor(booking.status)} variant="light">
                    {booking.status}
                  </Badge>
                </Table.Td>
                <Table.Td>
                  {booking.status === "confirmed" ? (
                    <Group gap="xs">
                      <Button
                        size="xs"
                        variant="light"
                        onClick={() => {
                          setRescheduleTarget(booking);
                          setNewStartAt(toDatetimeLocal(booking.start_at));
                          setNewEndAt(toDatetimeLocal(booking.end_at));
                        }}
                      >
                        Изменить
                      </Button>
                      <Button
                        size="xs"
                        variant="light"
                        color="red"
                        loading={cancelMutation.isPending}
                        onClick={() => cancelMutation.mutate(booking.id)}
                      >
                        Отменить
                      </Button>
                    </Group>
                  ) : (
                    <Text size="sm" c="dimmed">
                      Нет действий
                    </Text>
                  )}
                </Table.Td>
              </Table.Tr>
            ))}
          </Table.Tbody>
        </Table>
      </Card>

      <Modal
        opened={Boolean(rescheduleTarget)}
        onClose={() => setRescheduleTarget(null)}
        title="Перенести бронирование"
        centered
      >
        <Stack gap="sm">
          <TextInput
            label="Новое начало"
            type="datetime-local"
            value={newStartAt}
            onChange={(event) => setNewStartAt(event.currentTarget.value)}
          />
          <TextInput
            label="Новый конец"
            type="datetime-local"
            value={newEndAt}
            onChange={(event) => setNewEndAt(event.currentTarget.value)}
          />
          {isRescheduleIntervalInvalid ? (
            <Alert color="orange" title="Проверьте время">
              Время окончания должно быть позже времени начала.
            </Alert>
          ) : null}
          <Group justify="flex-end">
            <Button variant="default" onClick={() => setRescheduleTarget(null)}>
              Отмена
            </Button>
            <Button
              loading={rescheduleMutation.isPending}
              disabled={!rescheduleTarget || !newStartAt || !newEndAt || isRescheduleIntervalInvalid}
              onClick={() => {
                if (!rescheduleTarget || !newStartAt || !newEndAt || isRescheduleIntervalInvalid) {
                  return;
                }
                rescheduleMutation.mutate({
                  bookingId: rescheduleTarget.id,
                  newStartAt: toIso(newStartAt),
                  newEndAt: toIso(newEndAt),
                });
              }}
            >
              Сохранить
            </Button>
          </Group>
        </Stack>
      </Modal>
    </Stack>
  );
}
