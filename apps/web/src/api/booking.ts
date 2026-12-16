import { apiRequest } from "./client";

export type Booking = {
  id: string;
  room_id: string;
  user_id: string;
  discipline_id: string;
  group_name: string;
  teacher_name: string | null;
  start_at: string;
  end_at: string;
  status: string;
  cancel_reason: string | null;
  idempotency_key: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
};

export type BookingPayload = {
  room_id: string;
  user_id: string;
  discipline_id: string;
  group_name: string;
  teacher_name?: string | null;
  start_at: string;
  end_at: string;
  idempotency_key?: string | null;
};

export type BookingPage = {
  items: Booking[];
  total: number;
  limit: number;
  offset: number;
};

export async function listBookings(): Promise<Booking[]> {
  const data = await apiRequest<BookingPage | Booking[]>("/api/booking/bookings");
  return Array.isArray(data) ? data : data.items;
}

export async function createBooking(payload: BookingPayload): Promise<Booking> {
  return apiRequest<Booking>("/api/booking/bookings", {
    method: "POST",
    body: payload,
    csrf: true,
  });
}

export async function cancelBooking(bookingId: string, reason?: string): Promise<Booking> {
  return apiRequest<Booking>(`/api/booking/bookings/${bookingId}/cancel`, {
    method: "PATCH",
    body: { reason: reason ?? null },
    csrf: true,
  });
}

export async function rescheduleBooking(
  bookingId: string,
  newStartAt: string,
  newEndAt: string,
): Promise<Booking> {
  return apiRequest<Booking>(`/api/booking/bookings/${bookingId}/reschedule`, {
    method: "PATCH",
    body: { new_start_at: newStartAt, new_end_at: newEndAt },
    csrf: true,
  });
}
