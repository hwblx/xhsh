"""
Command dispatcher for the CLI interface, mapping commands to handlers.

Copyright (c) 2026 hwblx
"""

from lxml import etree
from dataclasses import dataclass
from typing import Optional

from xhsh.model import _local_tag


@dataclass
class CommandResult:
    output: Optional[str] = None     # What to show in the UI
    error: Optional[str] = None      # Any error message
    data: Optional[object] = None    # Raw data for non-textual views
    status: str = "ok"               # "ok" or "error" or "info", etc.


def _resolve_target_and_args(args, vfs, required_non_path_args: int):
    """
    Helper to resolve a target node from command arguments when path is optional.

    If len(args) == required_non_path_args:
        Target node is vfs.cwd, remaining args are args.
    If len(args) == required_non_path_args + 1:
        First arg is path, resolved via vfs.get_node_by_path, remaining args are args[1:].
    Otherwise raises ValueError for invalid usage.
    """
    if len(args) == required_non_path_args:
        path = None
        rem_args = args
    elif len(args) == required_non_path_args + 1:
        path = args[0]
        rem_args = args[1:]
    else:
        raise ValueError("Invalid number of arguments")

    node = vfs.get_node_by_path(path) if path else vfs.cwd
    if node is None:
        raise ValueError("No current node selected.")
    return node, rem_args


def cmd_mount(args, vfs):
    """Mount an XML/HTML document (local path or URL) at a given name."""
    if len(args) != 2:
        return CommandResult(error="Usage: mount <name> <filepath|url>", status="error")

    name, source = args
    is_url = source.startswith("http://") or source.startswith("https://")

    try:
        if is_url:
            vfs.mount_url(name, source)
        else:
            vfs.mount(name, source)

        vfs.oldpwd = vfs.cwd
        vfs.cwd = vfs.get_node_by_path(f"/{name}")
        return CommandResult(output=f"Mounted {name} at /{name}")
    except Exception as e:
        return CommandResult(error=f"Error mounting: {e}", status="error")


def cmd_ls(args, vfs):
    path = args[0] if args else None
    try:
        listing = vfs.ls(path)
        return CommandResult(output=listing)
    except Exception as e:
        return CommandResult(error=str(e), status="error")


def cmd_cd(args, vfs):
    """Change current working node to a specified path, parent, or previous directory."""
    if not args:
        return CommandResult(error="Usage: cd <path|.. [count]|- >", status="error")

    target = args[0]

    # POSIX cd - : return to previous working directory
    if target == '-':
        if vfs.oldpwd is None:
            return CommandResult(error="cd: OLDPWD not set", status="error")
        previous = vfs.cwd
        vfs.cwd = vfs.oldpwd
        vfs.oldpwd = previous
        new_path = vfs.build_path(vfs.cwd)
        return CommandResult(output=new_path, status="ok")

    # cd .. [count]
    if target == '..':
        count = 1
        if len(args) > 1:
            try:
                count = int(args[1])
                if count < 1:
                    return CommandResult(error="Count must be 1 or greater", status="error")
            except ValueError:
                return CommandResult(error=f"Invalid count: {args[1]}", status="error")

        current = vfs.cwd
        for _ in range(count):
            parent = current.getparent()
            if parent is None:
                return CommandResult(error="Already at root, cannot go up", status="error")
            current = parent

        vfs.oldpwd = vfs.cwd
        vfs.cwd = current
        return CommandResult(status="ok")

    # Regular path resolution
    try:
        new_cwd = vfs.get_node_by_path(target)
        vfs.oldpwd = vfs.cwd
        vfs.cwd = new_cwd
        return CommandResult(status="ok")
    except Exception as e:
        return CommandResult(error=f"Error: {e}", status="error")


def cmd_next(args, vfs):
    """Step to the next (younger) sibling."""
    count = 1
    if args:
        try:
            count = int(args[0])
            if count < 1:
                return CommandResult(error="Count must be 1 or greater", status="error")
        except ValueError:
            return CommandResult(error=f"Invalid count: {args[0]}", status="error")

    current = vfs.cwd
    for _ in range(count):
        next_node = current.getnext()
        if next_node is None:
            return CommandResult(error="No younger sibling", status="error")
        current = next_node

    vfs.oldpwd = vfs.cwd
    vfs.cwd = current
    return CommandResult(status="ok")


