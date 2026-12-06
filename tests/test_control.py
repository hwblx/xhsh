from lxml import etree
from xhsh.control import (
    cmd_cat,
    cmd_save,
    cmd_find,
    cmd_add,
    cmd_lsattr,
    cmd_delattr,
    cmd_setattr,
    cmd_getattr,
    cmd_cd,
    cmd_next,
    cmd_prev,
    cmd_cp,
    cmd_rm,
    cmd_mv,
    cmd_tree,
    cmd_text,
    cmd_rename,
    cmd_count,
    cmd_grep,
    cmd_clear,
    cmd_help,
    CommandResult,
)
from xhsh.model import VirtualFileSystem


def create_test_vfs():
    """
    Creates a real VirtualFileSystem with a mounted sample tree:
    /root (mount point)
      └── a (text: "Apple")
      └── b
          ├── b1 (text: "Banana 1")
          └── b2 (text: "Banana 2")
      └── c (text: "Cherry")
    Working directory (cwd) is set to /root.
    """
    vfs = VirtualFileSystem()
    mount_point = etree.SubElement(vfs.root, "root")
    a = etree.SubElement(mount_point, "a")
    a.text = "Apple"
    b = etree.SubElement(mount_point, "b")
    b1 = etree.SubElement(b, "b1")
    b1.text = "Banana 1"
    b2 = etree.SubElement(b, "b2")
    b2.text = "Banana 2"
    c = etree.SubElement(mount_point, "c")
    c.text = "Cherry"

    vfs.mounts["root"] = None
    vfs.cwd = mount_point
    return vfs


def create_test_vfs_with_comments():
    """
    Creates a real VirtualFileSystem with comments:
    /root (mount point)
      └── a (text: "Apple")
      └── <!-- first comment -->
      └── b
      └── <!-- second comment -->
    """
    vfs = VirtualFileSystem()
    mount_point = etree.SubElement(vfs.root, "root")
    a = etree.SubElement(mount_point, "a")
    a.text = "Apple"
    c1 = etree.Comment("first comment")
    mount_point.append(c1)
    b = etree.SubElement(mount_point, "b")
    c2 = etree.Comment("second comment")
    mount_point.append(c2)

    vfs.mounts["root"] = None
    vfs.cwd = mount_point
    return vfs


def test_cd_comment_node():
    vfs = create_test_vfs_with_comments()
    result = cmd_cd(["#comment[1]"], vfs)
    assert result.status == "ok"
    assert vfs.build_path(vfs.cwd) == "/root/#comment[1]"
    assert vfs.cwd.text == "first comment"

    # Go back up
    result_up = cmd_cd([".."], vfs)
    assert result_up.status == "ok"
    assert vfs.cwd.tag == "root"


def test_next_prev_with_comments():
    vfs = create_test_vfs_with_comments()
    vfs.cwd = vfs.get_node_by_path("/root/a")

    # Step next into first comment
    res_next1 = cmd_next([], vfs)
    assert res_next1.status == "ok"
    assert vfs.build_path(vfs.cwd) == "/root/#comment[1]"

    # Step next into b
    res_next2 = cmd_next([], vfs)
    assert res_next2.status == "ok"
    assert vfs.cwd.tag == "b"

    # Step prev back to first comment
    res_prev = cmd_prev([], vfs)
    assert res_prev.status == "ok"
    assert vfs.build_path(vfs.cwd) == "/root/#comment[1]"


def test_comment_add_rejected():
    vfs = create_test_vfs_with_comments()
    cmd_cd(["#comment[1]"], vfs)
    result = cmd_add(["subtag"], vfs)
    assert result.status == "error"
    assert "Cannot add child under #comment node" in result.error


def test_comment_rename_rejected():
    vfs = create_test_vfs_with_comments()
    cmd_cd(["#comment[1]"], vfs)
    result = cmd_rename(["newname"], vfs)
    assert result.status == "error"
    assert "Cannot rename #comment node" in result.error


def test_comment_cp_target_rejected():
    vfs = create_test_vfs_with_comments()
    result = cmd_cp(["/root/a", "/root/#comment[1]"], vfs)
    assert result.status == "error"
    assert "Cannot copy into #comment node" in result.error


