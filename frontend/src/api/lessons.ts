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

export const ATTENDANCE_STATUSES = ["present", "late", "absent", "excused"] as const;
export type AttendanceStatus = (typeof ATTENDANCE_STATUSES)[number];
export interface AttendanceRow {
  enrollment_id: UUID;
  student: { id: UUID; full_name: string };
  status: AttendanceStatus | null;
  note: string;
}
export interface AttendanceRecord {
  enrollment_id: UUID;
  status: AttendanceStatus;
  note: string;
}
export interface AttendanceSheet {
  lesson: Lesson;
  records: AttendanceRow[];
}
export interface Assessment {
  id: UUID;
  group: { id: UUID; name: string };
  kind: string;
  title: string;
  max_score: string;
  weight: string;
  held_at: ISODateTime | null;
  status: "draft" | "published";
  published_at: ISODateTime | null;
}
export interface Grade {
  id: UUID;
  assessment_id: UUID;
  enrollment_id: UUID;
  student: { id: UUID; full_name: string };
  score: string | null;
  mark: string;
  comment: string;
  lock_version: number;
  updated_at: ISODateTime;
}
export interface GradeWrite {
  enrollment_id: UUID;
  score: string | null;
  mark: string;
  comment: string;
  lock_version?: number;
  reason?: string;
}
export interface GradeChange {
  id: UUID;
  old_score: string | null;
  new_score: string | null;
  old_mark: string;
  new_mark: string;
  reason: string;
  changed_by_id: UUID | null;
  created_at: ISODateTime;
}

type Params = Record<string, unknown>;
const get = async <R>(url: string, params?: Params): Promise<R> => (await api.get<R>(url, { params: cleanParams(params) })).data;
const post = async <R>(url: string, body: unknown = {}): Promise<R> => (await api.post<R>(url, body)).data;
const patch = async <R>(url: string, body: unknown): Promise<R> => (await api.patch<R>(url, body)).data;
const put = async <R>(url: string, body: unknown): Promise<R> => (await api.put<R>(url, body)).data;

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
  attendance: (lessonId: UUID) => get<AttendanceSheet>(`/lessons/${lessonId}/attendance/`),
  markAttendance: (lessonId: UUID, records: AttendanceRecord[]) => put<AttendanceSheet>(`/lessons/${lessonId}/attendance/`, { records }),
  assessments: (p?: Params) => get<Paginated<Assessment>>("/assessments/", p),
  createAssessment: (b: { group_id: UUID; title: string; max_score: string }) => post<Assessment>("/assessments/", b),
  grades: (assessmentId: UUID) => get<{ assessment: Assessment; grades: Grade[] }>(`/assessments/${assessmentId}/grades/`),
  putGrade: (assessmentId: UUID, grade: GradeWrite) => put<unknown>(`/assessments/${assessmentId}/grades/`, { grades: [grade] }),
  gradeHistory: (gradeId: UUID) => get<GradeChange[]>(`/grades/${gradeId}/history/`),
};

