import {
  Alert,
  Button,
  Container,
  Paper,
  PasswordInput,
  Stack,
  TextInput,
  Title,
} from "@mantine/core";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { login } from "../api/auth";
import { ApiError } from "../api/client";

export function LoginPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");

  const mutation = useMutation({
    mutationFn: login,
    onSuccess: async (user) => {
      queryClient.setQueryData(["current-user"], user);
      await navigate("/");
    },
  });

  const errorMessage =
    mutation.error instanceof ApiError
      ? mutation.error.message
      : mutation.error
        ? "Не удалось выполнить вход."
        : null;

  return (
    <Container size={420} py="xl">
      <Title order={2} mb="md">
        Вход в систему
      </Title>
      <Paper withBorder shadow="sm" p="lg" radius="md">
        <form
          onSubmit={(event) => {
            event.preventDefault();
            mutation.mutate({ email, password });
          }}
        >
          <Stack>
            {errorMessage ? <Alert color="red">{errorMessage}</Alert> : null}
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
              Войти
            </Button>
          </Stack>
        </form>
      </Paper>
    </Container>
  );
}