def test_comment_cp_source():
    vfs = create_test_vfs_with_comments()
    result = cmd_cp(["/root/#comment[1]", "/root/b"], vfs)
    assert result.status == "ok"
    assert vfs.ls("/root/b") == "#comment"


def test_comment_mv_target_rejected():
    vfs = create_test_vfs_with_comments()
    result = cmd_mv(["/root/a", "/root/#comment[1]"], vfs)
    assert result.status == "error"
    assert "Cannot move into #comment node" in result.error


def test_comment_attributes():
    vfs = create_test_vfs_with_comments()
    res_get = cmd_getattr(["/root/#comment[1]", "attr"], vfs)
    assert res_get.status == "error"
    assert "does not support attributes" in res_get.error

    res_set = cmd_setattr(["/root/#comment[1]", "attr", "val"], vfs)
    assert res_set.status == "error"
    assert "does not support attributes" in res_set.error

    res_del = cmd_delattr(["/root/#comment[1]", "attr"], vfs)
    assert res_del.status == "error"
    assert "does not support attributes" in res_del.error

    res_ls = cmd_lsattr(["/root/#comment[1]"], vfs)
    assert res_ls.status == "ok"
    assert "No attributes on node '#comment'" in res_ls.output


def test_comment_text_inspect_and_edit():
    vfs = create_test_vfs_with_comments()
    cmd_cd(["#comment[1]"], vfs)
    res_get = cmd_text([], vfs)
    assert res_get.output == "first comment"

    res_set = cmd_text(["updated", "comment"], vfs)
    assert res_set.status == "ok"
    assert vfs.cwd.text == "updated comment"


def test_comment_cat():
    vfs = create_test_vfs_with_comments()
    cmd_cd(["#comment[1]"], vfs)
    result = cmd_cat([], vfs)
    assert result.status == "ok"
    assert result.output == "<!--first comment-->"

    result_path = cmd_cat(["/root/#comment[2]"], vfs)
    assert result_path.status == "ok"
    assert result_path.output == "<!--second comment-->"


def test_comment_rm():
    vfs = create_test_vfs_with_comments()
    result = cmd_rm(["/root/#comment[1]"], vfs)
    assert result.status == "ok"
    assert "Removed <#comment> from /root" in result.output
    assert vfs.ls("/root") == "a b #comment"


def test_cd_path():
    vfs = create_test_vfs()
    result = cmd_cd(["b"], vfs)
    assert isinstance(result, CommandResult)
    assert result.status == "ok"
    assert vfs.cwd.tag == "b"
    assert vfs.oldpwd.tag == "root"


def test_cd_up():
    vfs = create_test_vfs()
    vfs.cwd = vfs.get_node_by_path("/root/b/b1")
    result = cmd_cd([".."], vfs)
    assert isinstance(result, CommandResult)
    assert result.status == "ok"
    assert vfs.cwd.tag == "b"


def test_cd_up_twice():
    vfs = create_test_vfs()
    vfs.cwd = vfs.get_node_by_path("/root/b/b1")
    result = cmd_cd(["..", "2"], vfs)
    assert isinstance(result, CommandResult)
    assert result.status == "ok"
    assert vfs.cwd.tag == "root"


def test_cd_up_past_root():
    vfs = create_test_vfs()
    vfs.cwd = vfs.root
    result = cmd_cd(["..", "2"], vfs)
    assert isinstance(result, CommandResult)
    assert result.status == "error"
    assert result.error == "Already at root, cannot go up"
    assert vfs.cwd == vfs.root


def test_cd_dash_oldpwd():
    vfs = create_test_vfs()
    # Jump from /root into b
    cmd_cd(["b"], vfs)
    assert vfs.cwd.tag == "b"
    assert vfs.oldpwd.tag == "root"

    # cd - should jump back to /root
    result = cmd_cd(["-"], vfs)
    assert result.status == "ok"
    assert result.output == "/root"
    assert vfs.cwd.tag == "root"
    assert vfs.oldpwd.tag == "b"

    # cd - again should jump back to /root/b
    result2 = cmd_cd(["-"], vfs)
    assert result2.status == "ok"
    assert result2.output == "/root/b"
    assert vfs.cwd.tag == "b"


