import {
  Alert,
  Badge,
  Button,
  Card,
  Group,
  SimpleGrid,
  Stack,
  Table,
  Text,
  TextInput,
  Title,
} from "@mantine/core";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { createDiscipline, listDisciplines } from "../api/catalog";
import { ApiError } from "../api/client";
import { useCurrentUser } from "../auth/useCurrentUser";

export function DisciplinesPage() {
  const queryClient = useQueryClient();
  const { data: user } = useCurrentUser();
  const canManage = user?.role === "admin" || user?.role === "teacher";
  const query = useQuery({ queryKey: ["disciplines"], queryFn: listDisciplines });

  const [code, setCode] = useState("");
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");

  const createMutation = useMutation({
    mutationFn: createDiscipline,
    onSuccess: async () => {
      setCode("");
      setTitle("");
      setDescription("");
      await queryClient.invalidateQueries({ queryKey: ["disciplines"] });
    },
  });

  const errorMessage =
    createMutation.error instanceof ApiError
      ? createMutation.error.message
      : createMutation.error
        ? "Не удалось создать дисциплину."
        : null;

  return (
    <Stack gap="lg">
      <div>
        <Title order={2}>Дисциплины</Title>
        <Text c="dimmed">Справочник дисциплин для расписания и бронирований.</Text>
      </div>

      {canManage ? (
        <Card withBorder radius="md" padding="lg">
          <Stack gap="sm">
            <Title order={4}>Добавить дисциплину</Title>
            {errorMessage ? <Alert color="red">{errorMessage}</Alert> : null}
            <SimpleGrid cols={{ base: 1, sm: 3 }}>
              <TextInput label="Код" value={code} onChange={(e) => setCode(e.currentTarget.value)} placeholder="MATH-101" />
              <TextInput label="Название" value={title} onChange={(e) => setTitle(e.currentTarget.value)} />
              <TextInput label="Описание" value={description} onChange={(e) => setDescription(e.currentTarget.value)} />
            </SimpleGrid>
            <Group justify="flex-end">
              <Button
                loading={createMutation.isPending}
                onClick={() => createMutation.mutate({ code, title, description: description || null })}
              >
                Создать
              </Button>
            </Group>
          </Stack>
        </Card>
      ) : null}

      <Card withBorder radius="md" padding="lg">
        {query.isLoading ? <Text>Загрузка...</Text> : null}
        {query.error ? <Alert color="red">Не удалось загрузить дисциплины.</Alert> : null}
        <Table striped highlightOnHover>
          <Table.Thead>
            <Table.Tr>
              <Table.Th>Код</Table.Th>
              <Table.Th>Название</Table.Th>
              <Table.Th>Описание</Table.Th>
              <Table.Th>Статус</Table.Th>
            </Table.Tr>
          </Table.Thead>
          <Table.Tbody>
            {(query.data ?? []).map((item) => (
              <Table.Tr key={item.id}>
                <Table.Td>{item.code}</Table.Td>
                <Table.Td>{item.title}</Table.Td>
                <Table.Td>{item.description ?? "-"}</Table.Td>
                <Table.Td>
                  <Badge color={item.is_active ? "green" : "gray"} variant="light">
                    {item.is_active ? "активна" : "архив"}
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
