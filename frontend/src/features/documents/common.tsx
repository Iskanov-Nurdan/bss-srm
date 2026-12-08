import { Lock } from "lucide-react";
import type { Confidentiality } from "@/api/types";
import { Badge } from "@/components/ui/misc";
import { t } from "@/i18n";

export function ConfidentialityBadge({ value }: { value: Confidentiality }) {
  if (value === "confidential")
    return (
      <Badge className="border-destructive/30 bg-destructive/10 text-destructive">
        <Lock className="size-3" aria-hidden />
        {t("conf.confidential")}
      </Badge>
    );
  return <Badge className="text-muted-foreground">{t(`conf.${value}`)}</Badge>;
}