def cmd_prev(args, vfs):
    """Step to the previous (older) sibling."""
    count = 1
    if args:
        try:
            count = int(args[0])
            if count < 1:
                return CommandResult(error="Count must be 1 or greater", status="error")
        except ValueError:
            return CommandResult(error=f"Invalid count: {args[0]}", status="error")

    current = vfs.cwd
    for _ in range(count):
        prev_node = current.getprevious()
        if prev_node is None:
            return CommandResult(error="No older sibling", status="error")
        current = prev_node

    vfs.oldpwd = vfs.cwd
    vfs.cwd = current
    return CommandResult(status="ok")


def cmd_tree(args, vfs):
    if vfs.cwd is None:
        return CommandResult(error="Nothing mounted. Use 'mount' first.", status="error")

    max_depth = None
    if args:
        try:
            max_depth = int(args[0])
        except ValueError:
            return CommandResult(error=f"Invalid depth value: {args[0]}", status="error")

    try:
        tree_str = print_tree(vfs.cwd, max_depth=max_depth, return_string=True)
        return CommandResult(output=tree_str)
    except Exception as e:
        return CommandResult(error=str(e), status="error")


def print_tree(element, prefix="", is_last=True, depth=0, max_depth=None, return_string=False):
    """Recursively build a visual tree structure string of XML/HTML nodes with optional depth folding."""

    lines = []

    def _print_tree(element, prefix, is_last, depth, max_depth):
        connector = "└── " if is_last else "├── "
        tag_display = _local_tag(element.tag)
        line = prefix + connector + str(tag_display)
        if return_string:
            lines.append(line)
        else:
            print(line)

        # Stop recursion if we've reached the folding level
        if max_depth is not None and depth >= max_depth:
            if len(element):
                folded_prefix = prefix + ("    " if is_last else "│   ")
                folded_line = folded_prefix + "└── [...]"
                if return_string:
                    lines.append(folded_line)
                else:
                    print(folded_line)
            return

        children = list(element)
        for i, child in enumerate(children):
            last = (i == len(children) - 1)
            new_prefix = prefix + ("    " if is_last else "│   ")
            _print_tree(child, new_prefix, last, depth + 1, max_depth)

    _print_tree(element, prefix, is_last, depth, max_depth)

    if return_string:
        return "\n".join(lines)


def cmd_unmount(args, vfs):
    """Unmount a previously mounted document."""
    if not args:
        return CommandResult(error="Usage: unmount <name>", status="error")

    name = args[0]
    try:
        vfs.unmount(name)
        return CommandResult(output=f"Unmounted '{name}'")
    except Exception as e:
        return CommandResult(error=f"Error: {e}", status="error")


def cmd_text(args, vfs):
    if vfs.cwd is None:
        return CommandResult(error="No current node selected.", status="error")

    if args:
        text = ' '.join(args)
        if text in ("''", '""'):
            text = None
        try:
            vfs.cwd.text = text
            tag_display = _local_tag(vfs.cwd.tag)
            return CommandResult(output=f"{tag_display} text set to: {text}")
        except Exception as e:
            return CommandResult(error=str(e), status="error")
    else:
        return CommandResult(output=vfs.cwd.text or "")


def cmd_add(args, vfs):
    """Add/create a new child element under current node, optionally at 1-based index."""
    if not args:
        return CommandResult(error="Usage: add <tag> [index]", status="error")

    if callable(vfs.cwd.tag):
        return CommandResult(
            error=f"Cannot add child under {_local_tag(vfs.cwd.tag)} node",
            status="error"
        )

    tag = args[0]
    index = None

    if len(args) == 2:
        try:
            index = int(args[1])
            if index < 1:
                return CommandResult(error="Index must be 1 or greater", status="error")
        except ValueError:
            return CommandResult(error="Index must be an integer", status="error")

    try:
        new_elem = etree.Element(tag)

        if index is not None:
            pos = index - 1
            if pos > len(vfs.cwd):
                return CommandResult(
                    error=f"Index {index} out of bounds for {_local_tag(vfs.cwd.tag)}",
                    status="error"
                )
            vfs.cwd.insert(pos, new_elem)
        else:
            vfs.cwd.append(new_elem)

        # Register as a mountpoint if added directly under root
        if vfs.cwd == vfs.root and tag not in vfs.mounts:
            vfs.mounts[tag] = None  # No backing file yet

        return CommandResult(output=f"Added <{tag}> under <{_local_tag(vfs.cwd.tag)}>")

    except Exception as e:
        return CommandResult(error=str(e), status="error")


