import { mkdir, readFile, writeFile } from "node:fs/promises";
import { dirname } from "node:path";

type Head = [
  path: string,
  name: string,
  date: string | null,
  races: Array<
    [
      name: string,
      options: Array<
        [label: string, votes: number | null, seats: number | null]
      >,
    ]
  >,
];

const SITE = "https://electionsarchive.com";
const heads = JSON.parse(
  await readFile("heads.json", "utf8").catch(() => "[]"),
) as Array<Head>;
const shell = await readFile("dist/index.html", "utf8");
const escape = (text: string) =>
  text
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll('"', "&quot;");
const number = new Intl.NumberFormat("en-US");

function fill(path: string, title: string, about: string, body: string) {
  return shell
    .replace(
      /<title>.*?<\/title>/u,
      () =>
        `<title>${escape(title)}</title>\n    <link rel="canonical" href="${SITE}/${path}" />\n    <meta property="og:title" content="${escape(title)}" />`,
    )
    .replace(
      /(<meta name="description" content=")[^"]*/u,
      (_, start: string) => start + escape(about),
    )
    .replace(
      '<div id="app"></div>',
      () => `<div id="app"><main>${body}</main></div>`,
    );
}

for (const [path, name, date, races] of heads) {
  const day =
    date == null
      ? ""
      : new Date(`${date}T12:00:00Z`).toLocaleDateString("en-US", {
          dateStyle: "long",
          timeZone: "UTC",
        });
  const lead = races[0]?.[1]
    .slice(0, 3)
    .map(
      ([label, votes, seats]) =>
        `${label}${seats != null && seats > 1 ? ` ${number.format(seats)} seats` : votes == null ? "" : ` ${number.format(votes)} votes`}`,
    )
    .join(", ");
  const about =
    date == null
      ? `Election results for ${name}, by contest and place, with sources.`
      : `Results of the ${name}, ${day}${lead == null || lead === "" ? "" : `: ${lead}`}.`;
  const tables = races.map(
    ([race, options]) =>
      `<h2>${escape(race)}</h2><table>${options.map(([label, votes, seats]) => `<tr><td>${escape(label ?? "")}</td><td>${votes == null ? "" : number.format(votes)}</td><td>${seats == null ? "" : `${number.format(seats)} won`}</td></tr>`).join("")}</table>`,
  );
  const file = `dist/${path}.html`;
  await mkdir(dirname(file), { recursive: true });
  await writeFile(
    file,
    fill(
      path,
      `${name}${date == null ? " elections" : ""}, Elections Archive`,
      about,
      `<h1>${escape(name)}</h1><p>${day}</p>${tables.join("")}`,
    ),
  );
}

const urls = ["", "about", "midterms", ...heads.map(([path]) => path)];
await writeFile(
  "dist/sitemap.xml",
  `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">${urls.map((path) => `<url><loc>${SITE}/${path}</loc></url>`).join("")}</urlset>`,
);
await writeFile(
  "dist/robots.txt",
  `User-agent: *\nAllow: /\nSitemap: ${SITE}/sitemap.xml\n`,
);
console.log(`${heads.length} pages`);
