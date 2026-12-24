import * as D from "@radix-ui/react-dialog";
import { X } from "lucide-react";
import type { ReactNode } from "react";
import { cn } from "@/lib/utils";
import { Button } from "./button";

/** An accessible modal (focus trap, Escape to close). `side` turns it into a drawer. */
export function Dialog({ open, onClose, title, description, side, className, children }: {
  open: boolean; onClose: () => void; title: string; description: string; side?: boolean; className?: string; children: ReactNode;
}) {
  return (
    <D.Root open={open} onOpenChange={(o) => !o && onClose()}>
      <D.Portal>
        <D.Overlay className="fixed inset-0 z-40 bg-black/55 backdrop-blur-[2px]" />
        <D.Content className={cn(
          "fixed z-50 flex flex-col border border-line bg-card shadow-2xl",
          side ? "inset-y-0 right-0 w-full max-w-md" : "top-1/2 left-1/2 max-h-[90vh] w-[94vw] max-w-4xl -translate-x-1/2 -translate-y-1/2 rounded-xl",
          className,
        )}>
          <div className="flex items-start justify-between gap-4 border-b border-line px-5 py-4">
            <div>
              <D.Title className="text-base font-semibold">{title}</D.Title>
              <D.Description className="text-xs text-muted">{description}</D.Description>
            </div>
            <D.Close asChild><Button variant="ghost" size="iconSm" aria-label="Close"><X /></Button></D.Close>
          </div>
          <div className="scroll min-h-0 flex-1 overflow-auto p-5">{children}</div>
        </D.Content>
      </D.Portal>
    </D.Root>
  );
}