def cmd_rm(args, vfs):
    """Remove a node at the specified path (absolute or relative)."""
    if not args:
        return CommandResult(error="Usage: rm <path>", status="error")

    path = args[0]

    try:
        target_node = vfs.get_node_by_path(path)
    except Exception as e:
        return CommandResult(error=f"Invalid path: {e}", status="error")

    parent = target_node.getparent()
    if parent is None or target_node == vfs.root:
        return CommandResult(error="Cannot remove root or a node without a parent", status="error")

    # Disallow removing cwd or any of its ancestors
    if vfs.is_cwd_or_ancestor(target_node):
        return CommandResult(
            error=f"Cannot remove current directory or one of its ancestors: {vfs.build_path(target_node)}",
            status="error"
        )

    try:
        parent.remove(target_node)
        # Unregister from mounts if it's a root child
        if parent == vfs.root and target_node.tag in vfs.mounts:
            del vfs.mounts[target_node.tag]

        target_display = _local_tag(target_node.tag)
        return CommandResult(output=f"Removed <{target_display}> from {vfs.build_path(parent)}")
    except Exception as e:
        return CommandResult(error=f"Error removing node: {e}", status="error")


def cmd_rename(args, vfs):
    """Rename the current node to a new tag."""
    if not args:
        return CommandResult(error="Usage: rename <newtag>", status="error")

    if callable(vfs.cwd.tag):
        return CommandResult(
            error=f"Cannot rename {_local_tag(vfs.cwd.tag)} node",
            status="error"
        )

    new_tag = args[0]
    old_tag = _local_tag(vfs.cwd.tag)
    vfs.cwd.tag = new_tag
    return CommandResult(output=f"Renamed <{old_tag}> to <{new_tag}>")


def cmd_find(args, vfs):
    """Find nodes matching an XPath query and return their absolute paths."""
    if not args:
        return CommandResult(error="Usage: find <xpath>", status="error")

    xpath_query = ' '.join(args)
    try:
        matches = vfs.cwd.xpath(xpath_query)
    except Exception as e:
        return CommandResult(error=f"Invalid XPath expression: {e}", status="error")

    if not matches:
        return CommandResult(output="No matches found.", status="ok")

    paths = []
    for node in matches:
        try:
            path = vfs.build_path(node)
            paths.append(path)
        except Exception:
            # Skip nodes that fail build_path
            continue

    if not paths:
        return CommandResult(output="No valid matches found.", status="ok")

    return CommandResult(output='\n'.join(paths), status="ok")


def cmd_cp(args, vfs):
    """Copy a node to another location."""
    if len(args) != 2:
        return CommandResult(error="Usage: cp <source> <target>", status="error")

    src_path, dest_path = args

    try:
        src_node = vfs.get_node_by_path(src_path)
    except Exception as e:
        return CommandResult(error=f"Error: source not found: {e}", status="error")

    try:
        dest_node = vfs.get_node_by_path(dest_path)
    except Exception as e:
        return CommandResult(error=f"Error: target not found: {e}", status="error")

    # Prevent copying into one of its own descendants
    if vfs.is_descendant(src_node, dest_node):
        return CommandResult(
            error="Cannot copy a node into one of its own descendants",
            status="error"
        )

    if callable(dest_node.tag):
        return CommandResult(
            error=f"Cannot copy into {_local_tag(dest_node.tag)} node",
            status="error"
        )

    try:
        vfs.cp_node(src_node, dest_node)
        src_display = _local_tag(src_node.tag)
        return CommandResult(output=f"Copied '{src_display}' to '{vfs.build_path(dest_node)}'")
    except Exception as e:
        return CommandResult(error=f"Error copying: {e}", status="error")


