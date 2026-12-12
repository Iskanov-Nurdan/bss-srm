import { api, cleanParams } from "./client";
import type { ISODateTime, Paginated, UUID } from "./types";

// Контракт §5c.1: занятия, посещаемость, оценки.
export const LESSON_STATUSES = ["planned", "held", "cancelled", "rescheduled"] as const;
export type LessonStatus = (typeof LESSON_STATUSES)[number];

export interface Lesson {
  id: UUID;
  group: { id: UUID; name: string };
  schedule_id: UUID | null;
  starts_at: ISODateTime;
  ends_at: ISODateTime;
  room: { id: UUID; name: string } | null;
  teacher: { id: UUID; full_name: string };
  substitute_for: { id: UUID; full_name: string } | null;
  topic: string;
  status: LessonStatus;
  cancel_reason: string | null;
  rescheduled_from_id: UUID | null;
  held_at: ISODateTime | null;
}
export interface TeacherShort {
  id: UUID;
  full_name: string;
}
export interface RoomShort {
  id: UUID;
  name: string;
}
export interface LessonWrite {
  group_id: UUID;
  teacher_id: UUID;
  starts_at: ISODateTime;
  ends_at: ISODateTime;
  room_id?: UUID | null;
  topic?: string;
}
export interface LessonReschedule {
  starts_at: ISODateTime;
  ends_at: ISODateTime;
  room_id?: UUID | null;
  teacher_id?: UUID;
  reason?: string;
}

type Params = Record<string, unknown>;
const get = async <R>(url: string, params?: Params): Promise<R> => (await api.get<R>(url, { params: cleanParams(params) })).data;
const post = async <R>(url: string, body: unknown = {}): Promise<R> => (await api.post<R>(url, body)).data;
const patch = async <R>(url: string, body: unknown): Promise<R> => (await api.patch<R>(url, body)).data;

export const lessonsApi = {
  list: (p?: Params) => get<Paginated<Lesson>>("/lessons/", p),
  get: (id: UUID) => get<Lesson>(`/lessons/${id}/`),
  create: (b: LessonWrite) => post<Lesson>("/lessons/", b),
  patch: (id: UUID, b: { topic?: string; room_id?: UUID | null; teacher_id?: UUID }) => patch<Lesson>(`/lessons/${id}/`, b),
  hold: (id: UUID, topic: string) => post<Lesson>(`/lessons/${id}/hold/`, { topic }),
  cancel: (id: UUID, reason: string) => post<Lesson>(`/lessons/${id}/cancel/`, { reason }),
  reschedule: (id: UUID, b: LessonReschedule) => post<Lesson>(`/lessons/${id}/reschedule/`, b),
  archive: async (id: UUID): Promise<void> => {
    await api.delete(`/lessons/${id}/`);
  },
  teachers: (p?: Params) => get<Paginated<TeacherShort>>("/teachers/", p),
  rooms: (p?: Params) => get<Paginated<RoomShort>>("/rooms/", p),
};

