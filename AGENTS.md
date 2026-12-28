# electionsarchive.com

A Svelte 5 and Vite app that reads election results from sorted, gzipped blocks on `data.electionsarchive.com`. There is no server or database. `archive/README.md` explains the block format and the scripts that write it.

- `pnpm dev` runs the app, `pnpm run check` checks types, and `pnpm format:fix` formats. Set `VITE_DATA` to read data from another address.
- With `heads.json`, which `archive/book.py` writes, `pnpm build` also makes a page for each country and the largest elections.
- `cf deploy dist` publishes the app. For the data, copy `archive/host/_headers` next to a `v1` folder of blocks and run `cf deploy <folder>` from `archive/host`.
- Every number must come from the published dataset or an official summary. Never fill a gap with a partial sum.
- Write American English.