def cmd_mv(args, vfs):
    """
    Move a node to a new location.

    Syntax:
      mv <source_path> <target_path>   # move source as last child of target
      mv <source_path> <sibling_index> # reorder source among siblings by index (1-based)
    """
    if len(args) != 2:
        return CommandResult(error="Usage: mv <source> <target_path|sibling_index>", status="error")

    src_path, target = args

    try:
        src_node = vfs.get_node_by_path(src_path)
    except Exception as e:
        return CommandResult(error=f"Error: source not found: {e}", status="error")

    if src_node == vfs.root:
        return CommandResult(error="Error: cannot move root", status="error")

    parent = src_node.getparent()
    if parent is None:
        return CommandResult(error="Error: source node has no parent", status="error")

    src_display = _local_tag(src_node.tag)
    parent_display = _local_tag(parent.tag)

    # Case 1: target is an index (sibling reordering)
    try:
        index = int(target)
        siblings = [c for c in parent if c != src_node]

        if index < 1:
            index = 1
        elif index > len(siblings) + 1:
            index = len(siblings) + 1

        parent.remove(src_node)
        siblings.insert(index - 1, src_node)

        for child in list(parent):
            parent.remove(child)
        for child in siblings:
            parent.append(child)

        return CommandResult(
            output=f"Moved '{src_display}' to position {index} under parent '{parent_display}'"
        )

    except ValueError:
        # Case 2: target is a path (move to another parent)
        try:
            target_node = vfs.get_node_by_path(target)
        except Exception as e:
            return CommandResult(error=f"Error: target not found: {e}", status="error")

        if src_node == target_node:
            return CommandResult(error="Error: source and target are the same node", status="error")

        # Disallow moving cwd or its ancestors
        if vfs.is_cwd_or_ancestor(src_node):
            return CommandResult(
                error=f"Cannot move current directory or one of its ancestors: {vfs.build_path(src_node)}",
                status="error"
            )

        # Prevent moving into one of its own descendants
        if vfs.is_descendant(src_node, target_node):
            return CommandResult(
                error="Error: cannot move a node into one of its descendants",
                status="error"
            )

        if callable(target_node.tag):
            return CommandResult(
                error=f"Cannot move into {_local_tag(target_node.tag)} node",
                status="error"
            )

        target_display = _local_tag(target_node.tag)
        parent.remove(src_node)
        target_node.append(src_node)

        return CommandResult(
            output=f"Moved '{src_display}' as last child of '{target_display}'"
        )


def cmd_save(args, vfs):
    filepath = None
    pretty = True
    args_copy = args[:]

    if '--raw' in args_copy:
        pretty = False
        args_copy.remove('--raw')

    if args_copy:
        filepath = args_copy[0]

    try:
        result_msg = vfs.save(filepath, pretty=pretty)
        return CommandResult(output=result_msg, status="ok")
    except Exception as e:
        return CommandResult(error=f"Error saving: {e}", status="error")


def cmd_cat(args, vfs):
    """Display the XML/HTML serialization or inner text of a node. Usage: cat [path] [--raw]"""
    path = None
    pretty = True
    args_copy = args[:]

    if '--raw' in args_copy:
        pretty = False
        args_copy.remove('--raw')

    if args_copy:
        path = args_copy[0]

    try:
        output = vfs.render(path, pretty=pretty)
        return CommandResult(output=output or "", status="ok")
    except Exception as e:
        return CommandResult(error=f"Error displaying content: {e}", status="error")


def cmd_getattr(args, vfs):
    """Get attribute value of a node at optional path (defaults to cwd). Usage: getattr [path] <attr_name>"""
    try:
        node, rem_args = _resolve_target_and_args(args, vfs, required_non_path_args=1)
    except ValueError as e:
        if str(e) == "Invalid number of arguments":
            return CommandResult(error="Usage: getattr [path] <attribute_name>", status="error")
        return CommandResult(error=f"Error: {e}", status="error")

    node_display = _local_tag(node.tag)
    if callable(node.tag):
        return CommandResult(error=f"Node '{node_display}' does not support attributes", status="error")

    attr_name = rem_args[0]
    value = node.get(attr_name)
    if value is None:
        return CommandResult(error=f"Attribute '{attr_name}' not found on node '{node_display}'", status="error")
    return CommandResult(output=value)


