import { goto } from "$app/navigation";
import { resolve } from "$app/paths";
import { page } from "$app/state";

export const SIGN_IN = resolve("/sign-in");

export function toSignIn(event: MouseEvent) {
  if (
    event.button !== 0 ||
    event.metaKey ||
    event.ctrlKey ||
    event.shiftKey ||
    event.altKey
  ) {
    return;
  }
  event.preventDefault();
  void goto(resolve(`/sign-in?next=${encodeURIComponent(page.url.pathname)}`));
}