def test_cd_dash_without_oldpwd():
    vfs = create_test_vfs()
    vfs.oldpwd = None
    result = cmd_cd(["-"], vfs)
    assert result.status == "error"
    assert "OLDPWD not set" in result.error


def test_next_sibling():
    vfs = create_test_vfs()
    vfs.cwd = vfs.get_node_by_path("/root/a")
    result = cmd_next([], vfs)
    assert isinstance(result, CommandResult)
    assert result.status == "ok"
    assert vfs.cwd.tag == "b"


def test_next_sibling_with_count():
    vfs = create_test_vfs()
    vfs.cwd = vfs.get_node_by_path("/root/a")
    result = cmd_next(["2"], vfs)
    assert result.status == "ok"
    assert vfs.cwd.tag == "c"


def test_next_sibling_out_of_bounds():
    vfs = create_test_vfs()
    vfs.cwd = vfs.get_node_by_path("/root/c")
    result = cmd_next([], vfs)
    assert result.status == "error"
    assert "No younger sibling" in result.error


def test_prev_sibling():
    vfs = create_test_vfs()
    vfs.cwd = vfs.get_node_by_path("/root/c")
    result = cmd_prev([], vfs)
    assert isinstance(result, CommandResult)
    assert result.status == "ok"
    assert vfs.cwd.tag == "b"


def test_prev_sibling_with_count():
    vfs = create_test_vfs()
    vfs.cwd = vfs.get_node_by_path("/root/c")
    result = cmd_prev(["2"], vfs)
    assert result.status == "ok"
    assert vfs.cwd.tag == "a"


def test_prev_sibling_out_of_bounds():
    vfs = create_test_vfs()
    vfs.cwd = vfs.get_node_by_path("/root/a")
    result = cmd_prev([], vfs)
    assert result.status == "error"
    assert "No older sibling" in result.error


def test_cd_invalid_path():
    vfs = create_test_vfs()
    result = cmd_cd(["/nonexistent"], vfs)
    assert isinstance(result, CommandResult)
    assert result.status == "error"
    assert "Error:" in result.error or result.error.startswith("Error")


def test_cmd_tree():
    vfs = create_test_vfs()
    vfs.cwd = vfs.get_node_by_path("/root/b")
    result = cmd_tree([], vfs)
    assert isinstance(result, CommandResult)
    assert "b" in result.output
    assert "b1" in result.output


def test_cmd_tree_no_mount():
    vfs = create_test_vfs()
    vfs.cwd = None
    result = cmd_tree([], vfs)
    assert result.status == "error"
    assert result.error == "Nothing mounted. Use 'mount' first."


def test_cmd_text_get():
    vfs = create_test_vfs()
    vfs.cwd = vfs.get_node_by_path("/root/a")
    vfs.cwd.text = "Hello"
    result = cmd_text([], vfs)
    assert result.output == "Hello"


def test_cmd_text_set():
    vfs = create_test_vfs()
    vfs.cwd = vfs.get_node_by_path("/root/a")
    result = cmd_text(["New", "text"], vfs)
    assert result.output == "a text set to: New text"
    assert vfs.cwd.text == "New text"


def test_cmd_text_set_empty_quotes():
    vfs = create_test_vfs()
    vfs.cwd = vfs.get_node_by_path("/root/a")
    vfs.cwd.text = "Old"
    result = cmd_text(["''"], vfs)
    assert result.output == "a text set to: None"
    assert vfs.cwd.text is None


def test_cmd_text_no_cwd():
    vfs = create_test_vfs()
    vfs.cwd = None
    result = cmd_text(["text"], vfs)
    assert result.status == "error"
    assert "No current node" in result.error


def test_cmd_getattr_on_cwd():
    vfs = create_test_vfs()
    vfs.cwd.set("foo", "bar")
    result = cmd_getattr(["foo"], vfs)
    assert isinstance(result, CommandResult)
    assert result.output == "bar"


