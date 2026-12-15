import { apiRequest } from "./client";

export type Room = {
  id: string;
  building: string;
  name: string;
  floor: number | null;
  capacity: number;
  equipment: string[];
  is_active: boolean;
  created_at: string;
  updated_at: string;
};

export type RoomPayload = {
  building: string;
  name: string;
  floor: number | null;
  capacity: number;
  equipment: string[];
};

export type Discipline = {
  id: string;
  code: string;
  title: string;
  description: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
};

export type DisciplinePayload = {
  code: string;
  title: string;
  description?: string | null;
};

export type ScheduleEntry = {
  id: string;
  room_id: string;
  discipline_id: string;
  group_name: string;
  teacher_name: string | null;
  start_at: string;
  end_at: string;
  version: number;
  is_active: boolean;
  created_at: string;
  updated_at: string;
};

export type SchedulePayload = {
  room_id: string;
  discipline_id: string;
  group_name: string;
  teacher_name?: string | null;
  start_at: string;
  end_at: string;
};

type Page<T> = { items: T[]; total: number; limit: number; offset: number };

export async function listRooms(): Promise<Room[]> {
  const data = await apiRequest<Page<Room>>("/api/catalog/rooms?limit=100");
  return data.items;
}

export async function createRoom(payload: RoomPayload): Promise<Room> {
  return apiRequest<Room>("/api/catalog/rooms", { method: "POST", body: payload, csrf: true });
}

export async function listDisciplines(): Promise<Discipline[]> {
  const data = await apiRequest<Page<Discipline>>("/api/catalog/disciplines?limit=100");
  return data.items;
}

export async function createDiscipline(payload: DisciplinePayload): Promise<Discipline> {
  return apiRequest<Discipline>("/api/catalog/disciplines", {
    method: "POST",
    body: payload,
    csrf: true,
  });
}

export async function listSchedule(): Promise<ScheduleEntry[]> {
  const data = await apiRequest<Page<ScheduleEntry>>("/api/catalog/schedule?limit=100");
  return data.items;
}

export async function createScheduleEntry(payload: SchedulePayload): Promise<ScheduleEntry> {
  return apiRequest<ScheduleEntry>("/api/catalog/schedule", {
    method: "POST",
    body: payload,
    csrf: true,
  });
}
