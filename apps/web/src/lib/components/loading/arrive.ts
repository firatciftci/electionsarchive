import type { TransitionConfig } from "svelte/transition";
import { prefersReducedMotion } from "svelte/motion";

export function arrive(_node: Element): TransitionConfig {
  return {
    duration: prefersReducedMotion.current ? 0 : 220,
    css: (at) => `opacity: ${at}`,
  };
}