def test_cmd_getattr_on_path():
    vfs = create_test_vfs()
    node = vfs.get_node_by_path("/root/b")
    node.set("baz", "qux")
    result = cmd_getattr(["/root/b", "baz"], vfs)
    assert isinstance(result, CommandResult)
    assert result.output == "qux"


def test_cmd_getattr_missing_attr():
    vfs = create_test_vfs()
    result = cmd_getattr(["nonexistent"], vfs)
    assert isinstance(result, CommandResult)
    assert result.status == "error"
    assert "not found" in result.error


def test_cmd_getattr_invalid_usage():
    vfs = create_test_vfs()
    result = cmd_getattr([], vfs)
    assert isinstance(result, CommandResult)
    assert result.status == "error"
    assert "Usage" in result.error


def test_cmd_getattr_invalid_path():
    vfs = create_test_vfs()
    result = cmd_getattr(["/invalidpath", "foo"], vfs)
    assert isinstance(result, CommandResult)
    assert result.status == "error"
    assert "Error" in result.error


def test_cmd_setattr_on_cwd():
    vfs = create_test_vfs()
    result = cmd_setattr(["foo", "bar"], vfs)
    assert isinstance(result, CommandResult)
    assert "Set attribute 'foo'" in result.output
    assert vfs.cwd.get("foo") == "bar"


def test_cmd_setattr_on_path():
    vfs = create_test_vfs()
    result = cmd_setattr(["/root/b", "baz", "qux"], vfs)
    node = vfs.get_node_by_path("/root/b")
    assert isinstance(result, CommandResult)
    assert "Set attribute 'baz'" in result.output
    assert node.get("baz") == "qux"


def test_cmd_setattr_invalid_usage():
    vfs = create_test_vfs()
    result = cmd_setattr(["only_one_arg"], vfs)
    assert isinstance(result, CommandResult)
    assert result.status == "error"
    assert "Usage" in result.error


def test_cmd_setattr_invalid_path():
    vfs = create_test_vfs()
    result = cmd_setattr(["/invalidpath", "foo", "bar"], vfs)
    assert isinstance(result, CommandResult)
    assert result.status == "error"
    assert "Error" in result.error


def test_cmd_delattr_on_cwd():
    vfs = create_test_vfs()
    vfs.cwd.set("foo", "bar")
    result = cmd_delattr(["foo"], vfs)
    assert isinstance(result, CommandResult)
    assert result.output == "Deleted attribute 'foo' from node 'root'"
    assert "foo" not in vfs.cwd.attrib


def test_cmd_delattr_on_path():
    vfs = create_test_vfs()
    node = vfs.get_node_by_path("/root/b")
    node.set("baz", "qux")
    result = cmd_delattr(["/root/b", "baz"], vfs)
    assert isinstance(result, CommandResult)
    assert result.output == "Deleted attribute 'baz' from node 'b'"
    assert "baz" not in node.attrib


def test_cmd_delattr_missing_attribute():
    vfs = create_test_vfs()
    result = cmd_delattr(["nonexistent"], vfs)
    assert isinstance(result, CommandResult)
    assert result.status == "error"
    assert "not found" in result.error


def test_cmd_delattr_invalid_path():
    vfs = create_test_vfs()
    result = cmd_delattr(["/invalidpath", "foo"], vfs)
    assert isinstance(result, CommandResult)
    assert result.status == "error"
    assert "Error" in result.error


def test_cmd_delattr_invalid_usage():
    vfs = create_test_vfs()
    result = cmd_delattr([], vfs)
    assert isinstance(result, CommandResult)
    assert result.status == "error"
    assert "Usage" in result.error


def test_cmd_lsattr_on_cwd():
    vfs = create_test_vfs()
    vfs.cwd.set("foo", "bar")
    result = cmd_lsattr([], vfs)
    assert isinstance(result, CommandResult)
    assert "foo='bar'" in result.output


def test_cmd_lsattr_on_path():
    vfs = create_test_vfs()
    node = vfs.get_node_by_path("/root/b")
    node.set("baz", "qux")
    result = cmd_lsattr(["/root/b"], vfs)
    assert isinstance(result, CommandResult)
    assert "baz='qux'" in result.output