def cmd_setattr(args, vfs):
    """Set attribute value on node at optional path (defaults to cwd). Usage: setattr [path] <attr_name> <val>"""
    try:
        node, rem_args = _resolve_target_and_args(args, vfs, required_non_path_args=2)
    except ValueError as e:
        if str(e) == "Invalid number of arguments":
            return CommandResult(error="Usage: setattr [path] <attribute_name> <attribute_value>", status="error")
        return CommandResult(error=f"Error: {e}", status="error")

    node_display = _local_tag(node.tag)
    if callable(node.tag):
        return CommandResult(error=f"Node '{node_display}' does not support attributes", status="error")

    attr_name, attr_value = rem_args
    try:
        node.set(attr_name, attr_value)
        return CommandResult(output=f"Set attribute '{attr_name}' = '{attr_value}' on node '{node_display}'")
    except Exception as e:
        return CommandResult(error=f"Error: {e}", status="error")


def cmd_delattr(args, vfs):
    """Delete attribute from node at optional path (defaults to cwd). Usage: delattr [path] <attr_name>"""
    try:
        node, rem_args = _resolve_target_and_args(args, vfs, required_non_path_args=1)
    except ValueError as e:
        if str(e) == "Invalid number of arguments":
            return CommandResult(error="Usage: delattr [path] <attribute_name>", status="error")
        return CommandResult(error=f"Error: {e}", status="error")

    node_display = _local_tag(node.tag)
    if callable(node.tag):
        return CommandResult(error=f"Node '{node_display}' does not support attributes", status="error")

    attr_name = rem_args[0]
    try:
        if attr_name in node.attrib:
            del node.attrib[attr_name]
            return CommandResult(output=f"Deleted attribute '{attr_name}' from node '{node_display}'")
        else:
            return CommandResult(error=f"Attribute '{attr_name}' not found on node '{node_display}'", status="error")
    except Exception as e:
        return CommandResult(error=f"Error: {e}", status="error")


def cmd_lsattr(args, vfs):
    """List all attributes on node at optional path (defaults to cwd). Usage: lsattr [path]"""
    try:
        node, _ = _resolve_target_and_args(args, vfs, required_non_path_args=0)
    except ValueError as e:
        if str(e) == "Invalid number of arguments":
            return CommandResult(error="Usage: lsattr [path]", status="error")
        return CommandResult(error=str(e), status="error")

    node_display = _local_tag(node.tag)
    if callable(node.tag):
        return CommandResult(output=f"No attributes on node '{node_display}'")

    if not node.attrib:
        return CommandResult(output=f"No attributes on node '{node_display}'")
    attrs = '\n'.join(f"{k}='{v}'" for k, v in node.attrib.items())
    return CommandResult(output=attrs)


def cmd_count(args, vfs):
    """Count child elements of cwd, optionally filtered by tag. Usage: count [tag]"""
    if vfs.cwd is None:
        return CommandResult(error="No current node selected.", status="error")

    tag_filter = args[0] if args else None
    children = list(vfs.cwd)

    if tag_filter:
        count = sum(1 for c in children if _local_tag(c.tag) == tag_filter or c.tag == tag_filter)
        return CommandResult(output=str(count))
    else:
        return CommandResult(output=str(len(children)))


def cmd_grep(args, vfs):
    """Search for inner text matching a pattern across the current subtree. Usage: grep <pattern>"""
    if not args:
        return CommandResult(error="Usage: grep <pattern>", status="error")

    pattern = ' '.join(args).lower()
    matches = []

    def _search(node):
        if node.text and pattern in node.text.lower():
            try:
                path = vfs.build_path(node)
                snippet = node.text.strip().replace('\n', ' ')
                if len(snippet) > 80:
                    snippet = snippet[:77] + "..."
                matches.append(f"{path}: {snippet}")
            except Exception:
                pass

        for child in node:
            _search(child)

    _search(vfs.cwd)

    if not matches:
        return CommandResult(output="No matches found.", status="ok")

    return CommandResult(output='\n'.join(matches), status="ok")


