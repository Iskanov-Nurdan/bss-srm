import { api, cleanParams } from "./client";
import type { ISODate, ISODateTime, Paginated, UUID } from "./types";

// Контракт §5c. Деньги — строкой (KGS).
export const STUDENT_STATUSES = ["applicant", "active", "paused", "graduated", "expelled", "archived"] as const;
export type StudentStatus = (typeof STUDENT_STATUSES)[number];
export const GROUP_STATUSES = ["planned", "active", "finished", "cancelled"] as const;
export type GroupStatus = (typeof GROUP_STATUSES)[number];
export type EnrollmentStatus = "active" | "completed" | "dropped";

export interface EduBranch {
  id: UUID;
  name: string;
}
export interface PersonContact {
  kind: "phone" | "email" | "telegram" | "whatsapp" | "address";
  value: string;
  is_primary?: boolean;
}
export interface EduEnrollment {
  id: UUID;
  student: { id: UUID; full_name: string };
  group: { id: UUID; name: string };
  status: EnrollmentStatus;
  start_date: ISODate;
  end_date: ISODate | null;
  price: string;
  note: string;
}
export interface StudentListItem {
  id: UUID;
  person_id: UUID;
  full_name: string;
  birth_date: ISODate | null;
  phones: string[];
  branch: EduBranch;
  status: StudentStatus;
  source: string;
  created_at: ISODateTime;
}
export interface StudentDetail extends StudentListItem {
  note: string;
  history: { from_status: StudentStatus | null; to_status: StudentStatus; reason: string; created_at: ISODateTime }[];
  enrollments: EduEnrollment[];
}
export interface StudentCreate {
  branch_id: UUID;
  person_id?: UUID;
  person?: {
    last_name: string;
    first_name: string;
    middle_name?: string;
    birth_date?: ISODate | null;
    contacts?: PersonContact[];
  };
  source?: string;
  note?: string;
  force?: boolean;
}
export interface Course {
  id: UUID;
  name: string;
  description: string;
  duration_hours: number | null;
  base_price: string;
  is_active: boolean;
}
export interface CourseWrite {
  name: string;
  description?: string;
  duration_hours?: number | null;
  base_price?: string;
  is_active?: boolean;
}
export interface EduGroup {
  id: UUID;
  name: string;
  course: { id: UUID; name: string };
  branch: EduBranch;
  capacity: number;
  taken: number;
  free: number;
  start_date: ISODate | null;
  end_date: ISODate | null;
  status: GroupStatus;
}
export interface GroupWrite {
  course_id?: UUID;
  branch_id?: UUID;
  name: string;
  capacity?: number;
  start_date?: ISODate | null;
  end_date?: ISODate | null;
}
export interface EnrollmentCreate {
  student_id: UUID;
  group_id: UUID;
  start_date?: ISODate;
  price?: string;
  note?: string;
}

type Params = Record<string, unknown>;
const get = async <R>(url: string, params?: Params): Promise<R> => (await api.get<R>(url, { params: cleanParams(params) })).data;
const post = async <R>(url: string, body: unknown = {}): Promise<R> => (await api.post<R>(url, body)).data;
const patch = async <R>(url: string, body: unknown): Promise<R> => (await api.patch<R>(url, body)).data;
const del = async (url: string): Promise<void> => {
  await api.delete(url);
};

export const educationApi = {
  students: (p?: Params) => get<Paginated<StudentListItem>>("/students/", p),
  student: (id: UUID) => get<StudentDetail>(`/students/${id}/`),
  createStudent: (b: StudentCreate) => post<StudentDetail>("/students/", b),
  patchStudent: (id: UUID, b: { branch_id?: UUID; source?: string; note?: string }) => patch<StudentDetail>(`/students/${id}/`, b),
  transitionStudent: (id: UUID, b: { status: StudentStatus; reason?: string }) => post<StudentDetail>(`/students/${id}/transition/`, b),
  archiveStudent: (id: UUID) => del(`/students/${id}/`),
  courses: (p?: Params) => get<Paginated<Course>>("/courses/", p),
  createCourse: (b: CourseWrite) => post<Course>("/courses/", b),
  patchCourse: (id: UUID, b: Partial<CourseWrite>) => patch<Course>(`/courses/${id}/`, b),
  archiveCourse: (id: UUID) => del(`/courses/${id}/`),
  groups: (p?: Params) => get<Paginated<EduGroup>>("/groups/", p),
  group: (id: UUID) => get<EduGroup>(`/groups/${id}/`),
  createGroup: (b: GroupWrite) => post<EduGroup>("/groups/", b),
  patchGroup: (id: UUID, b: Partial<GroupWrite>) => patch<EduGroup>(`/groups/${id}/`, b),
  transitionGroup: (id: UUID, status: GroupStatus) => post<EduGroup>(`/groups/${id}/transition/`, { status }),
  groupStudents: (id: UUID) => get<EduEnrollment[]>(`/groups/${id}/students/`),
  enroll: (b: EnrollmentCreate) => post<EduEnrollment>("/enrollments/", b),
  closeEnrollment: (id: UUID, status: "completed" | "dropped") => post<EduEnrollment>(`/enrollments/${id}/close/`, { status }),
};
