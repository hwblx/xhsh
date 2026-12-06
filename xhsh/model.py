"""
Implements a virtual file system for navigating XML/HTML documents.

Copyright (c) 2026 hwblx
"""

from copy import deepcopy
from urllib.parse import urlparse

from lxml import etree, html
import requests


def _local_tag(tag):
    """Return the local name part of a tag, stripping Clark notation {namespace} if present."""
    if callable(tag):
        name = getattr(tag, "__name__", "")
        if name == "Comment" or tag == etree.Comment:
            return "#comment"
        return f"#{name.lower()}" if name else "#special"
    if not isinstance(tag, str):
        return str(tag)
    if tag.startswith('{') and '}' in tag:
        return tag[tag.find('}') + 1:]
    return tag


class VirtualFileSystem:
    """Represents a virtual file system for XML/HTML tree navigation."""

    def __init__(self):
        """Initialize the root element and set current working directory."""
        self.root = etree.Element("vfs-root")
        self.cwd = self.root  # current working directory node
        self.oldpwd = None    # previous working directory node
        self.mounts = {}

    def mount(self, name, filepath):
        """Mount a file under the given name into the virtual file system."""

        if self.root.find(name) is not None:
            raise ValueError(f"Mount '{name}' already exists")

        if filepath.lower().endswith('.html'):
            parsed_root = html.parse(filepath).getroot()
        elif filepath.lower().endswith('.xml'):
            parsed_root = etree.parse(filepath).getroot()
        else:
            raise ValueError("Only .html and .xml files are supported")

        mount_point = etree.SubElement(self.root, name)
        mount_point.append(parsed_root)
        self.mounts[name] = filepath

    def get_mount_node_for_node(self, node):
        """Return the top-level mount point element containing the given node, or None."""
        current = node
        while current is not None and current != self.root:
            if current.getparent() == self.root:
                return current
            current = current.getparent()
        return None

    def get_mount_name_for_node(self, node):
        """Return the mount name containing the given node, or None."""
        mount_node = self.get_mount_node_for_node(node)
        return mount_node.tag if mount_node is not None else None

    def is_ancestor(self, node, potential_ancestor):
        """Check if potential_ancestor is an ancestor of node (or the node itself)."""
        current = node
        while current is not None:
            if current == potential_ancestor:
                return True
            current = current.getparent()
        return False

    def is_descendant(self, node, potential_descendant):
        """Check if potential_descendant is a descendant of node (or the node itself)."""
        return self.is_ancestor(potential_descendant, node)

    def is_cwd_or_ancestor(self, node):
        """Check if node is cwd or an ancestor of cwd."""
        return self.is_ancestor(self.cwd, node)

    def unmount(self, name):
        """Unmount a mounted document by name."""
        mount_node = self.root.find(name)
        if mount_node is None:
            raise ValueError(f"No such mount '{name}'")

        # Check if the current working node is under the mount being removed
        if self.is_descendant(mount_node, self.cwd):
            self.cwd = self.root

        self.root.remove(mount_node)
        self.mounts.pop(name, None)

    def get_node_by_path(self, path):
        """
        Resolve a VFS path to an element node.
        Supports:
          - Absolute and relative paths
          - Parent references (..)
          - Indexed tags (e.g., div[2])
          - Local tag matching (ignoring XML namespace prefixes)
        """

        def split_path(p):
            return p.strip('/').split('/')

        def get_parent_or_error(node):
            parent = node.getparent()
            if parent is None:
                raise ValueError("Already at root, cannot go up")
            return parent

        def parse_tag_with_index(part):
            if '[' in part and part.endswith(']'):
                tag = part[:part.index('[')]
                try:
                    index = int(part[part.index('[') + 1:-1])
                except ValueError:
                    raise ValueError(f"Invalid index in path segment '{part}'")
            else:
                tag = part
                index = 1
            return tag, index

        def get_child_by_tag_and_index(node, tag, index):
            # Match children by local tag name, or exact tag name
            matches = [
                c for c in node
                if _local_tag(c.tag) == tag or c.tag == tag
            ]
            if index < 1 or index > len(matches):
                node_display = _local_tag(node.tag)
                raise ValueError(f"No such child '{tag}[{index}]' under '{node_display}'")
            return matches[index - 1]

        # Main logic
        if not path or path == '.':
            return self.cwd

        current = self.root if path.startswith('/') else self.cwd
        parts = split_path(path)

        for part in parts:
            if part in ('', '.'):
                continue
            elif part == '..':
                current = get_parent_or_error(current)
            else:
                tag, index = parse_tag_with_index(part)
                current = get_child_by_tag_and_index(current, tag, index)

        return current

    def get_child_segments(self, node=None):
        """Return formatted segment names for immediate children of node with duplicate indices."""
        target = self.cwd if node is None else node
        children = list(target)

        if not children:
            return []

        tags = {}
        for child in children:
            ltag = _local_tag(child.tag)
            tags[ltag] = tags.get(ltag, 0) + 1

        seen = {}
        result = []
        for child in children:
            ltag = _local_tag(child.tag)
            seen[ltag] = seen.get(ltag, 0) + 1
            count = tags[ltag]
            result.append(f"{ltag}[{seen[ltag]}]" if count > 1 else ltag)

        return result

    def ls(self, path=None):
        """List child element tags under the specified or current node."""
        node = self.get_node_by_path(path) if path else self.cwd
        segments = self.get_child_segments(node)
        return ' '.join(segments) if segments else "(empty)"

    def build_path(self, node):
        """Build path from root to node, showing indices for duplicate siblings using local tags."""

        def tag_with_optional_index(n):
            parent = n.getparent()
            ltag = _local_tag(n.tag)
            if parent is None:
                return ltag
            siblings = [c for c in parent if _local_tag(c.tag) == ltag]
            if len(siblings) > 1:
                index = siblings.index(n) + 1
                return f"{ltag}[{index}]"
            return ltag

        if node is None:
            raise ValueError("Node is None")

        if node == self.root:
            return "/"

        parts = []
        current = node

        while current is not None and current != self.root:
            parts.append(tag_with_optional_index(current))
            current = current.getparent()

        return "/" + "/".join(reversed(parts))

    def mount_url(self, name, url):
        """Mount an XML/HTML document from a URL under the given name."""

        if self.root.find(name) is not None:
            raise ValueError(f"Mount '{name}' already exists")

        parsed = urlparse(url)
        ext = parsed.path.lower().rsplit('.', 1)[-1]

        if ext not in ('html', 'htm', 'xml'):
            raise ValueError("Only .html, .htm and .xml URLs are supported")

        try:
            response = requests.get(url, timeout=10)
            response.raise_for_status()
        except Exception as e:
            raise ValueError(f"Failed to fetch URL: {e}")

        content = response.content

        if ext in ('html', 'htm'):
            parsed_root = html.fromstring(content)
        else:  # xml
            parser = etree.XMLParser(recover=True)
            parsed_root = etree.fromstring(content, parser=parser)

        mount_point = etree.SubElement(self.root, name)
        mount_point.append(parsed_root)

    def cp_node(self, src_node, dest_node):
        """Copy src_node and append it to dest_node."""
        new_node = deepcopy(src_node)
        dest_node.append(new_node)

    def serialize(self, node, pretty=True, xml_declaration=False, as_bytes=False):
        """
        Serialize an element node with optional formatting.

        Args:
            node: An lxml Element or HtmlElement.
            pretty (bool): Whether to format indentation.
            xml_declaration (bool): Whether to include an XML declaration.
            as_bytes (bool): If True returns bytes (utf-8), else returns unicode string.
        """
        if node is None:
            raise ValueError("No node provided to serialize.")

        method = "html" if isinstance(node, html.HtmlElement) else "xml"
        encoding = "utf-8" if as_bytes else "unicode"
        is_special = callable(node.tag)

        if pretty and not is_special:
            node_copy = deepcopy(node)
            etree.indent(node_copy, space="  ")
            output_node = node_copy
        else:
            output_node = node

        output = etree.tostring(
            output_node,
            pretty_print=pretty and not is_special,
            encoding=encoding,
            method=method,
            with_tail=False,
            xml_declaration=xml_declaration if not is_special else False,
        )
        return output if as_bytes else output.strip()

    def save(self, filepath=None, pretty=True):
        """
        Save the XML document for the current mountpoint.

        Args:
            filepath (str or None): Optional path to save to; if None, saves to original mount file.
            pretty (bool): Whether to pretty-print/indent the saved XML.
        """
        mount_node = self.get_mount_node_for_node(self.cwd)
        if mount_node is None:
            raise ValueError("Cannot save: no mounted document above current node")

        mount_name = mount_node.tag
        if len(mount_node) == 0:
            raise ValueError(f"Mounted node '{mount_name}' is empty or invalid")

        doc_root = mount_node[0]

        if filepath is None:
            filepath = self.mounts.get(mount_name)
            if not filepath:
                raise ValueError(f"No original filepath for mount '{mount_name}'")

        xml_data = self.serialize(doc_root, pretty=pretty, xml_declaration=True, as_bytes=True)

        with open(filepath, "wb") as f:
            f.write(xml_data)

        # Update mount path if user gave a new filepath
        self.mounts[mount_name] = filepath

        return f"Saved '{mount_name}' to '{filepath}'"

    def render(self, path=None, pretty=True):
        """Return a string representation of the given node (or cwd), with optional pretty formatting."""
        try:
            node = self.get_node_by_path(path) if path else self.cwd
        except Exception as e:
            raise ValueError(f"Invalid path: {e}")

        if node is None:
            raise ValueError("No node found to render.")

        try:
            return self.serialize(node, pretty=pretty, xml_declaration=False, as_bytes=False)
        except Exception as e:
            raise RuntimeError(f"Error rendering node: {e}")
