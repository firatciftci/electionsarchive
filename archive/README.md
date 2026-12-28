# Data builder

These scripts turn the published dataset into the files behind `data.electionsarchive.com`. They read the Parquet release and three small extracts, and write sorted, gzipped blocks that the app looks up by key.

| Script      | What it does                                                                                |
| ----------- | ------------------------------------------------------------------------------------------- |
| `stage.py`  | Loads names, addresses, elections, contests, options, winners, and areas into a DuckDB file |
| `pack.py`   | Packs each contest's results by place                                                       |
| `shapes.py` | Projects and simplifies boundaries into SVG paths                                           |
| `book.py`   | Writes the pages, units, people, places, maps, and home page data                           |

Set `RELEASE`, `EXTRACTS`, and `WORK` to the input and output folders, then run the scripts in that order with Python 3.13, `duckdb`, `numpy`, `shapely`, and `pyarrow`.

Each set is a folder of numbered blocks and an `index.gz` that lists the first key of every block. A block is a gzipped list of `key<TAB>JSON` lines in key order. To find a record, search the index for the last first key at or before yours, then read that block.
