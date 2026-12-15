import { AppShell, Badge, Container, Group, Stack, Text, Title } from "@mantine/core";

export function App() {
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
          <Badge variant="light" color="blue">
            MVP
          </Badge>
        </Group>
      </AppShell.Header>

      <AppShell.Main>
        <Container size="lg" py="xl">
          <Stack gap="md">
            <Title order={2}>Панель управления</Title>
            <Text c="dimmed">
              Фронтенд подключен. Следующий шаг: авторизация и работа с API.
            </Text>
          </Stack>
        </Container>
      </AppShell.Main>
    </AppShell>
  );
}
