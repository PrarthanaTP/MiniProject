/** Build a nested tree from flat file records ({ path, ... }). */
export function buildTree(files) {
  const root = { name: "", path: "", children: new Map(), file: null };
  for (const f of files) {
    const parts = f.path.split("/");
    let node = root;
    parts.forEach((part, i) => {
      if (!node.children.has(part)) {
        node.children.set(part, { name: part, path: parts.slice(0, i + 1).join("/"), children: new Map(), file: null });
      }
      node = node.children.get(part);
      if (i === parts.length - 1) node.file = f;
    });
  }
  return root;
}

/** Folders first, then files, each alphabetical. */
export function sortedChildren(node) {
  return [...node.children.values()].sort(
    (a, b) => (a.file ? 1 : 0) - (b.file ? 1 : 0) || a.name.localeCompare(b.name)
  );
}

/** "a/b/c.py" -> ["a", "a/b"] */
export function ancestors(path) {
  const parts = path.split("/");
  return parts.slice(0, -1).map((_, i) => parts.slice(0, i + 1).join("/"));
}
