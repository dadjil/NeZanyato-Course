import { apiRequest } from "./client";

export type NotificationItem = {
  id: string;
  user_id: string;
  title: string;
  body: string;
  type: string;
  is_read: boolean;
  read_at: string | null;
  created_at: string;
  updated_at: string;
};

export type NotificationPage = {
  items: NotificationItem[];
  total: number;
  limit: number;
  offset: number;
};

export type ICalToken = {
  id: string;
  user_id: string;
  token: string;
  is_active: boolean;
  last_used_at: string | null;
  created_at: string;
  updated_at: string;
};

export async function listNotifications(): Promise<NotificationItem[]> {
  const data = await apiRequest<NotificationPage>("/api/notifications");
  return data.items;
}

export async function markNotificationRead(id: string): Promise<NotificationItem> {
  return apiRequest<NotificationItem>(`/api/notifications/${id}/read`, {
    method: "PATCH",
    csrf: true,
  });
}

export async function getICalToken(): Promise<ICalToken> {
  return apiRequest<ICalToken>("/api/notifications/ical-token");
}

export async function createICalToken(): Promise<ICalToken> {
  return apiRequest<ICalToken>("/api/notifications/ical-token", {
    method: "POST",
    csrf: true,
  });
}
