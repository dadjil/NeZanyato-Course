import {
  Alert,
  Anchor,
  Button,
  Container,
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
import { ApiError } from "../api/client";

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
  });

  const errorMessage =
    mutation.error instanceof ApiError
      ? mutation.error.message
      : mutation.error
        ? "Не удалось выполнить запрос."
        : null;

  return (
    <Container size={460} py={60}>
      <Title order={2} mb="xs">
        Не занято?
      </Title>
      <Text c="dimmed" mb="lg">
        Сервис бронирования аудиторий и управления расписанием.
      </Text>
      <Paper withBorder shadow="sm" p="lg" radius="md">
        <form
          onSubmit={(event) => {
            event.preventDefault();
            mutation.mutate();
          }}
        >
          <Stack>
            <Title order={4}>{mode === "login" ? "Вход в систему" : "Регистрация"}</Title>
            {errorMessage ? <Alert color="red">{errorMessage}</Alert> : null}
            {mode === "register" ? (
              <TextInput
                label="Имя"
                value={fullName}
                onChange={(event) => setFullName(event.currentTarget.value)}
                required
              />
            ) : null}
            <TextInput
              label="Email"
              placeholder="user@example.com"
              value={email}
              onChange={(event) => setEmail(event.currentTarget.value)}
              required
            />
            <PasswordInput
              label="Пароль"
              value={password}
              onChange={(event) => setPassword(event.currentTarget.value)}
              required
            />
            <Button type="submit" loading={mutation.isPending}>
              {mode === "login" ? "Войти" : "Создать аккаунт"}
            </Button>
            <Anchor
              component="button"
              type="button"
              size="sm"
              onClick={() => setMode(mode === "login" ? "register" : "login")}
            >
              {mode === "login" ? "Нет аккаунта? Зарегистрироваться" : "Уже есть аккаунт? Войти"}
            </Anchor>
          </Stack>
        </form>
      </Paper>
    </Container>
  );
}