def test_cmd_lsattr_no_attributes():
    vfs = create_test_vfs()
    result = cmd_lsattr([], vfs)
    assert isinstance(result, CommandResult)
    assert "No attributes" in result.output


def test_cmd_lsattr_invalid_path():
    vfs = create_test_vfs()
    result = cmd_lsattr(["/invalidpath"], vfs)
    assert isinstance(result, CommandResult)
    assert result.status == "error"


def test_cmd_lsattr_invalid_usage():
    vfs = create_test_vfs()
    result = cmd_lsattr(["/root/b", "extra_arg"], vfs)
    assert isinstance(result, CommandResult)
    assert result.status == "error"
    assert "Usage" in result.error


def test_cmd_add_default_append():
    vfs = create_test_vfs()
    result = cmd_add(["newtag"], vfs)
    assert result.output == "Added <newtag> under <root>"
    assert vfs.cwd[-1].tag == "newtag"


def test_cmd_add_at_index():
    vfs = create_test_vfs()
    result = cmd_add(["newtag", "1"], vfs)
    assert result.output == "Added <newtag> under <root>"
    assert vfs.cwd[0].tag == "newtag"


def test_cmd_add_invalid_index():
    vfs = create_test_vfs()
    result = cmd_add(["newtag", "0"], vfs)
    assert "Index must be 1 or greater" in result.error


def test_cmd_add_out_of_bounds():
    vfs = create_test_vfs()
    result = cmd_add(["newtag", "99"], vfs)
    assert "out of bounds" in result.error


def test_cmd_add_missing_tag():
    vfs = create_test_vfs()
    result = cmd_add([], vfs)
    assert "Usage" in result.error


def test_cmd_rm_success():
    vfs = create_test_vfs()
    assert vfs.get_node_by_path("/root/b/b1") is not None
    result = cmd_rm(["/root/b/b1"], vfs)
    assert result.output == "Removed <b1> from /root/b"


def test_cmd_rm_root():
    vfs = create_test_vfs()
    assert vfs.get_node_by_path("/") is vfs.root
    result = cmd_rm(["/"], vfs)
    assert "Cannot remove root" in result.error


def test_cmd_rm_invalid_path():
    vfs = create_test_vfs()
    result = cmd_rm(["/invalid/path"], vfs)
    assert "Invalid path:" in result.error


def test_cmd_rm_cwd_or_ancestor():
    vfs = create_test_vfs()
    vfs.cwd = vfs.get_node_by_path("/root/b/b1")
    result = cmd_rm(["/root/b"], vfs)
    assert "Cannot remove current directory or one of its ancestors" in result.error


def test_cmd_rm_cwd():
    vfs = create_test_vfs()
    vfs.cwd = vfs.get_node_by_path("/root/b")
    result = cmd_rm(["/root/b"], vfs)
    assert "Cannot remove current directory" in result.error


def test_cmd_rm_unmounts_root_child():
    vfs = create_test_vfs()
    vfs.mounts["a_mount"] = "dummyfile.html"
    etree.SubElement(vfs.root, "a_mount")
    assert "a_mount" in vfs.mounts

    result = cmd_rm(["/a_mount"], vfs)
    assert result.output == "Removed <a_mount> from /"
    assert "a_mount" not in vfs.mounts


def test_cmd_rename():
    vfs = create_test_vfs()
    vfs.cwd = vfs.get_node_by_path("/root/a")
    result = cmd_rename(["renamed_a"], vfs)
    assert isinstance(result, CommandResult)
    assert result.status == "ok"
    assert vfs.cwd.tag == "renamed_a"


def test_cmd_rename_no_args():
    vfs = create_test_vfs()
    result = cmd_rename([], vfs)
    assert isinstance(result, CommandResult)
    assert result.status == "error"
    assert "Usage" in result.error


def test_cmd_find_no_args():
    vfs = create_test_vfs()
    result = cmd_find([], vfs)
    assert result.error == "Usage: find <xpath>"
    assert result.status == "error"


