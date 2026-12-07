import { type ComponentProps, useId } from "react";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

export function Field({
  label,
  error,
  hint,
  ...props
}: { label: string; error?: string; hint?: string } & ComponentProps<typeof Input>) {
  const id = useId();
  const note = error ?? hint;
  return (
    <div className="space-y-2">
      <Label htmlFor={id}>{label}</Label>
      <Input id={id} aria-invalid={Boolean(error)} aria-describedby={note ? `${id}-note` : undefined} {...props} />
      {note && (
        <p id={`${id}-note`} className={error ? "text-sm text-red-400" : "text-muted-foreground text-sm"}>
          {note}
        </p>
      )}
    </div>
  );
}
