import { useEffect, useRef } from "react";
import cytoscape from "cytoscape";
import dagre from "cytoscape-dagre";
import { langColor } from "../utils/colors.js";

let registered = false; // cytoscape.use() throws if called twice (hot reload)
if (!registered) {
  cytoscape.use(dagre);
  registered = true;
}

export default function DependencyGraph({ nodes, edges, selected, onSelect }) {
  const container = useRef(null);
  const cy = useRef(null);
  const onSelectRef = useRef(onSelect);
  onSelectRef.current = onSelect;

  useEffect(() => {
    const instance = cytoscape({
      container: container.current,
      elements: [
        ...nodes.map((n) => ({ data: { id: n.id, label: n.label, color: langColor(n.language), size: Math.min(14 + n.in * 4, 44) } })),
        ...edges.map((e, i) => ({ data: { id: `e${i}`, source: e.source, target: e.target } })),
      ],
      layout: { name: "dagre", rankDir: "TB", nodeSep: 18, rankSep: 50 },
      wheelSensitivity: 0.3,
      style: [
        { selector: "node", style: { label: "data(label)", "background-color": "data(color)", width: "data(size)", height: "data(size)", "font-size": 10, "font-family": "IBM Plex Sans, sans-serif", color: "#0f1b2d", "text-valign": "bottom", "text-margin-y": 4 } },
        { selector: "edge", style: { width: 1, "line-color": "#aebbcb", "target-arrow-color": "#aebbcb", "target-arrow-shape": "triangle", "curve-style": "bezier", "arrow-scale": 0.8 } },
        { selector: "node:selected", style: { "border-width": 3, "border-color": "#1e4fd8" } },
        { selector: "edge.hl", style: { "line-color": "#1e4fd8", "target-arrow-color": "#1e4fd8", width: 2 } },
      ],
    });
    instance.on("tap", "node", (e) => onSelectRef.current?.(e.target.id()));
    instance.on("tap", (e) => e.target === instance && onSelectRef.current?.(null));
    cy.current = instance;
    return () => {
      instance.destroy(); // avoid leaking instances when data changes
      cy.current = null;
    };
  }, [nodes, edges]);

  useEffect(() => {
    const c = cy.current;
    if (!c) return;
    c.elements().unselect();
    c.edges().removeClass("hl");
    if (selected) {
      const n = c.getElementById(selected);
      if (n.nonempty()) {
        n.select();
        n.connectedEdges().addClass("hl");
      }
    }
  }, [selected, nodes, edges]);

  return <div ref={container} role="img" aria-label="Dependency graph of repository files" className="h-[68vh] w-full rounded border border-line bg-surface" />;
}
