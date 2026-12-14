import { useState } from "react";
import { cn, initials } from "@/lib/utils";

const HUES = [188, 250, 30, 150, 320, 80, 215, 0];

function hueOf(s: string): number {
  let h = 0;
  for (let i = 0; i < s.length; i++) h = (h * 31 + s.charCodeAt(i)) >>> 0;
  return HUES[h % HUES.length];
}

export function UserAvatar({
  name,
  src,
  size = 32,
  className,
}: {
  name: string;
  src?: string | null;
  size?: number;
  className?: string;
}) {
  const [failed, setFailed] = useState(false);
  const style = { width: size, height: size, fontSize: Math.max(10, size * 0.38) };
  if (src && !failed) {
    return (
      <img
        src={src}
        alt=""
        aria-hidden
        loading="lazy"
        onError={() => setFailed(true)}
        style={style}
        className={cn("shrink-0 rounded-full object-cover", className)}
      />
    );
  }
  const hue = hueOf(name);
  return (
    <span
      aria-hidden
      style={{ ...style, background: `oklch(0.9 0.05 ${hue})`, color: `oklch(0.36 0.09 ${hue})` }}
      className={cn("inline-flex shrink-0 items-center justify-center rounded-full font-semibold select-none", className)}
    >
      {initials(name)}
    </span>
  );
}

export function UserChip({ user, size = 24, className }: { user: { full_name: string; avatar_url: string | null }; size?: number; className?: string }) {
  return (
    <span className={cn("inline-flex min-w-0 max-w-full items-center gap-2", className)}>
      <UserAvatar name={user.full_name} src={user.avatar_url} size={size} />
      <span className="truncate">{user.full_name}</span>
    </span>
  );
}
