# xhsh 🌱
<small>A filesystem-like command shell for XML and HTML</small>

`xhsh` ("ex-age shell") is an interactive command-line shell for navigating, inspecting, and manipulating XML and HTML documents using POSIX filesystem paradigms. Documents are mounted into an in-memory Virtual File System (VFS) where element nodes and duplicate sibling tags are addressed, traversed, and modified using directory-like paths and familiar commands (`cd`, `ls`, `tree`, `mv`, `cp`, `rm`, `cat`).

---

## Features

- **POSIX-Style Tree Navigation:** Navigate document nodes with absolute paths (`/doc/html/body`), relative paths (`./div`), parent references (`..`), previous working directory recall (`cd -`), and sibling stepping (`next`, `prev`).
- **Sibling Disambiguation:** Duplicate sibling elements are addressed using 1-based index notation (e.g. `/menu/item[2]`).
- **First-Class Comments:** Address, inspect, edit, and remove comment nodes via `#comment` paths.
- **Unified Document Mounting:** Mount local files or remote resources via HTTP/HTTPS seamlessly into distinct root mountpoints.
- **Node & Attribute Operations:** Add/create, remove, rename, move, and copy element nodes; read, set, and delete attributes.
- **Search & Inspection:** Subtree XPath queries (`find`), full-text searching across node contents (`grep`), and element tallying (`count`).
- **Format-Preserving Serialization:** Pretty-print or export modified trees back to disk as clean XML or HTML (`cat`, `save`).
- **Tab Completion:** Interactive REPL powered by `prompt_toolkit` with automatic command and contextual path completion.

---

## Requirements

- Python 3.10 or newer
- Dependencies: `lxml`, `prompt-toolkit`, `requests`

---

## Installation

Clone the repository and install dependencies using your preferred package manager:

```bash
git clone https://github.com/hwblx/xhsh.git
cd xhsh
```

Using `pip`:

```bash
pip install .
```

Using `uv`:

```bash
uv sync
```

---

## Quickstart
### Running from repository checkout
Using `uv`:
```bash
uv run xhsh data/tea.xml
```
Or using `python3`:
```bash
python3 -m xhsh data/tea.xml
```
### Running as an installed command
Once installed into your environment, invoke `xhsh` directly:
```bash
xhsh
```

```
/> mount tea ./data/tea.xml
Mounted tea at /tea
/tea> ls
category[1] category[2]

/tea> cd category[1]
/tea/category[1]> ls
tea[1] tea[2] tea[3] tea[4]

/tea/category[1]> cd tea[1]
/tea/category[1]/tea[1]> tree
└── tea
    ├── name
    ├── description
    ├── origin
    │   ├── country
    │   └── region
    └── details
        ├── harvest
        └── caffeine

/tea/category[1]/tea[1]> cd name
/tea/category[1]/tea[1]/name> text
Dragon Well

/tea/category[1]/tea[1]/name> text "Longjing (Dragon Well)"
name text set to: Longjing (Dragon Well)

/tea/category[1]/tea[1]/name> cd -
/tea/category[1]/tea[1]

/tea/category[1]/tea[1]> setattr organic true
Set attribute 'organic' = 'true' on node 'tea'

/tea/category[1]/tea[1]> cat
<tea id="G001" organic="true">
  <name>Longjing (Dragon Well)</name>
  <description>Fresh green tea with a mild nutty flavor.</description>
  <origin>
    <country>China</country>
    <region>Zhejiang</region>
  </origin>
  <details>
    <harvest>Spring</harvest>
    <caffeine>Medium</caffeine>
  </details>
</tea>

/tea/category[1]/tea[1]> next
/tea/category[1]/tea[2]> cat name
<name>Sencha Premium</name>

/tea/category[1]/tea[2]> cd /tea/category[1]
/tea/category[1]> count tea
4

/tea/category[1]> grep Zhejiang
/tea/category[1]/tea[1]/origin/region: Zhejiang

/tea/category[1]> save
Saved 'tea' to './data/tea.xml'

/tea/category[1]> exit
bye
```

---

## Path Resolution

Paths in `xhsh` resolve element hierarchies starting either from the virtual root `/` or from the current working element (`cwd`):

