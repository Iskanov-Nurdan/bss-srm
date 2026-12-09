import { z } from "zod";

// CSP без unsafe-eval: не даём zod пробовать new Function (иначе нарушение CSP в консоли).
// Модуль импортируется первым в main.tsx, до создания любых схем.
z.config({ jitless: true });
