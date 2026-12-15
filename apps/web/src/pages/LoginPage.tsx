import {
  Alert,
  Anchor,
  Button,
  Container,
  Group,
  Paper,
  PasswordInput,
  Stack,
  Text,
  TextInput,
  Title,
} from "@mantine/core";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { login, register } from "../api/auth";
import { describeApiError, getFieldIssue, showErrorNotification } from "../api/errors";
import { ColorSchemeButton } from "../components/ColorSchemeButton";

export function LoginPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [fullName, setFullName] = useState("");
  const [password, setPassword] = useState("");

  const mutation = useMutation({
    mutationFn: async () => {
      if (mode === "register") {
        return register({ email, password, full_name: fullName });
      }
      return login({ email, password });
    },
    onSuccess: async (user) => {
      queryClient.setQueryData(["current-user"], user);
      await navigate("/");
    },
    onError: (error) => {
      showErrorNotification(error, mode === "login" ? "Не удалось войти" : "Не удалось зарегистрироваться");
    },
  });

  const errorMessage = mutation.error ? describeApiError(mutation.error) : null;
  const emailError = mutation.error ? getFieldIssue(mutation.error, "email") : null;
  const passwordError = mutation.error ? getFieldIssue(mutation.error, "password") : null;
  const fullNameError = mutation.error && mode === "register" ? getFieldIssue(mutation.error, "full_name") : null;

  return (
    <Container size={460} py={48}>
      <Group justify="flex-end" mb="md">
        <ColorSchemeButton />
      </Group>
      <Title order={2} mb="xs">
        Не занято?
      </Title>
      <Text c="dimmed" mb="lg">
        Сервис бронирования аудиторий и управления расписанием.
      </Text>
      <Paper withBorder shadow="md" p="lg" radius="md">
        <form
          onSubmit={(event) => {
            event.preventDefault();
            mutation.mutate();
          }}
        >
          <Stack>
            <Title order={4}>{mode === "login" ? "Вход в систему" : "Регистрация"}</Title>
            {errorMessage ? (
              <Alert color="red" title="Проверьте данные">
                {errorMessage}
              </Alert>
            ) : null}
            {mode === "register" ? (
              <TextInput
                label="Имя"
                value={fullName}
                onChange={(event) => setFullName(event.currentTarget.value)}
                required
                error={fullNameError}
              />
            ) : null}
            <TextInput
              label="Email"
              placeholder="user@example.com"
              value={email}
              onChange={(event) => setEmail(event.currentTarget.value)}
              required
              error={emailError}
            />
            <PasswordInput
              label="Пароль"
              value={password}
              onChange={(event) => setPassword(event.currentTarget.value)}
              required
              error={passwordError}
              description={mode === "register" ? "Минимум 12 символов" : undefined}
            />
            <Button type="submit" loading={mutation.isPending}>
              {mode === "login" ? "Войти" : "Создать аккаунт"}
            </Button>
            <Anchor
              component="button"
              type="button"
              size="sm"
              onClick={() => {
                mutation.reset();
                setMode(mode === "login" ? "register" : "login");
              }}
            >
              {mode === "login" ? "Нет аккаунта? Зарегистрироваться" : "Уже есть аккаунт? Войти"}
            </Anchor>
          </Stack>
        </form>
      </Paper>
    </Container>
  );
}
