import { Slot } from "@radix-ui/react-slot";
import { cva, type VariantProps } from "class-variance-authority";
import type { ComponentProps } from "react";
import { cn } from "@/lib/utils";

const button = cva(
  "inline-flex items-center justify-center gap-2 rounded-xl font-medium whitespace-nowrap transition-colors disabled:opacity-50 disabled:pointer-events-none [&_svg]:size-4 [&_svg]:shrink-0",
  {
    variants: {
      variant: {
        primary: "bg-gradient-to-r from-indigo-600 to-cyan-700 text-white hover:brightness-110",
        outline: "border border-line bg-card hover:bg-raised",
        ghost: "text-muted hover:bg-raised hover:text-text",
      },
      size: { md: "h-10 px-4 text-sm", sm: "h-8 px-3 text-xs", icon: "size-9", iconSm: "size-7" },
    },
    defaultVariants: { variant: "outline", size: "md" },
  },
);

export function Button({ className, variant, size, asChild, ...props }: ComponentProps<"button"> & VariantProps<typeof button> & { asChild?: boolean }) {
  const Component = asChild ? Slot : "button";
  return <Component type={asChild ? undefined : "button"} className={cn(button({ variant, size }), className)} {...props} />;
}
