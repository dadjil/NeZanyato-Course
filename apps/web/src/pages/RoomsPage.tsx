import {
  Alert,
  Badge,
  Button,
  Card,
  Group,
  NumberInput,
  SimpleGrid,
  Stack,
  Table,
  Text,
  TextInput,
  Title,
} from "@mantine/core";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { createRoom, listRooms } from "../api/catalog";
import { ApiError } from "../api/client";
import { useCurrentUser } from "../auth/useCurrentUser";

export function RoomsPage() {
  const queryClient = useQueryClient();
  const { data: user } = useCurrentUser();
  const roomsQuery = useQuery({ queryKey: ["rooms"], queryFn: listRooms });
  const [name, setName] = useState("");
  const [building, setBuilding] = useState("");
  const [capacity, setCapacity] = useState<number | string>(30);
  const [floor, setFloor] = useState<number | string>("");

  const canManage = user?.role === "admin" || user?.role === "teacher";

  const createMutation = useMutation({
    mutationFn: createRoom,
    onSuccess: async () => {
      setName("");
      setBuilding("");
      setCapacity(30);
      setFloor("");
      await queryClient.invalidateQueries({ queryKey: ["rooms"] });
    },
  });

  const errorMessage =
    createMutation.error instanceof ApiError
      ? createMutation.error.message
      : createMutation.error
        ? "Не удалось создать аудиторию."
        : null;

  return (
    <Stack gap="lg">
      <Group justify="space-between">
        <div>
          <Title order={2}>Аудитории</Title>
          <Text c="dimmed">Список аудиторий и их параметры.</Text>
        </div>
      </Group>

      {canManage ? (
        <Card withBorder radius="md" padding="lg">
          <Stack gap="sm">
            <Title order={4}>Добавить аудиторию</Title>
            {errorMessage ? <Alert color="red">{errorMessage}</Alert> : null}
            <SimpleGrid cols={{ base: 1, sm: 2, md: 4 }}>
              <TextInput label="Название" value={name} onChange={(e) => setName(e.currentTarget.value)} required />
              <TextInput label="Корпус" value={building} onChange={(e) => setBuilding(e.currentTarget.value)} required />
              <NumberInput label="Вместимость" value={capacity} onChange={setCapacity} min={1} required />
              <NumberInput label="Этаж" value={floor} onChange={setFloor} />
            </SimpleGrid>
            <Group justify="flex-end">
              <Button
                loading={createMutation.isPending}
                onClick={() =>
                  createMutation.mutate({
                    name,
                    building,
                    capacity: Number(capacity),
                    floor: floor === "" ? null : Number(floor),
                    equipment: [],
                  })
                }
              >
                Создать
              </Button>
            </Group>
          </Stack>
        </Card>
      ) : null}

      <Card withBorder radius="md" padding="lg">
        {roomsQuery.isLoading ? <Text>Загрузка...</Text> : null}
        {roomsQuery.error ? <Alert color="red">Не удалось загрузить аудитории.</Alert> : null}
        <Table striped highlightOnHover>
          <Table.Thead>
            <Table.Tr>
              <Table.Th>Название</Table.Th>
              <Table.Th>Корпус</Table.Th>
              <Table.Th>Этаж</Table.Th>
              <Table.Th>Вместимость</Table.Th>
              <Table.Th>Статус</Table.Th>
            </Table.Tr>
          </Table.Thead>
          <Table.Tbody>
            {(roomsQuery.data ?? []).map((room) => (
              <Table.Tr key={room.id}>
                <Table.Td>{room.name}</Table.Td>
                <Table.Td>{room.building}</Table.Td>
                <Table.Td>{room.floor ?? "-"}</Table.Td>
                <Table.Td>{room.capacity}</Table.Td>
                <Table.Td>
                  <Badge color={room.is_active ? "green" : "gray"} variant="light">
                    {room.is_active ? "активна" : "архив"}
                  </Badge>
                </Table.Td>
              </Table.Tr>
            ))}
          </Table.Tbody>
        </Table>
      </Card>
    </Stack>
  );
}
