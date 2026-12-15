import {
  Alert,
  Badge,
  Button,
  Card,
  Group,
  Select,
  SimpleGrid,
  Stack,
  Table,
  Text,
  TextInput,
  Title,
} from "@mantine/core";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { cancelBooking, createBooking, listBookings } from "../api/booking";
import { listDisciplines, listRooms } from "../api/catalog";
import { ApiError } from "../api/client";
import { useCurrentUser } from "../auth/useCurrentUser";

function toIso(value: string): string {
  return new Date(value).toISOString();
}

function formatDate(value: string): string {
  return new Date(value).toLocaleString("ru-RU");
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

  const createMutation = useMutation({
    mutationFn: createBooking,
    onSuccess: async () => {
      setGroupName("");
      setTeacherName("");
      setStartAt("");
      setEndAt("");
      await queryClient.invalidateQueries({ queryKey: ["bookings"] });
    },
  });

  const cancelMutation = useMutation({
    mutationFn: (bookingId: string) => cancelBooking(bookingId, "Отменено пользователем"),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["bookings"] });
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

  const errorMessage =
    createMutation.error instanceof ApiError
      ? createMutation.error.message
      : createMutation.error
        ? "Не удалось создать бронь."
        : null;

  return (
    <Stack gap="lg">
      <div>
        <Title order={2}>Бронирования</Title>
        <Text c="dimmed">Создание и управление бронированиями аудиторий.</Text>
      </div>

      <Card withBorder radius="md" padding="lg">
        <Stack gap="sm">
          <Title order={4}>Новое бронирование</Title>
          {errorMessage ? <Alert color="red">{errorMessage}</Alert> : null}
          <SimpleGrid cols={{ base: 1, sm: 2, md: 3 }}>
            <Select label="Аудитория" data={roomOptions} value={roomId} onChange={setRoomId} searchable />
            <Select label="Дисциплина" data={disciplineOptions} value={disciplineId} onChange={setDisciplineId} searchable />
            <TextInput label="Группа" value={groupName} onChange={(e) => setGroupName(e.currentTarget.value)} />
            <TextInput label="Преподаватель" value={teacherName} onChange={(e) => setTeacherName(e.currentTarget.value)} />
            <TextInput label="Начало" type="datetime-local" value={startAt} onChange={(e) => setStartAt(e.currentTarget.value)} />
            <TextInput label="Конец" type="datetime-local" value={endAt} onChange={(e) => setEndAt(e.currentTarget.value)} />
          </SimpleGrid>
          <Group justify="flex-end">
            <Button
              loading={createMutation.isPending}
              onClick={() => {
                if (!roomId || !disciplineId || !startAt || !endAt || !user) return;
                createMutation.mutate({
                  room_id: roomId,
                  user_id: user.id,
                  discipline_id: disciplineId,
                  group_name: groupName,
                  teacher_name: teacherName || null,
                  start_at: toIso(startAt),
                  end_at: toIso(endAt),
                });
              }}
            >
              Забронировать
            </Button>
          </Group>
        </Stack>
      </Card>

      <Card withBorder radius="md" padding="lg">
        {bookingsQuery.isLoading ? <Text>Загрузка...</Text> : null}
        {bookingsQuery.error ? <Alert color="red">Не удалось загрузить бронирования.</Alert> : null}
        <Table striped highlightOnHover>
          <Table.Thead>
            <Table.Tr>
              <Table.Th>Группа</Table.Th>
              <Table.Th>Начало</Table.Th>
              <Table.Th>Конец</Table.Th>
              <Table.Th>Статус</Table.Th>
              <Table.Th>Действие</Table.Th>
            </Table.Tr>
          </Table.Thead>
          <Table.Tbody>
            {(bookingsQuery.data ?? []).map((booking) => (
              <Table.Tr key={booking.id}>
                <Table.Td>{booking.group_name}</Table.Td>
                <Table.Td>{formatDate(booking.start_at)}</Table.Td>
                <Table.Td>{formatDate(booking.end_at)}</Table.Td>
                <Table.Td>
                  <Badge color={statusColor(booking.status)} variant="light">
                    {booking.status}
                  </Badge>
                </Table.Td>
                <Table.Td>
                  {booking.status === "confirmed" ? (
                    <Button
                      size="xs"
                      variant="light"
                      color="red"
                      loading={cancelMutation.isPending}
                      onClick={() => cancelMutation.mutate(booking.id)}
                    >
                      Отменить
                    </Button>
                  ) : (
                    <Text size="sm" c="dimmed">Нет действий</Text>
                  )}
                </Table.Td>
              </Table.Tr>
            ))}
          </Table.Tbody>
        </Table>
      </Card>
    </Stack>
  );
}
