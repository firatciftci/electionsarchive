# Elections Archive

[electionsarchive.com](https://electionsarchive.com) holds election results from 110 countries, starting with each country's first elections. Each contest lists the source of its vote count. Results go down to the smallest unit the source reports for that count, such as a precinct, a polling station, or a ballot box.

## Get the data

The full dataset is available on [Harvard Dataverse](https://dataverse.harvard.edu/dataverse/electionsarchive) as Parquet and CSV files, along with boundaries. It's divided into three parts by license:

- [CC BY 4.0](https://doi.org/10.7910/DVN/0LY23Q)
- [CC BY-SA 4.0](https://doi.org/10.7910/DVN/O1WANG)
- [ODbL 1.0](https://doi.org/10.7910/DVN/ZHPLG7)

## Run the app

The app is built with Svelte 5 and Vite. It reads its data from `data.electionsarchive.com`, so you don't need to run a database or server.

```sh
pnpm install
pnpm dev
```

`pnpm build` writes the app to `dist/`, including a page for each country and pages for the largest elections. `pnpm run check` checks types.

The scripts that build the data files are in [`archive/`](archive/README.md).

## License

The code is under the [GNU Affero General Public License](LICENSE). Each download lists the source licenses that apply to the data.
