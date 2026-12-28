import { defineParams } from "@sveltejs/kit/params";
import { BOARD_POLITIES } from "../lib/live/boards.ts";
import { PROJECTS } from "../lib/projects.ts";

const directions = ["indelible", "tally", "chamber"] as const;
const CALVER = /^\d{4}\.(?:0[1-9]|1[0-2])(?:\.[1-9]\d*)?(?:-rc\.[1-9]\d*)?$/u;
const TWIN =
  /^\d{4}\.(?:0[1-9]|1[0-2])(?:\.[1-9]\d*)?(?:-rc\.[1-9]\d*)?\.(?:md|json)$/u;

export const params = defineParams({
  direction: (param) => directions.find((direction) => direction === param),
  project: (param) => PROJECTS.find((project) => project === param),
  calver: (param) => (CALVER.test(param) ? param : undefined),
  twin: (param) => (TWIN.test(param) ? param : undefined),
  board: (param) => (BOARD_POLITIES.has(param) ? param : undefined),
});
