const read = () => ({
  path: decodeURI(location.pathname).replaceAll(/^\/+|\/+$/gu, ""),
  query: new URLSearchParams(location.search),
});

class Router {
  at = $state.raw(read());
  isFresh = false;

  constructor() {
    addEventListener("popstate", () => {
      this.isFresh = false;
      this.at = read();
    });
    addEventListener("click", (event) => {
      const link =
        event.target instanceof Element ? event.target.closest("a") : null;
      if (
        link == null ||
        event.defaultPrevented ||
        event.button !== 0 ||
        event.metaKey ||
        event.ctrlKey ||
        event.shiftKey ||
        event.altKey ||
        link.origin !== location.origin ||
        link.target !== "" ||
        link.hash !== "" ||
        /\.\w+$/u.test(link.pathname)
      ) {
        return;
      }
      event.preventDefault();
      this.go(link.pathname + link.search);
    });
  }

  go(to: string, replace = false) {
    history[replace ? "replaceState" : "pushState"](null, "", to);
    this.at = read();
    this.isFresh ||= !replace;
  }
}

export const router = new Router();
