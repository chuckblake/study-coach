"""Local, scoped, UTF-8 storage. Never use a note's contents to choose a path."""
import fcntl
import json
import os
import stat
import re
import unicodedata
import uuid
from contextlib import contextmanager
from pathlib import Path

HOME = "Study Coach"
DB = "Records.json"
DIR = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW


def check(ok, message):
    if not ok:
        raise ValueError(message)


def string(value, size=5000):
    check(isinstance(value, str) and value.strip() and len(value) <= size,
          "Expected non-empty text of at most %s characters." % size)
    return value


def ident(value):
    check(isinstance(value, str) and re.fullmatch("[a-z0-9][a-z0-9_-]{0,79}", value),
          "Use a short lowercase ID with digits, underscores or hyphens.")
    return value


def norm(value):
    return unicodedata.normalize("NFC", value).casefold()


def parts(value):
    check(isinstance(value, str) and "\\" not in value, "Expected a vault-relative path.")
    items = value.split("/")
    check(all(p and not p.startswith(".") and p.isprintable() for p in items),
          "Hidden, absolute or traversing path refused.")
    return tuple(items)


def location(path):
    return tuple(norm(p) for p in path)


def blocked(path, exclusions):
    key = location(path)
    return key[:1] == (norm(HOME),) or any(key[:len(x)] == x for x in exclusions)


@contextmanager
def directory(start, names, create=False):
    fd = os.dup(start)
    try:
        for name in names:
            if create:
                try:
                    os.mkdir(name, mode=0o700, dir_fd=fd)
                except FileExistsError:
                    pass
            next_fd = os.open(name, DIR, dir_fd=fd)
            os.close(fd)
            fd = next_fd
        yield fd
    finally:
        os.close(fd)


def read_file(parent, name, limit=None):
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
    with os.fdopen(fd, "rb") as handle:
        info = os.fstat(fd)
        check(stat.S_ISREG(info.st_mode) and info.st_nlink == 1,
              "Only single-link regular files are supported.")
        data = handle.read() if limit is None else handle.read(limit + 1)
        check(limit is None or len(data) <= limit, "Note exceeds the 8 MiB reading limit.")
        return data.decode("utf-8-sig")


def replace(parent, name, text):
    """Publish a complete file on the same filesystem, then read it back."""
    try:
        info = os.stat(name, dir_fd=parent, follow_symlinks=False)
        check(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, "Unsafe destination.")
    except FileNotFoundError:
        pass
    tmp = ".write-" + uuid.uuid4().hex
    fd = os.open(tmp, os.O_EXCL | os.O_CREAT | os.O_WRONLY, 0o600, dir_fd=parent)
    try:
        with os.fdopen(fd, "wb") as out:
            out.write(text.encode())
            out.flush()
            os.fsync(out.fileno())
        os.replace(tmp, name, src_dir_fd=parent, dst_dir_fd=parent)
        check(read_file(parent, name) == text, "Read-back verification failed.")
    finally:
        try:
            os.unlink(tmp, dir_fd=parent)
        except FileNotFoundError:
            pass