def test_cmd_find_no_matches():
    vfs = create_test_vfs()
    result = cmd_find(["nonexistenttag"], vfs)
    assert result.status == "ok"
    assert result.output == "No matches found."


def test_cmd_find_multiple_matches():
    vfs = create_test_vfs()
    result = cmd_find(["//*"], vfs)
    assert result.status == "ok"
    paths = result.output.split('\n')
    assert all(p.startswith("/") for p in paths)
    assert len(paths) > 1


def test_cmd_cp_success():
    vfs = create_test_vfs()
    result = cmd_cp(["/root/a", "/root/b"], vfs)
    assert isinstance(result, CommandResult)
    assert "Copied 'a' to '/root/b'" in result.output
    copied = [child.tag for child in vfs.get_node_by_path("/root/b")]
    assert "a" in copied


def test_cmd_cp_nonexistent_source():
    vfs = create_test_vfs()
    result = cmd_cp(["/nonexistent", "/root/b"], vfs)
    assert isinstance(result, CommandResult)
    assert result.status == "error"
    assert "source not found" in result.error


def test_cmd_cp_nonexistent_target():
    vfs = create_test_vfs()
    result = cmd_cp(["/root/a", "/nonexistent"], vfs)
    assert isinstance(result, CommandResult)
    assert result.status == "error"
    assert "target not found" in result.error


def test_cmd_cp_into_descendant():
    vfs = create_test_vfs()
    result = cmd_cp(["/root/b", "/root/b/b1"], vfs)
    assert isinstance(result, CommandResult)
    assert result.status == "error"
    assert "Cannot copy a node into one of its own descendants" in result.error


def test_cmd_cp_usage_error():
    vfs = create_test_vfs()
    result = cmd_cp(["only_one_argument"], vfs)
    assert isinstance(result, CommandResult)
    assert result.status == "error"
    assert "Usage: cp <source> <target>" in result.error


def test_cmd_mv_to_new_parent():
    vfs = create_test_vfs()
    assert vfs.get_node_by_path("/root/b/b1").getparent().tag == "b"
    result = cmd_mv(["/root/b/b1", "/root/a"], vfs)
    assert result.output == "Moved 'b1' as last child of 'a'"
    assert vfs.get_node_by_path("/root/a/b1") is not None


def test_cmd_mv_reorder_among_siblings():
    vfs = create_test_vfs()
    parent = vfs.get_node_by_path("/root/b")
    children_before = [child.tag for child in parent]
    assert children_before == ["b1", "b2"]
    result = cmd_mv(["/root/b/b2", "1"], vfs)
    assert result.output == "Moved 'b2' to position 1 under parent 'b'"
    children_after = [child.tag for child in parent]
    assert children_after == ["b2", "b1"]


def test_cmd_mv_root():
    vfs = create_test_vfs()
    result = cmd_mv(["/", "/root/a"], vfs)
    assert "cannot move root" in result.error


def test_cmd_mv_invalid_source():
    vfs = create_test_vfs()
    result = cmd_mv(["/invalid", "/root/a"], vfs)
    assert "source not found" in result.error


def test_cmd_mv_invalid_target():
    vfs = create_test_vfs()
    result = cmd_mv(["/root/a", "/invalid"], vfs)
    assert "target not found" in result.error


def test_cmd_mv_into_self():
    vfs = create_test_vfs()
    result = cmd_mv(["/root/a", "/root/a"], vfs)
    assert "source and target are the same node" in result.error


def test_cmd_mv_into_descendant():
    vfs = create_test_vfs()
    result = cmd_mv(["/root/b", "/root/b/b1"], vfs)
    assert "cannot move a node into one of its descendants" in result.error


def test_cmd_mv_cwd_or_ancestor():
    vfs = create_test_vfs()
    vfs.cwd = vfs.get_node_by_path("/root/b/b1")
    result = cmd_mv(["/root/b", "/root/a"], vfs)
    assert "Cannot move current directory or one of its ancestors" in result.error


