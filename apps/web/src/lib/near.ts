import type { Attachment } from "svelte/attachments";
import { flushSync } from "svelte";
import { on } from "svelte/events";

export function near(run: () => void): Attachment {
  return (node) => {
    const observer = new IntersectionObserver(
      (entries) => {
        if (entries.every((entry) => !entry.isIntersecting)) {
          return;
        }

        observer.disconnect();
        run();
      },
      { rootMargin: "1200px 0px" },
    );
    observer.observe(node);
    const off = on(globalThis, "beforeprint", () => flushSync(run));
    return () => {
      off();
      observer.disconnect();
    };
  };
}
