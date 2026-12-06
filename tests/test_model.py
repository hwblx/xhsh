import pytest
from lxml import etree, html
from xhsh.model import VirtualFileSystem

HTML_CONTENT = "<html><body><h1>Title</h1></body></html>"
HTML_WITH_COMMENTS = "<html><body><div><div>1</div><!-- first comment --><div>2</div><!-- second comment --></div></body></html>"
XML_CONTENT = "<root><item>1</item><sub item='val'><leaf/></sub></root>"


def create_temp_file(tmp_path, name, content):
    path = tmp_path / name
    path.write_text(content, encoding="utf-8")
    return str(path)


def test_mount_html(tmp_path):
    vfs = VirtualFileSystem()
    html_path = create_temp_file(tmp_path, "xhsh_test.html", HTML_CONTENT)

    vfs.mount("web", html_path)
    assert "web" in vfs.mounts
    assert vfs.ls("/web").startswith("html")


def test_mount_html_with_comments(tmp_path):
    vfs = VirtualFileSystem()
    html_path = create_temp_file(tmp_path, "xhsh_comments.html", HTML_WITH_COMMENTS)

    vfs.mount("web", html_path)
    listing = vfs.ls("/web/html/body/div")
    assert "div[1] #comment[1] div[2] #comment[2]" == listing

    comment1 = vfs.get_node_by_path("/web/html/body/div/#comment[1]")
    assert comment1.text == " first comment "
    assert vfs.build_path(comment1) == "/web/html/body/div/#comment[1]"

    comment2 = vfs.get_node_by_path("/web/html/body/div/#comment[2]")
    assert comment2.text == " second comment "
    assert vfs.build_path(comment2) == "/web/html/body/div/#comment[2]"


def test_mount_xml(tmp_path):
    vfs = VirtualFileSystem()
    xml_path = create_temp_file(tmp_path, "xhsh_test.xml", XML_CONTENT)

    vfs.mount("data", xml_path)
    assert "data" in vfs.mounts
    assert vfs.ls("/data").startswith("root")


def test_mount_invalid_extension(tmp_path):
    vfs = VirtualFileSystem()
    invalid_path = create_temp_file(tmp_path, "xhsh_test.txt", "Not valid XML or HTML")

    with pytest.raises(ValueError, match="Only .html and .xml files are supported"):
        vfs.mount("fail", invalid_path)


def test_mount_duplicate(tmp_path):
    vfs = VirtualFileSystem()
    xml_path = create_temp_file(tmp_path, "xhsh_test.xml", XML_CONTENT)

    vfs.mount("data", xml_path)

    with pytest.raises(ValueError, match="Mount 'data' already exists"):
        vfs.mount("data", xml_path)


def test_unmount_basic(tmp_path):
    vfs = VirtualFileSystem()
    xml_path = create_temp_file(tmp_path, "xhsh_test.xml", XML_CONTENT)
    vfs.mount("data", xml_path)

    vfs.unmount("data")
    assert "data" not in vfs.mounts
    assert vfs.root.find("data") is None


def test_unmount_resets_cwd_when_inside(tmp_path):
    vfs = VirtualFileSystem()
    xml_path = create_temp_file(tmp_path, "xhsh_test.xml", XML_CONTENT)
    vfs.mount("data", xml_path)

    vfs.cwd = vfs.get_node_by_path("/data/root/item")
    assert vfs.cwd != vfs.root

    vfs.unmount("data")
    assert vfs.cwd == vfs.root


def test_unmount_nonexistent():
    vfs = VirtualFileSystem()
    with pytest.raises(ValueError, match="No such mount 'missing'"):
        vfs.unmount("missing")


def test_hierarchy_methods(tmp_path):
    vfs = VirtualFileSystem()
    xml_path = create_temp_file(tmp_path, "xhsh_test.xml", XML_CONTENT)
    vfs.mount("data", xml_path)

    root_node = vfs.get_node_by_path("/data/root")
    sub_node = vfs.get_node_by_path("/data/root/sub")
    leaf_node = vfs.get_node_by_path("/data/root/sub/leaf")
    item_node = vfs.get_node_by_path("/data/root/item")

    # Ancestor checks
    assert vfs.is_ancestor(leaf_node, sub_node) is True
    assert vfs.is_ancestor(leaf_node, root_node) is True
    assert vfs.is_ancestor(sub_node, leaf_node) is False
    assert vfs.is_ancestor(leaf_node, leaf_node) is True
    assert vfs.is_ancestor(item_node, sub_node) is False

    # Descendant checks
    assert vfs.is_descendant(sub_node, leaf_node) is True
    assert vfs.is_descendant(root_node, leaf_node) is True
    assert vfs.is_descendant(leaf_node, root_node) is False

    # CWD checks
    vfs.cwd = leaf_node
    assert vfs.is_cwd_or_ancestor(leaf_node) is True
    assert vfs.is_cwd_or_ancestor(sub_node) is True
    assert vfs.is_cwd_or_ancestor(root_node) is True
    assert vfs.is_cwd_or_ancestor(item_node) is False


def test_get_mount_for_node(tmp_path):
    vfs = VirtualFileSystem()
    xml_path = create_temp_file(tmp_path, "xhsh_test.xml", XML_CONTENT)
    vfs.mount("data", xml_path)

    leaf = vfs.get_node_by_path("/data/root/sub/leaf")
    mount_node = vfs.get_mount_node_for_node(leaf)
    assert mount_node is not None
    assert mount_node.tag == "data"
    assert vfs.get_mount_name_for_node(leaf) == "data"

    assert vfs.get_mount_node_for_node(vfs.root) is None
    assert vfs.get_mount_name_for_node(vfs.root) is None


def test_serialize_xml():
    vfs = VirtualFileSystem()
    elem = etree.Element("root")
    child = etree.SubElement(elem, "child")
    child.text = "content"

    output = vfs.serialize(elem, pretty=True, as_bytes=False)
    assert "<root>" in output
    assert "  <child>content</child>" in output

    output_raw = vfs.serialize(elem, pretty=False, as_bytes=False)
    assert "<root><child>content</child></root>" in output_raw

    output_bytes = vfs.serialize(elem, pretty=True, xml_declaration=True, as_bytes=True)
    assert isinstance(output_bytes, bytes)
    assert output_bytes.startswith(b"<?xml")


def test_serialize_html():
    vfs = VirtualFileSystem()
    doc = html.fromstring("<div><p>Hello</p></div>")

    output = vfs.serialize(doc, pretty=False, as_bytes=False)
    assert "<div><p>Hello</p></div>" in output


def test_serialize_comment(tmp_path):
    vfs = VirtualFileSystem()
    html_path = create_temp_file(tmp_path, "xhsh_comments.html", HTML_WITH_COMMENTS)
    vfs.mount("web", html_path)

    comment = vfs.get_node_by_path("/web/html/body/div/#comment[1]")
    output = vfs.serialize(comment, pretty=True)
    assert output == "<!-- first comment -->"

    rendered = vfs.render("/web/html/body/div/#comment[1]")
    assert rendered == "<!-- first comment -->"
