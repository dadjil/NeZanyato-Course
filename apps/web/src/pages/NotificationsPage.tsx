import {
  Alert,
  Badge,
  Button,
  Card,
  Code,
  Group,
  Stack,
  Table,
  Text,
  Title,
} from "@mantine/core";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ApiError } from "../api/client";
import { describeApiError, showErrorNotification, showSuccessNotification } from "../api/errors";
import {
  createICalToken,
  getICalToken,
  listNotifications,
  markNotificationRead,
} from "../api/notifications";

function formatDate(value: string): string {
  return new Date(value).toLocaleString("ru-RU");
}

export function NotificationsPage() {
  const queryClient = useQueryClient();
  const notificationsQuery = useQuery({ queryKey: ["notifications"], queryFn: listNotifications });
  const tokenQuery = useQuery({
    queryKey: ["ical-token"],
    queryFn: getICalToken,
    retry: (failureCount, error) => {
      if (error instanceof ApiError && error.status === 404) return false;
      return failureCount < 1;
    },
  });

  const markReadMutation = useMutation({
    mutationFn: markNotificationRead,
    onSuccess: async () => {
      showSuccessNotification("Уведомление отмечено прочитанным");
      await queryClient.invalidateQueries({ queryKey: ["notifications"] });
    },
    onError: (error) => {
      showErrorNotification(error, "Не удалось обновить уведомление");
    },
  });

  const createTokenMutation = useMutation({
    mutationFn: createICalToken,
    onSuccess: async () => {
      showSuccessNotification("Токен календаря создан");
      await queryClient.invalidateQueries({ queryKey: ["ical-token"] });
    },
    onError: (error) => {
      showErrorNotification(error, "Не удалось создать токен");
    },
  });

  const tokenMissing = tokenQuery.error instanceof ApiError && tokenQuery.error.status === 404;
  const token = tokenQuery.data;
  const feedUrl = token ? `${window.location.origin}/api/notifications/ical/${token.token}` : null;

  return (
    <Stack gap="lg">
      <div>
        <Title order={2}>Уведомления</Title>
        <Text c="dimmed">Личные уведомления и подписка на календарь.</Text>
      </div>

      <Card withBorder shadow="sm" radius="md" padding="lg">
        <Stack gap="sm">
          <Group justify="space-between">
            <Title order={4}>iCal подписка</Title>
            {tokenMissing ? (
              <Button loading={createTokenMutation.isPending} onClick={() => createTokenMutation.mutate()}>
                Создать токен
              </Button>
            ) : null}
          </Group>
          {tokenQuery.isLoading ? <Text>Загрузка...</Text> : null}
          {tokenQuery.error && !tokenMissing ? (
            <Alert color="red" title="Ошибка загрузки">
              {describeApiError(tokenQuery.error)}
            </Alert>
          ) : null}
          {tokenMissing ? <Text c="dimmed">Токен еще не создан.</Text> : null}
          {feedUrl ? (
            <Stack gap={4}>
              <Text size="sm">Ссылка на календарь:</Text>
              <Code block>{feedUrl}</Code>
            </Stack>
          ) : null}
        </Stack>
      </Card>

      <Card withBorder shadow="sm" radius="md" padding="lg">
        <Stack gap="sm">
          <Title order={4}>Список уведомлений</Title>
          {notificationsQuery.isLoading ? <Text>Загрузка...</Text> : null}
          {notificationsQuery.error ? (
            <Alert color="red" title="Ошибка загрузки">
              {describeApiError(notificationsQuery.error)}
            </Alert>
          ) : null}
          <Table striped highlightOnHover>
            <Table.Thead>
              <Table.Tr>
                <Table.Th>Заголовок</Table.Th>
                <Table.Th>Тип</Table.Th>
                <Table.Th>Дата</Table.Th>
                <Table.Th>Статус</Table.Th>
                <Table.Th>Действие</Table.Th>
              </Table.Tr>
            </Table.Thead>
            <Table.Tbody>
              {(notificationsQuery.data ?? []).map((item) => (
                <Table.Tr key={item.id}>
                  <Table.Td>
                    <Text fw={500}>{item.title}</Text>
                    <Text size="sm" c="dimmed">
                      {item.body}
                    </Text>
                  </Table.Td>
                  <Table.Td>{item.type}</Table.Td>
                  <Table.Td>{formatDate(item.created_at)}</Table.Td>
                  <Table.Td>
                    <Badge color={item.is_read ? "gray" : "blue"} variant="light">
                      {item.is_read ? "прочитано" : "новое"}
                    </Badge>
                  </Table.Td>
                  <Table.Td>
                    {!item.is_read ? (
                      <Button
                        size="xs"
                        variant="light"
                        loading={markReadMutation.isPending}
                        onClick={() => markReadMutation.mutate(item.id)}
                      >
                        Прочитано
                      </Button>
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
        </Stack>
      </Card>
    </Stack>
  );
}