| Path Pattern | Description |
|---|---|
| `/` | Virtual filesystem root containing all active mountpoints. |
| `/doc/root/item` | Absolute path resolving element `item` under mount `doc`. |
| `item` or `./item` | Relative path resolving child `item` under current node. |
| `item[2]` | Resolves the second duplicate sibling tagged `item`. Single instances omit the index. |
| `#comment` or `#comment[2]` | Resolves comment nodes under the current element. |
| `..` | References the parent node. |
| `../../sibling` | Traverses upward two levels and accesses `sibling`. |

---

## Command Reference

### Mounting & Lifecycle

| Command | Arguments | Description |
|---|---|---|
| `mount` | `<name> <file\|url>` | Mount a local `.xml` / `.html` file or HTTP/HTTPS URL under `/<name>`. |
| `unmount` | `<name>` | Unmount a mounted document tree. Resets `cwd` if inside. |
| `exit`, `quit` | | Terminate the interactive shell session. |

### Navigation & Inspection

| Command | Arguments | Description |
|---|---|---|
| `pwd` | | Print absolute path of the current working element. |
| `ls` | `[path]` | List child tags under target or current element. |
| `cd` | `<path>` | Change current working element to target path. |
| `cd` | `.. [count]` | Traverse upward by `count` levels (default: 1). |
| `cd` | `-` | Return to the previous working directory (`$OLDPWD`). |
| `next` | `[count]` | Step to next (younger) sibling (default: 1). |
| `prev` | `[count]` | Step to previous (older) sibling (default: 1). |
| `tree` | `[max_depth]` | Render an ASCII subtree from `cwd`, optionally folding deeper nodes. |
| `cat` | `[path] [--raw]` | Display formatted XML/HTML of target node; `--raw` disables indentation. |
| `clear` | | Clear the terminal screen. |

### Node Manipulation

| Command | Arguments | Description |
|---|---|---|
| `mkdir` | `<tag> [index]` | Create/append a child element (alias for `add`). |
| `add` | `<tag> [index]` | Append a child element, or insert at 1-based `index`. |
| `rm` | `<path>` | Remove element at path (cannot remove `cwd` or ancestors). |
| `rename` | `<newtag>` | Change the tag name of the current node. |
| `cp` | `<source> <target>` | Deep-copy node at `source` into `target`. |
| `mv` | `<source> <target>` | Move node `source` to become last child of `target`. |
| `mv` | `<source> <index>` | Reorder `source` among its siblings to 1-based `index`. |

### Attributes & Text

| Command | Arguments | Description |
|---|---|---|
| `text` | `[new_text]` | Get current node's inner text, or update it if value provided. |
| `getattr` | `[path] <attr>` | Print attribute value on target (or current) node (alias: `get`). |
| `setattr` | `[path] <attr> <val>` | Set attribute key and value on target (or current) node (alias: `set`). |
| `delattr` | `[path] <attr>` | Delete an attribute from target (or current) node. |
| `lsattr` | `[path]` | List all attributes on target (or current) node. |

### Search & Persistence

| Command | Arguments | Description |
|---|---|---|
| `count` | `[tag]` | Count child elements of `cwd`, optionally filtered by `tag`. |
| `grep` | `<pattern>` | Search inner text across current subtree and print matching paths. |
| `find` | `<xpath>` | Execute XPath expression from `cwd` and list matching absolute paths. |
| `save` | `[filepath] [--raw]` | Save current mounted document back to disk. |

---

## Architecture

The codebase follows a decoupled Model-View-Controller design:

- **Model (`xhsh/model.py`):** Encapsulates the `VirtualFileSystem` (VFS). Manages mounts, POSIX path parsing and resolution, node index calculations, structural tree manipulation, ancestry validation, and serialization via `lxml`.
- **Controller (`xhsh/control.py`):** Defines command handlers and standardizes responses using `CommandResult`. Coordinates input arguments with model mutations.
- **View (`xhsh/view.py`):** Interactive REPL loop managing prompt display, argument parsing, error reporting, and terminal event handling.
- **Completer (`xhsh/completer.py`):** Integrates with `prompt_toolkit` to provide contextual command and on-demand VFS path auto-completion.

---

## Development

Run the test suite using `pytest`:

```bash
uv run --extra dev pytest
```
---

## Acknowledgements

This project is powered by [lxml](https://lxml.de/), whose fast and feature-rich XML and HTML processing engine makes xhsh possible.

---

## License

This project is licensed under the GNU AGPL 3.0 License. See [LICENSE](LICENSE) for details.
