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
import { createScheduleEntry, listDisciplines, listRooms, listSchedule } from "../api/catalog";
import { describeApiError, showErrorNotification, showSuccessNotification } from "../api/errors";
import { useCurrentUser } from "../auth/useCurrentUser";

function toIso(value: string): string {
  return new Date(value).toISOString();
}

function formatDate(value: string): string {
  return new Date(value).toLocaleString("ru-RU");
}

export function SchedulePage() {
  const queryClient = useQueryClient();
  const { data: user } = useCurrentUser();
  const canManage = user?.role === "admin" || user?.role === "teacher";

  const roomsQuery = useQuery({ queryKey: ["rooms"], queryFn: listRooms });
  const disciplinesQuery = useQuery({ queryKey: ["disciplines"], queryFn: listDisciplines });
  const scheduleQuery = useQuery({ queryKey: ["schedule"], queryFn: listSchedule });

  const [roomId, setRoomId] = useState<string | null>(null);
  const [disciplineId, setDisciplineId] = useState<string | null>(null);
  const [groupName, setGroupName] = useState("");
  const [teacherName, setTeacherName] = useState("");
  const [startAt, setStartAt] = useState("");
  const [endAt, setEndAt] = useState("");

  const createMutation = useMutation({
    mutationFn: createScheduleEntry,
    onSuccess: async () => {
      setGroupName("");
      setTeacherName("");
      setStartAt("");
      setEndAt("");
      showSuccessNotification("Запись расписания создана");
      await queryClient.invalidateQueries({ queryKey: ["schedule"] });
    },
    onError: (error) => {
      showErrorNotification(error, "Не удалось создать запись расписания");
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

  const errorMessage = createMutation.error ? describeApiError(createMutation.error) : null;
  const invalidInterval = Boolean(startAt && endAt && new Date(endAt) <= new Date(startAt));

  return (
    <Stack gap="lg">
      <div>
        <Title order={2}>Расписание</Title>
        <Text c="dimmed">Занятия по аудиториям и группам.</Text>
      </div>

      {canManage ? (
        <Card withBorder shadow="sm" radius="md" padding="lg">
          <Stack gap="sm">
            <Title order={4}>Добавить занятие</Title>
            {errorMessage ? (
              <Alert color="red" title="Проверьте поля">
                {errorMessage}
              </Alert>
            ) : null}
            {invalidInterval ? (
              <Alert color="orange" title="Проверьте время">
                Конец занятия должен быть позже начала.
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
            <Group justify="flex-end">
              <Button
                loading={createMutation.isPending}
                disabled={!roomId || !disciplineId || !startAt || !endAt || invalidInterval}
                onClick={() => {
                  if (!roomId || !disciplineId || !startAt || !endAt || invalidInterval) return;
                  createMutation.mutate({
                    room_id: roomId,
                    discipline_id: disciplineId,
                    group_name: groupName,
                    teacher_name: teacherName || null,
                    start_at: toIso(startAt),
                    end_at: toIso(endAt),
                  });
                }}
              >
                Создать
              </Button>
            </Group>
          </Stack>
        </Card>
      ) : null}

      <Card withBorder shadow="sm" radius="md" padding="lg">
        {scheduleQuery.isLoading ? <Text>Загрузка...</Text> : null}
        {scheduleQuery.error ? (
          <Alert color="red" title="Ошибка загрузки">
            {describeApiError(scheduleQuery.error)}
          </Alert>
        ) : null}
        <Table striped highlightOnHover>
          <Table.Thead>
            <Table.Tr>
              <Table.Th>Группа</Table.Th>
              <Table.Th>Преподаватель</Table.Th>
              <Table.Th>Начало</Table.Th>
              <Table.Th>Конец</Table.Th>
              <Table.Th>Аудитория</Table.Th>
              <Table.Th>Статус</Table.Th>
            </Table.Tr>
          </Table.Thead>
          <Table.Tbody>
            {(scheduleQuery.data ?? []).map((entry) => {
              const room = (roomsQuery.data ?? []).find((item) => item.id === entry.room_id);
              return (
                <Table.Tr key={entry.id}>
                  <Table.Td>{entry.group_name}</Table.Td>
                  <Table.Td>{entry.teacher_name ?? "-"}</Table.Td>
                  <Table.Td>{formatDate(entry.start_at)}</Table.Td>
                  <Table.Td>{formatDate(entry.end_at)}</Table.Td>
                  <Table.Td>
                    {room ? `${room.name} (${room.building})` : entry.room_id.slice(0, 8)}
                  </Table.Td>
                  <Table.Td>
                    <Badge color={entry.is_active ? "green" : "gray"} variant="light">
                      {entry.is_active ? "активно" : "архив"}
                    </Badge>
                  </Table.Td>
                </Table.Tr>
              );
            })}
          </Table.Tbody>
        </Table>
      </Card>
    </Stack>
  );
}
