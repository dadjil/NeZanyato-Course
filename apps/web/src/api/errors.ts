import { notifications } from "@mantine/notifications";
import { ApiError, type ValidationIssue } from "./client";

const FIELD_LABELS: Record<string, string> = {
  payload: "Тело запроса",
  settings: "Настройки сервиса",
  email: "Email",
  password: "Пароль",
  full_name: "Имя",
  room_id: "Аудитория",
  user_id: "Пользователь",
  discipline_id: "Дисциплина",
  group_name: "Группа",
  teacher_name: "Преподаватель",
  start_at: "Начало",
  end_at: "Конец",
  new_start_at: "Новое начало",
  new_end_at: "Новый конец",
  idempotency_key: "Ключ идемпотентности",
  reason: "Причина",
  building: "Корпус",
  name: "Название",
  title: "Название",
  code: "Код",
  description: "Описание",
  floor: "Этаж",
  capacity: "Вместимость",
  equipment: "Оборудование",
  csrf_token: "CSRF-токен",
};

function fieldName(issue: ValidationIssue): string | null {
  const parts = issue.loc ?? [];
  for (let index = parts.length - 1; index >= 0; index -= 1) {
    const part = parts[index];
    if (typeof part === "string" && part !== "body" && part !== "query" && part !== "path") {
      return FIELD_LABELS[part] ?? part;
    }
  }
  return null;
}

function translateMessage(message: string): string {
  const normalized = message.trim();

  if (normalized === "Field required") {
    return "обязательное поле";
  }
  if (normalized === "Value error, Value must not be blank") {
    return "значение не может быть пустым";
  }
  if (
    normalized.startsWith("value is not a valid email address") ||
    normalized.startsWith("Input should be a valid email address")
  ) {
    return "некорректный email";
  }
  if (normalized.startsWith("Input should be a valid UUID")) {
    return "некорректный идентификатор";
  }
  if (normalized.startsWith("Input should be a valid datetime")) {
    return "некорректная дата и время";
  }
  if (normalized.startsWith("JSON decode error")) {
    return "некорректный формат запроса";
  }
  if (normalized.startsWith("String should have at least")) {
    const match = normalized.match(/at least (\d+) characters/);
    return match ? `минимум ${match[1]} символа` : "слишком короткое значение";
  }
  if (normalized.startsWith("String should have at most")) {
    const match = normalized.match(/at most (\d+) characters/);
    return match ? `максимум ${match[1]} символов` : "слишком длинное значение";
  }
  if (normalized.startsWith("Input should be greater than or equal to")) {
    const match = normalized.match(/greater than or equal to (\d+)/);
    return match ? `минимум ${match[1]}` : "значение слишком маленькое";
  }
  if (normalized.startsWith("Input should be less than or equal to")) {
    const match = normalized.match(/less than or equal to (\d+)/);
    return match ? `максимум ${match[1]}` : "значение слишком большое";
  }

  return normalized;
}

function issueText(issue: ValidationIssue): string {
  const field = fieldName(issue);
  const message = translateMessage(issue.msg ?? "неверное значение");
  return field ? `${field}: ${message}` : message;
}

export function getFieldIssue(error: unknown, field: string): string | null {
  if (!(error instanceof ApiError)) return null;
  const issue = error.issues.find((item) => item.loc?.includes(field));
  if (!issue) return null;
  return issueText(issue);
}

export function describeApiError(error: unknown): string {
  if (!(error instanceof ApiError)) {
    return error instanceof Error ? error.message : "Непредвиденная ошибка";
  }

  if (error.code === "booking_overlap") {
    return "Временный конфликт: выбранное время уже занято другим бронированием.";
  }

  if (error.issues.length > 0) {
    const visible = error.issues.slice(0, 3).map(issueText);
    const hidden = error.issues.length - visible.length;
    return `${visible.join("; ")}${hidden > 0 ? `; и ещё ${hidden}` : ""}`;
  }

  if (error.status === 422) {
    return "Проверьте правильность заполнения полей.";
  }

  return error.message || `Ошибка запроса (код ${error.status})`;
}

export function showErrorNotification(error: unknown, title = "Ошибка запроса"): void {
  notifications.show({
    title,
    message: describeApiError(error),
    color: "red",
  });
}

export function showSuccessNotification(message: string, title = "Готово"): void {
  notifications.show({
    title,
    message,
    color: "green",
  });
}
