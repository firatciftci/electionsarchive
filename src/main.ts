import "@fontsource-variable/sofia-sans-semi-condensed/wght.css";
import "@fontsource-variable/piazzolla/wght.css";
import { mount } from "svelte";
import App from "./App.svelte";
import "./app.css";
import { gather } from "./Winners.svelte";

const target = document.querySelector("#app");
if (target != null) {
  if (target.childElementCount > 0 && location.pathname !== "/") {
    await gather(decodeURI(location.pathname).slice(1)).catch(() => null);
  }
  target.replaceChildren();
  mount(App, { target });
}