def cmd_pwd(args, vfs):
    try:
        cwd = vfs.build_path(vfs.cwd)
        return CommandResult(output=cwd)
    except Exception as e:
        return CommandResult(error=str(e), status="error")


def cmd_clear(args, vfs):
    """Clear the terminal screen."""
    return CommandResult(output="\033[2J\033[H", status="ok")


def cmd_help(args, vfs):
    """Show help for commands."""
    help_text = """
Available commands:

Mounting & Lifecycle:
  mount <name> <file|url>         - Mount an XML/HTML document or URL.
  unmount <name>                  - Unmount a mounted document.
  exit, quit                      - Exit the shell.

Navigation & Inspection:
  pwd                             - Print absolute path of the current element.
  ls [path]                       - List child tags under current or target element.
  cd <path|.. [count]|- >         - Change working node (.. up, - previous directory).
  next [count]                    - Move to next (younger) sibling (default: 1).
  prev [count]                    - Move to previous (older) sibling (default: 1).
  tree [depth]                    - Print subtree, optionally folded at max depth.
  cat [path] [--raw]              - Display formatted XML/HTML; --raw disables indent.
  clear                           - Clear the terminal screen.

Node Manipulation:
  mkdir <tag> [index]             - Create child element (alias for 'add').
  add <tag> [index]               - Add child element, optionally at 1-based index.
  rm <path>                       - Remove node at specified path.
  rename <newtag>                 - Rename current element's tag.
  cp <source> <target>            - Deep-copy node from source into target.
  mv <source> <target|index>      - Move node to new parent or reorder among siblings.

Text & Attributes:
  text [new text]                 - Get or set inner text content of current element.
  getattr [path] <attr>           - Get attribute value (alias: get).
  setattr [path] <attr> <val>     - Set attribute value (alias: set).
  delattr [path] <attr>           - Delete attribute from element.
  lsattr [path]                   - List all attributes of element.

Search & Persistence:
  count [tag]                     - Count children of current node, optionally by tag.
  grep <pattern>                  - Search text across subtree and print matching paths.
  find <xpath>                    - Query subtree using XPath and print matching paths.
  save [filepath] [--raw]         - Save mounted document back to disk.

  help                            - Show this help message.
"""
    return CommandResult(output=help_text.strip())


def dispatch_command(cmdline: str, vfs) -> tuple[Optional[CommandResult], bool]:
    """
    Parse and dispatch a command line string.

    Returns:
        - result: CommandResult or None (command result, or None if no command executed)
        - done: bool (True if command ends the session, like 'exit')
    """
    cmdline = cmdline.strip()
    if not cmdline:
        return None, False

    parts = cmdline.split()
    cmd, *args = parts

    if cmd in ('exit', 'quit'):
        return CommandResult(output="bye"), True

    handler = COMMANDS.get(cmd)
    if handler is None:
        return CommandResult(error=f"Unknown command: {cmd}", status="error"), False

    result = handler(args, vfs)
    return result, False


COMMANDS = {
    # Lifecycle
    "mount": cmd_mount,
    "mount-url": cmd_mount,  # Backwards compatibility alias
    "unmount": cmd_unmount,

    # Navigation & Inspection
    "ls": cmd_ls,
    "cd": cmd_cd,
    "next": cmd_next,
    "prev": cmd_prev,
    "tree": cmd_tree,
    "pwd": cmd_pwd,
    "cat": cmd_cat,
    "clear": cmd_clear,

    # Attributes & Text
    "text": cmd_text,
    "getattr": cmd_getattr,
    "get": cmd_getattr,      # Backwards compatibility alias
    "setattr": cmd_setattr,
    "set": cmd_setattr,      # Backwards compatibility alias
    "delattr": cmd_delattr,
    "lsattr": cmd_lsattr,

    # Node Manipulation
    "add": cmd_add,
    "mkdir": cmd_add,        # Shell-friendly alias
    "rm": cmd_rm,
    "rename": cmd_rename,
    "cp": cmd_cp,
    "mv": cmd_mv,

    # Search & Persistence
    "count": cmd_count,
    "grep": cmd_grep,
    "find": cmd_find,
    "save": cmd_save,

    "help": cmd_help,
}
