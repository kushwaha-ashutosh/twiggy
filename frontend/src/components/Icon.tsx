import type { SVGProps } from "react";

type IconName = "spark" | "compass" | "chat" | "user" | "cart" | "arrow" | "clock" | "pin" | "check" | "x" | "plus" | "minus" | "send" | "shield";

const paths: Record<IconName, string> = {
  spark: "M12 2l1.8 6.2L20 10l-6.2 1.8L12 18l-1.8-6.2L4 10l6.2-1.8L12 2zm6 14l.8 2.2L21 19l-2.2.8L18 22l-.8-2.2L15 19l2.2-.8L18 16z",
  compass: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zm3.9 5.1-2 4.8-4.8 2 2-4.8 4.8-2z",
  chat: "M4 5.5A2.5 2.5 0 0 1 6.5 3h11A2.5 2.5 0 0 1 20 5.5v7a2.5 2.5 0 0 1-2.5 2.5h-6.1L7 19v-4H6.5A2.5 2.5 0 0 1 4 12.5v-7z",
  user: "M12 12a4.5 4.5 0 1 0 0-9 4.5 4.5 0 0 0 0 9zm0 2c-4.4 0-8 2.2-8 5v1h16v-1c0-2.8-3.6-5-8-5z",
  cart: "M4 5h2l1.2 9.2a2 2 0 0 0 2 1.8h7.6a2 2 0 0 0 1.9-1.5L20 8H7M10 20a1 1 0 1 0 0 .01M17 20a1 1 0 1 0 0 .01",
  arrow: "M5 12h13m-5-5 5 5-5 5",
  clock: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zm0 4v5l3.5 2",
  pin: "M12 21s6-5.2 6-10a6 6 0 1 0-12 0c0 4.8 6 10 6 10zm0-8.5a1.5 1.5 0 1 0 0-3 1.5 1.5 0 0 0 0 3z",
  check: "m5 12 4 4L19 6",
  x: "m6 6 12 12M18 6 6 18",
  plus: "M12 5v14M5 12h14",
  minus: "M5 12h14",
  send: "m3 4 18 8-18 8 3-8-3-8zm3 8h15",
  shield: "M12 3 20 6v5c0 5-3.4 8.5-8 10-4.6-1.5-8-5-8-10V6l8-3z",
};

export function Icon({ name, size = 18, ...props }: { name: IconName; size?: number } & SVGProps<SVGSVGElement>) {
  return (
    <svg aria-hidden="true" viewBox="0 0 24 24" width={size} height={size} fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" {...props}>
      <path d={paths[name]} />
    </svg>
  );
}