class Vault:
    def __init__(self, path):
        path = Path(path).expanduser()
        check(path.is_absolute() and path != Path("/") and ".." not in path.parts,
              "Provide an absolute path to the student's existing vault.")
        self.path = path
        self.home = None

    @contextmanager
    def connect(self, mode, owner):
        with directory_root(self.path) as root:
            self.root = root
            if mode in ("probe", "preview"):
                yield
                return
            if mode == "init":
                try:
                    os.mkdir(HOME, mode=0o700, dir_fd=root)
                except FileExistsError:
                    pass
            with directory(root, [HOME]) as home:
                self.home = home
                fcntl.flock(home, fcntl.LOCK_EX)
                try:
                    if mode == "init":
                        check(not os.listdir(home), "Study Coach already contains files. Verify the student and use resume.")
                        self.data = {}
                    else:
                        self.data = json.loads(read_file(home, DB))
                        check(self.data.get("version") == 1 and self.data.get("student") == owner,
                              "Wrong student or unsupported record format. Verify the vault and alias.")
                    if mode == "init":
                        # The directory was empty under the lock. Keep private records
                        # out of a new Git commit and allow a failed init to be retried.
                        try:
                            replace(home, ".gitignore", "*\n")
                            yield
                        except Exception:
                            if DB not in os.listdir(home):
                                for name in ("Note map.json", ".gitignore"):
                                    try:
                                        os.unlink(name, dir_fd=home)
                                    except FileNotFoundError:
                                        pass
                            raise
                    else:
                        yield
                finally:
                    fcntl.flock(home, fcntl.LOCK_UN)

    def probe(self):
        try:
            with directory(self.root, [HOME]) as home:
                return "existing" if os.listdir(home) else "empty"
        except FileNotFoundError:
            return "new"

    def save(self):
        replace(self.home, DB, json.dumps(self.data, ensure_ascii=False, indent=2) + "\n")

    def material(self, filename, text):
        check(len(parts(filename)) == 1, "Invalid material name.")
        with directory(self.home, ["Materials"], create=True) as folder:
            if filename in os.listdir(folder):
                check(read_file(folder, filename) == text, "Material exists. Use a new ID.")
            else:
                replace(folder, filename, text)
        return HOME + "/Materials/" + filename

    def scope(self, sources, exclude, include=None):
        check(isinstance(sources, dict) and sources, "Select at least one course folder.")
        check(isinstance(exclude, list), "Expected a list of exclusions.")
        self.excluded = [location(parts(e)) for e in exclude]
        self.roots = {}
        for label, value in sources.items():
            check(label.strip() and label.isprintable(), "Invalid subject.")
            root = () if value == "." else parts(value)
            check(not blocked(root, self.excluded), "Course is excluded.")
            for other in self.roots.values():
                n = min(len(root), len(other))
                check(location(root[:n]) != location(other[:n]), "Course folders overlap.")
            with directory(self.root, root):
                self.roots[label] = root
        self.selected = None
        if include is not None:
            check(isinstance(include, list) and include, "Select one or more exact Markdown paths.")
            self.selected = {}
            for path in include:
                names = parts(path)
                course = next((label for label, root in self.roots.items()
                               if names[:len(root)] == root), None)
                check(course and path.lower().endswith(".md") and not blocked(names, self.excluded),
                      "Selection outside study scope.")
                check(path not in self.selected, "Duplicate selection.")
                self.selected[path] = course

    def files(self):
        def stamp(st):
            return [st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns]

        # A fixed reading list must stay fixed even when new notes arrive.
        if self.selected is not None:
            for path, course in self.selected.items():
                names = parts(path)
                try:
                    with directory(self.root, names[:-1]) as parent:
                        st = os.stat(names[-1], dir_fd=parent, follow_symlinks=False)
                except (FileNotFoundError, NotADirectoryError):
                    continue
                if stat.S_ISREG(st.st_mode) and st.st_nlink == 1:
                    yield path, course, stamp(st)
            return

        def visit(folder, path, course):
            with os.scandir(folder) as entries:
                for item in entries:
                    if item.name.startswith(".") or not item.name.isprintable() or "\\" in item.name:
                        continue
                    child = path + (item.name,)
                    if blocked(child, self.excluded) or item.is_symlink():
                        continue
                    if item.is_dir(follow_symlinks=False):
                        with directory(folder, [item.name]) as sub:
                            yield from visit(sub, child, course)
                    elif item.name.lower().endswith(".md") and item.is_file(follow_symlinks=False):
                        st = item.stat(follow_symlinks=False)
                        if st.st_nlink == 1:
                            yield "/".join(child), course, stamp(st)

        for course, root in self.roots.items():
            with directory(self.root, root) as folder:
                yield from visit(folder, root, course)

    def read(self, path):
        names = parts(path)
        check(self.selected is None or path in self.selected, "Outside selected notes.")
        check(path.lower().endswith(".md") and not blocked(names, self.excluded)
              and any(names[:len(r)] == r for r in self.roots.values()), "Outside study scope.")
        with directory(self.root, names[:-1]) as parent:
            return read_file(parent, names[-1], 8 * 1024 * 1024)


@contextmanager
def directory_root(path):
    # Resolve the user-selected root once. macOS aliases /tmp and /var.
    check(not path.is_symlink(), "Select the actual vault, not a link.")
    fd = os.open(path.resolve(strict=True), DIR)
    try:
        yield fd
    finally:
        os.close(fd)