def test_cmd_save_default(tmp_path):
    sample_path = tmp_path / "sample.xml"
    sample_path.write_text("<root><a/></root>", encoding="utf-8")

    vfs = VirtualFileSystem()
    vfs.mount("sample", str(sample_path))
    vfs.cwd = vfs.get_node_by_path("/sample")

    result = cmd_save([], vfs)
    assert isinstance(result, CommandResult)
    assert result.status == "ok"
    assert "Saved 'sample'" in result.output
    assert sample_path.exists()


def test_cmd_save_raw(tmp_path):
    sample_path = tmp_path / "sample.xml"
    sample_path.write_text("<root><a/></root>", encoding="utf-8")

    vfs = VirtualFileSystem()
    vfs.mount("sample", str(sample_path))
    vfs.cwd = vfs.get_node_by_path("/sample")

    result = cmd_save(["--raw"], vfs)
    assert result.status == "ok"
    assert "Saved 'sample'" in result.output


def test_cmd_save_to_new_filepath(tmp_path):
    original = tmp_path / "orig.xml"
    original.write_text("<root><a/></root>", encoding="utf-8")

    newpath = tmp_path / "new.xml"

    vfs = VirtualFileSystem()
    vfs.mount("sample", str(original))
    vfs.cwd = vfs.get_node_by_path("/sample")

    result = cmd_save([str(newpath)], vfs)
    assert result.status == "ok"
    assert newpath.exists()


def test_cmd_save_error(tmp_path, monkeypatch):
    sample_path = tmp_path / "sample.xml"
    sample_path.write_text("<root><a/></root>", encoding="utf-8")

    vfs = VirtualFileSystem()
    vfs.mount("sample", str(sample_path))
    vfs.cwd = vfs.get_node_by_path("/sample")

    monkeypatch.setattr(vfs, "save", lambda filepath, pretty: (_ for _ in ()).throw(Exception("fail")))

    result = cmd_save([], vfs)
    assert result.status == "error"
    assert "Error saving: fail" in result.error


def test_cmd_cat_cwd():
    vfs = create_test_vfs()
    result = cmd_cat([], vfs)
    assert result.status == "ok"
    assert "<root" in result.output


def test_cmd_cat_specific_path():
    vfs = create_test_vfs()
    result = cmd_cat(["/root/a"], vfs)
    assert result.status == "ok"
    assert "<a" in result.output


def test_cmd_cat_raw():
    vfs = create_test_vfs()
    result = cmd_cat(["--raw"], vfs)
    assert result.status == "ok"
    assert result.output.strip().startswith("<root")


def test_cmd_cat_invalid_path():
    vfs = create_test_vfs()
    result = cmd_cat(["/nonexistent"], vfs)
    assert result.status == "error"
    assert "Error displaying content" in result.error


def test_cmd_count():
    vfs = create_test_vfs()
    # /root has 3 children: a, b, c
    res_all = cmd_count([], vfs)
    assert res_all.status == "ok"
    assert res_all.output == "3"

    # filtered count for 'b'
    res_filtered = cmd_count(["b"], vfs)
    assert res_filtered.status == "ok"
    assert res_filtered.output == "1"

    # filtered count for nonexistent tag
    res_zero = cmd_count(["nonexistent"], vfs)
    assert res_zero.status == "ok"
    assert res_zero.output == "0"


def test_cmd_grep():
    vfs = create_test_vfs()
    result = cmd_grep(["banana"], vfs)
    assert result.status == "ok"
    assert "/root/b/b1: Banana 1" in result.output
    assert "/root/b/b2: Banana 2" in result.output

    res_none = cmd_grep(["pineapple"], vfs)
    assert res_none.status == "ok"
    assert res_none.output == "No matches found."

    res_err = cmd_grep([], vfs)
    assert res_err.status == "error"
    assert "Usage" in res_err.error


def test_cmd_clear():
    vfs = create_test_vfs()
    result = cmd_clear([], vfs)
    assert result.status == "ok"
    assert "\033[2J" in result.output


def test_cmd_help():
    vfs = create_test_vfs()
    result = cmd_help([], vfs)
    assert isinstance(result, CommandResult)
    assert result.status == "ok"
    assert "Available commands:" in result.output
