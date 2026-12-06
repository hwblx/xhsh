from prompt_toolkit.completion import Completer as PTCompleter, Completion


class Completer(PTCompleter):
    """Context-aware, on-demand tab completion for commands and VFS paths."""

    def __init__(self, vfs=None, commands=None):
        self.vfs = vfs
        self.commands = sorted(commands or [])

    def get_completions(self, document, _complete_event):
        """
        Yield completion candidates on demand without traversing the entire tree.
        """
        if self.vfs is None:
            return

        line = document.current_line_before_cursor
        token = line.split()[-1] if (line and not line.endswith(" ")) else ""

        # Case 1: Token contains a path separator (path completion)
        if "/" in token:
            last_slash = token.rfind("/")
            if token.startswith("/"):
                dir_part = token[:last_slash] if last_slash > 0 else "/"
            else:
                dir_part = token[:last_slash] if last_slash > 0 else "."

            prefix = token[:last_slash + 1]
            partial = token[last_slash + 1:].lower()

            try:
                target_node = self.vfs.get_node_by_path(dir_part)
            except Exception:
                return

            segments = self.vfs.get_child_segments(target_node)
            if target_node != self.vfs.root and target_node.getparent() is not None:
                segments.append("..")

            for seg in segments:
                if seg.lower().startswith(partial):
                    yield Completion(prefix + seg, start_position=-len(token))

        # Case 2: Token has no path separator (commands + immediate cwd children)
        else:
            partial = token.lower()
            candidates = list(self.commands)

            try:
                candidates.extend(self.vfs.get_child_segments(self.vfs.cwd))
                if self.vfs.cwd != self.vfs.root:
                    candidates.append("..")
            except Exception:
                pass

            for cand in sorted(dict.fromkeys(candidates)):
                if cand.lower().startswith(partial):
                    yield Completion(cand, start_position=-len(token))
