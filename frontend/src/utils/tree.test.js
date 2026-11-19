import { describe, expect, it } from "vitest";
import { ancestors, buildTree, sortedChildren } from "./tree.js";

describe("tree utils", () => {
  const files = [{ path: "app/main.py" }, { path: "app/db/conn.py" }, { path: "README.md" }];

  it("nests files under folders", () => {
    const root = buildTree(files);
    const app = root.children.get("app");
    expect(app.children.get("main.py").file.path).toBe("app/main.py");
    expect(app.children.get("db").children.get("conn.py").file).toBeTruthy();
  });

  it("lists folders before files", () => {
    const names = sortedChildren(buildTree(files)).map((n) => n.name);
    expect(names).toEqual(["app", "README.md"]);
  });

  it("returns ancestor folders", () => {
    expect(ancestors("app/db/conn.py")).toEqual(["app", "app/db"]);
    expect(ancestors("README.md")).toEqual([]);
  });
});
